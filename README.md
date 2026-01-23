# 🧬 PathTrail AI - Clinical Trial Navigator

An LLM-powered system for matching cancer patients to clinical trials using natural language processing and real-time ClinicalTrials.gov API integration.

---

## 🎯 Problem Statement

Over **300,000 clinical trials** are registered on ClinicalTrials.gov, but matching patients to the right trial remains largely manual. Clinicians spend hours reading eligibility criteria while patients miss potentially life-saving trials. PathTrail AI automates this process - reducing trial matching from hours to seconds.

---

## ✨ Features

| Feature | Description |
| --- | --- |
| 📄 PDF Extraction | Extract patient info from pathology reports (native + scanned OCR) |
| 💬 Natural Language | Describe patients conversationally - no rigid syntax |
| 🌐 Live API | Real-time ClinicalTrials.gov search - always up-to-date |
| 🎯 Semantic Ranking | Embedding-based matching, not just keywords |
| 🔍 Smart Filtering | Filter by location, phase, biomarkers naturally |
| ❓ Q&A | Ask questions about reports, trials, or medical concepts |

---

## 🏗️ Architecture

```
User Input (Natural Lang)     PDF Upload (Pathology)
         |                           |
         |                  PDF Extraction (PyMuPDF/OCR)
         |                           |
         +-------------+-------------+
                       |
                       v
               GPT-4o-mini
          (Extraction & Understanding)
                       |
                       v
            ClinicalTrials.gov API v2
                       |
                       v
             OpenAI Embeddings
             + Cosine Similarity
                       |
                       v
              Gradio Chat Interface
```

---

## 🚀 Quick Start

### Option 1: Google Colab (Recommended)

1. Open the notebook in Google Colab
2. Add your OpenAI API key to Colab Secrets (key name: `OPENAI_API_KEY`)
3. Run all cells
4. Click the Gradio public link

### Option 2: Local Installation

```bash
git clone https://github.com/Muskanmelon-dotcom/PathTrailAI.git
cd PathTrail-AI
pip install -r requirements.txt
export OPENAI_API_KEY="your-key-here"
python app.py
```

---

## 🔧 Tech Stack

| Component | Technology |
| --- | --- |
| LLM | GPT-4o-mini |
| Embeddings | text-embedding-3-small |
| Clinical Data | ClinicalTrials.gov API v2 |
| PDF Processing | PyMuPDF, PyPDF, Tesseract OCR |
| Interface | Gradio |
| Language | Python 3.8+ |

---

## 📊 How It Works

**Step 1: Input Processing**
- Text: Natural language patient descriptions
- PDF: Pathology reports with fallback chain (PyMuPDF → PyPDF → OCR)

**Step 2: Information Extraction**
- GPT-4o-mini extracts: cancer type, stage, biomarkers, demographics

**Step 3: Trial Search**
- Query ClinicalTrials.gov API with normalized cancer type
- Filter for RECRUITING trials only

**Step 4: Semantic Ranking**
- Generate embeddings for trials and patient profile
- Rank by cosine similarity

---

## 🔒 HIPAA and Privacy

| | |
| --- | --- |
| ⚠️ | Demo data is de-identified - No real PHI included |
| 🔐 | Production deployment requires HIPAA-compliant infrastructure |
| 📋 | No data storage - Patient information is not persisted |
| 🛡️ | Local processing - PDFs are processed in-session only |

**Never upload real patient data to the public demo.**

---

## 📈 Example Usage

**Describe a Patient:**
```
65-year-old female with stage III breast cancer, HER2 positive
```

**Search with Location:**
```
Find lung cancer trials in Boston
```

**Filter Results:**
```
Show phase 3 trials only
```

**Ask Questions:**
```
What is adrenocortical carcinoma?
```

---

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

---

## 📜 License

This project is licensed under the MIT License.

---

## 🙏 Acknowledgments

- ClinicalTrials.gov - NIH clinical trials database
- OpenAI - GPT-4 and embedding models

---
