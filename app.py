"""
PathTrail AI - Clinical Trial Navigator
Standalone Application

A system for matching cancer patients to clinical trials using 
natural language processing and real-time ClinicalTrials.gov API.

Authors: Muskan Jain, Jainam Patel, Hrithik Mitra
"""

import os
import json
import logging
import hashlib
import io
from typing import List, Dict, Optional, Tuple, Any
from dataclasses import dataclass, field, asdict
from datetime import datetime

import requests
import numpy as np
import gradio as gr
from openai import OpenAI
from sklearn.metrics.pairwise import cosine_similarity

# PDF processing with graceful fallbacks
try:
    import fitz  # PyMuPDF
    HAS_PYMUPDF = True
except ImportError:
    HAS_PYMUPDF = False

try:
    from pypdf import PdfReader
    HAS_PYPDF = True
except ImportError:
    HAS_PYPDF = False

try:
    import pytesseract
    from pdf2image import convert_from_bytes
    HAS_OCR = True
except ImportError:
    HAS_OCR = False

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger("pathtrail")

# Initialize OpenAI client
client = OpenAI()


# =============================================================================
# DATA MODELS
# =============================================================================

@dataclass
class PatientProfile:
    """Represents extracted patient oncology information."""
    age: Optional[int] = None
    sex: Optional[str] = None
    location: Optional[str] = None
    primary_cancer: Optional[str] = None
    stage: Optional[str] = None
    biomarkers: List[str] = field(default_factory=list)
    prior_treatments: List[str] = field(default_factory=list)
    notes: Optional[str] = None
    
    def to_dict(self):
        return asdict(self)


@dataclass
class Trial:
    """Represents a clinical trial from ClinicalTrials.gov."""
    trial_id: str
    title: str
    condition: str
    location: str
    phase: str
    eligibility_text: str = ""
    all_locations: List[str] = field(default_factory=list)
    city: str = ""
    state: str = ""
    country: str = ""
    
    def to_embedding_text(self) -> str:
        return f"{self.title} | {self.condition} | {self.eligibility_text[:500]}"
    
    def get_url(self) -> str:
        return f"https://clinicaltrials.gov/study/{self.trial_id}"
    
    def matches_location(self, query: str) -> bool:
        q = query.lower().strip()
        searchable = [self.location, self.city, self.state, self.country] + self.all_locations
        return any(q in loc.lower() for loc in searchable if loc)


# =============================================================================
# LLM FUNCTIONS
# =============================================================================

def call_llm(prompt: str, system: str = "You are a helpful assistant.") -> str:
    """Call OpenAI chat completion API."""
    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": prompt}
            ],
            temperature=0.1
        )
        return response.choices[0].message.content
    except Exception as e:
        logger.error(f"LLM call failed: {e}")
        return f"Error: {e}"


def call_llm_json(prompt: str) -> Dict:
    """Call OpenAI API with JSON response format."""
    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": "Return valid JSON only."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.1,
            response_format={"type": "json_object"}
        )
        return json.loads(response.choices[0].message.content)
    except Exception as e:
        logger.error(f"JSON LLM call failed: {e}")
        return {}


def embed_texts(texts: List[str]) -> np.ndarray:
    """Generate embeddings for a list of texts."""
    if not texts:
        return np.zeros((0, 1536))
    try:
        response = client.embeddings.create(
            model="text-embedding-3-small",
            input=texts
        )
        return np.array([item.embedding for item in response.data])
    except Exception as e:
        logger.error(f"Embedding failed: {e}")
        return np.zeros((len(texts), 1536))


# =============================================================================
# QUERY UNDERSTANDING
# =============================================================================

