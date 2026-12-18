# CareerLens - AI Resume Analyzer

An intermediate project using Python, Flask, Groq, SQLite, HTML, CSS and JavaScript.

## Main features
1. PDF, DOCX and TXT resume upload (up to 5 MB).
2. Text extraction from PDF and DOCX.
3. Optional target job role and job description.
4. Rule-based ATS readiness estimate with a visible score breakdown.
5. Skill detection using an editable skill keyword library.
6. Job-description keyword matching and missing-keyword report.
7. LLM-generated strengths, improvement areas and action plan.
8. SQLite history of the latest 10 analyses (stores filename, scores, role and AI feedback; not the uploaded file).
9. Export analysis report as a text file.
10. Responsive dark dashboard UI.

## Requirements
- Python 3.10+
- A Groq API key
- Internet access for AI analysis
- VS Code recommended

## Windows setup
1. Install Python: https://www.python.org/downloads/ (enable Add Python to PATH).
2. Create a Groq API key in the Groq console. If a key has ever been pasted into a chat, screenshot, or committed file, revoke it and create a replacement.
3. Open the project folder in VS Code. This copy stores its virtual environment in `static/venv`; create it if it is missing:

   ```powershell
   python -m venv static/venv
   ```

4. Activate:

   ```powershell
   .\static\venv\Scripts\Activate.ps1
   ```

   If PowerShell blocks activation, use Command Prompt:

   ```cmd
   static\venv\Scripts\activate.bat
   ```

5. Install packages:

   ```powershell
   pip install -r requirements.txt
   ```

6. Put your newly generated key in `GROQ_API_KEY` in the existing project-root `.env` file. Keep `.env` private; it is ignored by Git. `GROQ_MODEL` is set to `openai/gpt-oss-20b` by default.
7. Run:

   ```powershell
   python app.py
   ```

8. Visit:

   http://127.0.0.1:5000

The app sends extracted resume text and the job description to Groq for AI feedback. Uploaded files are processed in memory and are not saved; analysis feedback and scores are saved in the local SQLite database.

## Folder structure

```text
AI_Resume_Analyzer_Intermediate/
├── app.py
├── index.html
├── requirements.txt
├── README.md
├── .env.example
├── .gitignore
├── resume_history.db       (created automatically on first run)
└── static/
    ├── style.css
    └── script.js
```

## Architecture
Browser upload -> Flask server -> PDF/DOCX/TXT text extraction -> ATS rule engine + keyword matching -> Groq LLM API -> dashboard results -> SQLite history.

## ATS scoring logic
The educational score is calculated transparently from these checks:
- Contact information: 15 points
- Education section: 15 points
- Skills section: 15 points
- Experience or projects: 15 points
- Resume length: 10 points
- Action/impact verbs: 10 points
- Quantified achievements: 10 points
- Certifications: 5 points
- Job-description keyword alignment: up to 5 points (or 5 baseline points when no job description is supplied)

This is a demonstration heuristic, not an actual employer ATS scoring algorithm. Different employers use different systems.

## Project synopsis
**Title:** CareerLens - Intermediate AI-Based Resume Analyzer Using Large Language Models

**Aim:** To design and develop a web application that evaluates resume structure, identifies skills, compares resume keywords with a target job description and generates AI-based improvement recommendations.

**Problem statement:** Students and job seekers may not know whether their resumes clearly present their skills and experience or align with a target job description. CareerLens provides explainable checks and an LLM-powered review.

**Modules:**
1. Resume upload and validation
2. Document text extraction
3. Skill identification
4. ATS readiness scoring
5. Job description keyword matching
6. LLM feedback generation
7. Report export and history management

**Future enhancements:** OCR for scanned resumes, downloadable PDF reports, login and user accounts, multilingual resume review, job recommendation and semantic matching with embeddings/vector databases.

## Viva questions
**1. What is an LLM?** A Large Language Model is an AI model trained on large amounts of text to understand and generate language.

**2. What is ATS?** Applicant Tracking System, software employers use to manage and screen job applications.

**3. Why use both rule-based scoring and an LLM?** Rule-based checks provide explainable measurable checks, while the LLM gives contextual feedback in natural language.

**4. What is SQLite?** A lightweight relational database stored in a local file.

**5. What is keyword matching?** Comparing terms in a job description with the text extracted from a resume.

**6. What is Ollama?** A tool for running supported LLMs locally on a computer.

**7. Does this project send resume data to a cloud AI provider?** Yes. Extracted resume text and the job description are sent to Groq for AI feedback. The uploaded file itself is not saved by the app; analysis metadata and feedback are stored in a local SQLite database.

**8. What are the limitations?** Scanned PDFs need OCR, the skill library is limited, and the ATS score is a simplified educational estimate.
