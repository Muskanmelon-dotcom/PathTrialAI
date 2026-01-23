🧬 PathTrail AI - Clinical Trial Navigator
An LLM-powered system for matching cancer patients to clinical trials using natural language processing and real-time ClinicalTrials.gov API integration.

🎯 Problem Statement
Over 300,000 clinical trials are registered on ClinicalTrials.gov, but matching patients to the right trial remains largely manual. Clinicians spend hours reading eligibility criteria while patients miss potentially life-saving trials. PathTrail AI automates this process - reducing trial matching from hours to seconds.

✨ Features
Feature                        Description
📄 PDF ExtractionExtract       Patient info from pathology reports (native + scanned OCR)
💬 Natural Language            Describe patients conversationally - no rigid syntax
🌐 Live API                    Real-time ClinicalTrials.gov search - always up-to-date
🎯 Semantic Ranking            Embedding-based matching, not just keywords
🔍 Smart Filtering             Filter by location, phase, biomarkers naturally
❓ Q&A                         Ask questions about reports, trials, or medical concepts

🏗️ Architecture

┌─────────────────┐     ┌─────────────────┐
│  User Input     │     │  PDF Upload     │
│  (Natural Lang) │     │  (Pathology)    │
└────────┬────────┘     └────────┬────────┘
         │                       │
         │              ┌────────▼────────┐
         │              │  PDF Extraction │
         │              │  PyMuPDF → OCR  │
         │              └────────┬────────┘
         │                       │
         └───────────┬───────────┘
                     │
            ┌────────▼────────┐
            │   GPT-4o-mini   │
            │  (Extraction &  │
            │   Understanding)│
            └────────┬────────┘
                     │
            ┌────────▼────────┐
            │ ClinicalTrials  │
            │   .gov API v2   │
            └────────┬────────┘
                     │
            ┌────────▼────────┐
            │ OpenAI Embed    │
            │ + Cosine Rank   │
            └────────┬────────┘
                     │
            ┌────────▼────────┐
            │  Gradio Chat    │
            │    Interface    │
            └─────────────────┘


            