def understand_query(query: str) -> Dict:
    """Use LLM to extract structured information from user query."""
    prompt = f'''
Analyze this clinical trial query and extract all relevant information.

Query: "{query}"

Return JSON with:
{{
    "patient": {{
        "cancer_type": string or null,
        "stage": string or null,
        "biomarkers": [list],
        "age": integer or null,
        "sex": "male"/"female"/null
    }},
    "location": {{
        "place": string or null,
        "type": "patient_location" | "trial_search" | "filter_existing" | "none"
    }},
    "intent": "find_trials" | "filter_trials" | "question" | "greeting" | "provide_info",
    "filter": {{
        "phase": integer or null,
        "wants_location_filter": boolean
    }},
    "action": "search" | "filter" | "ask_cancer_type" | "answer" | "greet"
}}
'''
    result = call_llm_json(prompt)
    
    # Ensure required keys exist
    result.setdefault('patient', {})
    result.setdefault('location', {'place': None, 'type': 'none'})
    result.setdefault('intent', 'find_trials')
    result.setdefault('filter', {'phase': None, 'wants_location_filter': False})
    result.setdefault('action', 'search')
    
    return result


# =============================================================================
# PDF PROCESSING
# =============================================================================

def extract_text_from_pdf(pdf_bytes: bytes) -> Tuple[str, str]:
    """Extract text from PDF using multiple methods with fallback."""
    text = ""
    
    if HAS_PYMUPDF:
        try:
            doc = fitz.open(stream=pdf_bytes, filetype="pdf")
            for page in doc:
                text += page.get_text()
            doc.close()
            if text.strip():
                return text.strip(), "pymupdf"
        except Exception as e:
            logger.warning(f"PyMuPDF failed: {e}")
    
    if HAS_PYPDF:
        try:
            reader = PdfReader(io.BytesIO(pdf_bytes))
            for page in reader.pages:
                page_text = page.extract_text()
                if page_text:
                    text += page_text + "\n"
            if text.strip():
                return text.strip(), "pypdf"
        except Exception as e:
            logger.warning(f"PyPDF failed: {e}")
    
    if HAS_OCR:
        try:
            images = convert_from_bytes(pdf_bytes, dpi=200)
            for img in images[:5]:
                text += pytesseract.image_to_string(img) + "\n"
            if text.strip():
                return text.strip(), "ocr"
        except Exception as e:
            logger.warning(f"OCR failed: {e}")
    
    return "", "failed"


def extract_profile_from_pdf(pdf_bytes: bytes) -> Tuple[PatientProfile, str, str]:
    """Extract patient profile from pathology report PDF."""
    raw_text, method = extract_text_from_pdf(pdf_bytes)
    
    if not raw_text:
        return PatientProfile(), "", "failed"
    
    prompt = f'''
Extract patient oncology information from this pathology report.

Return JSON with:
- primary_cancer: the type of cancer diagnosed
- stage: cancer stage if mentioned
- biomarkers: list of biomarker results
- age: patient age as integer
- sex: "male" or "female"
- prior_treatments: list of prior treatments
- notes: brief clinical summary

Report text:
{raw_text[:5000]}
'''
    
    data = call_llm_json(prompt)
    
    profile = PatientProfile(
        primary_cancer=data.get('primary_cancer'),
        stage=data.get('stage'),
        biomarkers=data.get('biomarkers') or [],
        age=data.get('age'),
        sex=data.get('sex'),
        prior_treatments=data.get('prior_treatments') or [],
        notes=data.get('notes')
    )
    
    return profile, raw_text, method


# =============================================================================
# CLINICALTRIALS.GOV API
# =============================================================================

CANCER_MAPPINGS = {
    'lung': 'lung cancer', 'breast': 'breast cancer',
    'colon': 'colorectal cancer', 'colorectal': 'colorectal cancer',
    'prostate': 'prostate cancer', 'pancreatic': 'pancreatic cancer',
    'ovarian': 'ovarian cancer', 'melanoma': 'melanoma',
    'lymphoma': 'lymphoma', 'leukemia': 'leukemia',
    'kidney': 'kidney cancer', 'bladder': 'bladder cancer',
    'liver': 'liver cancer', 'brain': 'brain tumor',
    'adrenocortical': 'adrenocortical carcinoma',
}


class ClinicalTrialsAPI:
    """Client for ClinicalTrials.gov API v2."""
    
    BASE_URL = "https://clinicaltrials.gov/api/v2/studies"
    
    def simplify_cancer(self, cancer: str) -> str:
        if not cancer:
            return "cancer"
        cancer_lower = cancer.lower()
        for keyword, mapped in CANCER_MAPPINGS.items():
            if keyword in cancer_lower:
                return mapped
        return cancer if len(cancer) <= 50 else "cancer"
    
    def search(self, condition: str, max_results: int = 50, location: str = None) -> List[Trial]:
        simplified = self.simplify_cancer(condition)
        logger.info(f"Searching for: {simplified}")
        
        params = {
            "format": "json",
            "pageSize": min(max_results, 100),
            "query.cond": simplified,
            "filter.overallStatus": "RECRUITING,NOT_YET_RECRUITING"
        }
        
        if location:
            params["query.locn"] = location
        
        try:
            response = requests.get(self.BASE_URL, params=params, timeout=30)
            response.raise_for_status()
            studies = response.json().get("studies", [])
            
            if not studies and location:
                del params["query.locn"]
                response = requests.get(self.BASE_URL, params=params, timeout=30)
                studies = response.json().get("studies", [])
            
            return [t for t in (self._parse_study(s) for s in studies) if t]
        except Exception as e:
            logger.error(f"API error: {e}")
            return []
    
    def _parse_study(self, study: Dict) -> Optional[Trial]:
        try:
            protocol = study.get("protocolSection", {})
            id_mod = protocol.get("identificationModule", {})
            cond_mod = protocol.get("conditionsModule", {})
            design_mod = protocol.get("designModule", {})
            elig_mod = protocol.get("eligibilityModule", {})
            loc_mod = protocol.get("contactsLocationsModule", {})
            
            locations = loc_mod.get("locations", [])
            all_locs, city, state, country = [], "", "", ""
            
            for loc in locations:
                c, s, co = loc.get("city", ""), loc.get("state", ""), loc.get("country", "")
                all_locs.append(", ".join(filter(None, [c, s, co])))
                if not city and c:
                    city, state, country = c, s, co
            
            return Trial(
                trial_id=id_mod.get("nctId", ""),
                title=id_mod.get("briefTitle", ""),
                condition=", ".join(cond_mod.get("conditions", [])),
                location=f"{city}, {state}" if state else city or "Multiple sites",
                phase=", ".join(design_mod.get("phases", ["N/A"])),
                eligibility_text=elig_mod.get("eligibilityCriteria", "")[:2000],
                all_locations=all_locs,
                city=city, state=state, country=country
            )
        except Exception as e:
            logger.warning(f"Parse error: {e}")
            return None


# =============================================================================
# CHATBOT CLASS
# =============================================================================

class PathTrailChatbot:
    """Clinical trial matching chatbot."""
    
    def __init__(self):
        self.patient_context = {}
        self.current_trials = []
        self.documents = {}
        self.api = ClinicalTrialsAPI()
    
    def chat(self, message: str, pdf_file=None) -> Tuple[str, Dict]:
        """Main entry point for processing user messages."""
        
        if pdf_file:
            return self._handle_pdf(pdf_file, message)
        
        if not message.strip() or message.lower() in ["hi", "hello", "help", "start"]:
            return self._greeting()
        
        understanding = understand_query(message)
        
        # Update patient context
        patient = understanding.get('patient') or {}
        for key, value in patient.items():
            if value and value not in [None, [], ""]:
                self.patient_context[key] = value
        
        location_data = understanding.get('location') or {}
        if location_data.get('place'):
            self.patient_context['location'] = location_data['place']
        
        action = understanding.get('action', 'search')
        
        if action == 'greet':
            return self._greeting()
        elif action == 'answer':
            return self._answer_question(message)
        elif action == 'filter':
            return self._filter_trials(understanding)
        elif action == 'search':
            cancer = self.patient_context.get('cancer_type') or self.patient_context.get('primary_cancer') or patient.get('cancer_type')
            if cancer:
                self.patient_context['primary_cancer'] = cancer
                return self._search_trials(location_data.get('place'))
            else:
                return self._ask_cancer_type(understanding)
        
        return "I can help you find clinical trials. Please describe your patient or upload a pathology report.", {}
    
    def _greeting(self) -> Tuple[str, Dict]:
        return """**Welcome to PathTrail AI**

I can help you find clinical trials for cancer patients.

**How to use:**
- Describe your patient: "65-year-old with stage III breast cancer, HER2 positive"
- Specify a location: "Find lung cancer trials in Boston"
- Upload a pathology report (PDF) for automatic extraction

What would you like to search for?""", {"state": "greeting"}
    
    def _ask_cancer_type(self, understanding: dict) -> Tuple[str, Dict]:
        response = "**Information received:**\n\n"
        response += self._format_context()
        location = (understanding.get('location') or {}).get('place')
        if location:
            response += f"\n- Location: {location}"
        response += "\n\n**What type of cancer should I search for?**"
        return response, {"needs": "cancer_type"}
    
    def _format_context(self) -> str:
        lines = []
        ctx = self.patient_context
        if ctx.get('primary_cancer'): lines.append(f"- Cancer: {ctx['primary_cancer']}")
        if ctx.get('stage'): lines.append(f"- Stage: {ctx['stage']}")
        if ctx.get('biomarkers'):
            bm = ctx['biomarkers']
            lines.append(f"- Biomarkers: {', '.join(bm) if isinstance(bm, list) else bm}")
        if ctx.get('age'): lines.append(f"- Age: {ctx['age']}")
        if ctx.get('location'): lines.append(f"- Location: {ctx['location']}")
        return "\n".join(lines) if lines else "*No information yet*"
    
    def _search_trials(self, location: str = None) -> Tuple[str, Dict]:
        cancer = self.patient_context.get('primary_cancer')
        if not cancer:
            return "Please specify the cancer type first.", {}
        
        loc = location or self.patient_context.get('location')
        
        response = f"**Searching ClinicalTrials.gov...**\n\n**Query:** {cancer}"
        if loc:
            response += f" in {loc}"
        response += "\n\n"
        
        trials = self.api.search(cancer, max_results=100, location=loc)
        
        if not trials:
            response += "No trials found. Try a different cancer description or remove location filter."
            return response, {"trials": 0}
        
        if loc:
            filtered = [t for t in trials if t.matches_location(loc)]
            if filtered:
                response += f"Found {len(filtered)} trials in/near **{loc}**\n\n"
                trials = filtered
        
        # Rank using embeddings
        corpus = [t.to_embedding_text() for t in trials]
        embeddings = embed_texts(corpus)
        
        query_parts = [cancer]
        if self.patient_context.get('stage'):
            query_parts.append(self.patient_context['stage'])
        if self.patient_context.get('biomarkers'):
            query_parts.extend(self.patient_context['biomarkers'])
        
        query_emb = embed_texts([" ".join(query_parts)])
        sims = cosine_similarity(query_emb, embeddings)[0]
        ranked = sims.argsort()[::-1][:10]
        
        self.current_trials = [trials[i] for i in ranked]
        
        response += f"**Found {len(trials)} trials, showing top 5:**\n\n"
        for i, trial in enumerate(self.current_trials[:5], 1):
            score = sims[ranked[i-1]]
            response += f"**{i}. [{trial.trial_id}]({trial.get_url()})**\n"
            response += f"   {trial.title[:60]}...\n"
            response += f"   Location: {trial.location} | Phase: {trial.phase} | Match: {score:.0%}\n\n"
        
        response += "---\n**Next:** 'show phase 3 only', 'filter by Boston', or 'tell me about trial 1'"
        
        return response, {"trials": len(self.current_trials)}
    
    def _filter_trials(self, understanding: dict) -> Tuple[str, Dict]:
        if not self.current_trials:
            return "No trials to filter. Please search first.", {}
        
        filtered = self.current_trials.copy()
        response = "**Filtering results...**\n\n"
        
        loc = (understanding.get('location') or {}).get('place')
        phase = (understanding.get('filter') or {}).get('phase')
        
        if loc:
            filtered = [t for t in filtered if t.matches_location(loc)]
            response += f"Location: {loc}\n"
        
        if phase:
            filtered = [t for t in filtered if str(phase) in t.phase.lower()]
            response += f"Phase: {phase}\n"
        
        if filtered:
            response += f"\n**{len(filtered)} trials match:**\n\n"
            for i, trial in enumerate(filtered[:5], 1):
                response += f"**{i}. [{trial.trial_id}]** {trial.title[:50]}...\n"
                response += f"   Location: {trial.location} | Phase: {trial.phase}\n\n"
        else:
            response += "No trials match these criteria."
        
        return response, {"filtered": len(filtered)}
    
    def _answer_question(self, message: str) -> Tuple[str, Dict]:
        prompt = f"Answer this oncology question:\n\n{message}"
        if self.patient_context.get('primary_cancer'):
            prompt += f"\n\nContext: User is researching {self.patient_context['primary_cancer']}."
        return call_llm(prompt, "You are an expert oncologist."), {"source": "general"}
    
    def _handle_pdf(self, pdf_file, message: str = None) -> Tuple[str, Dict]:
        response = "**Processing pathology report...**\n\n"
        
        try:
            profile, raw_text, method = extract_profile_from_pdf(pdf_file)
            response += f"Extraction complete (method: {method})\n\n"
            
            self.patient_context = profile.to_dict()
            response += "**Extracted information:**\n"
            response += self._format_context()
            
            doc_id = hashlib.md5(pdf_file).hexdigest()[:8]
            self.documents[doc_id] = {"profile": profile, "raw_text": raw_text}
            
            if message and 'trial' in message.lower():
                response += "\n\n---\n\n"
                search_response, _ = self._search_trials()
                response += search_response
            else:
                response += "\n\n**Ready to search.** Type 'find trials' or 'find trials in Boston'"
        
        except Exception as e:
            response += f"Error processing PDF: {e}"
        
        return response, {"pdf": True}
    
    def reset(self):
        self.patient_context = {}
        self.current_trials = []
        self.documents = {}


# =============================================================================
# GRADIO INTERFACE
# =============================================================================

def create_interface():
    """Create Gradio chat interface."""
    bot = PathTrailChatbot()
    
    def respond(message, pdf_file, history):
        response, metadata = bot.chat(message, pdf_file)
        history = history or []
        display_msg = f"[PDF uploaded] {message}" if pdf_file else message
        history.append([display_msg, response])
        return "", None, history
    
    def reset():
        nonlocal bot
        bot = PathTrailChatbot()
        greeting, _ = bot._greeting()
        return [[None, greeting]], "", None
    
    with gr.Blocks(title="PathTrail AI", theme=gr.themes.Soft()) as demo:
        gr.Markdown("# 🧬 PathTrail AI - Clinical Trial Navigator")
        
        chatbot = gr.Chatbot(height=500)
        
        with gr.Row():
            msg = gr.Textbox(label="Message", placeholder="Describe your patient...", scale=3)
            pdf = gr.File(label="PDF Report", file_types=[".pdf"], type="binary", scale=1)
        
        with gr.Row():
            submit = gr.Button("Send", variant="primary")
            clear = gr.Button("New Conversation")
        
        submit.click(respond, [msg, pdf, chatbot], [msg, pdf, chatbot])
        msg.submit(respond, [msg, pdf, chatbot], [msg, pdf, chatbot])
        clear.click(reset, outputs=[chatbot, msg, pdf])
        demo.load(reset, outputs=[chatbot, msg, pdf])
    
    return demo


# =============================================================================
# MAIN
# =============================================================================

if __name__ == "__main__":
    print("Starting PathTrail AI...")
    print(f"PyMuPDF: {HAS_PYMUPDF} | PyPDF: {HAS_PYPDF} | OCR: {HAS_OCR}")
    
    demo = create_interface()
    demo.launch(share=True)
