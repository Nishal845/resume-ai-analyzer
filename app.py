import re
import sqlite3
from datetime import datetime
from pathlib import Path
from zipfile import BadZipFile
import os

from dotenv import load_dotenv
from groq import (
    Groq,
    APIStatusError,
    AuthenticationError,
    RateLimitError,
    APIConnectionError,
    APITimeoutError
)
from flask import Flask, render_template, request, jsonify
from pypdf import PdfReader
from pypdf.errors import PdfReadError
from docx import Document
from docx.opc.exceptions import PackageNotFoundError

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
MODEL_NAME = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")

app = Flask(__name__, template_folder=str(BASE_DIR))
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024

DB_PATH = BASE_DIR / "resume_history.db"

ALLOWED_EXTENSIONS = {"pdf", "docx", "txt"}

# A beginner-friendly keyword bank. Extend this list for your department or job domain.
SKILL_BANK = [
    "python", "java", "c++", "c", "javascript", "typescript", "html", "css",
    "react", "angular", "node.js", "flask", "django", "spring boot",
    "sql", "mysql", "postgresql", "mongodb", "firebase",
    "machine learning", "deep learning", "artificial intelligence", "llm",
    "natural language processing", "data analysis", "pandas", "numpy",
    "power bi", "tableau", "excel", "git", "github", "docker", "aws",
    "azure", "linux", "rest api", "communication", "teamwork",
    "problem solving", "leadership", "time management", "project management"
]

SECTION_PATTERNS = {
    "Contact information": r"(@|linkedin|github|phone|mobile|\+?\d[\d\s().-]{7,})",
    "Education": r"\b(education|academic|university|college|degree|bachelor|master|b\.?e\.?|b\.?tech)\b",
    "Experience": r"\b(experience|employment|internship|work history)\b",
    "Projects": r"\b(projects?|academic projects?)\b",
    "Skills": r"\b(skills|technical skills|core competencies)\b",
    "Certifications": r"\b(certifications?|courses?|licenses?)\b"
}

SYSTEM_PROMPT = """
You are CareerLens, an honest AI resume reviewer.
Do not invent facts, skills, education, work history, or achievements.
Use only the supplied resume text and job description.
Return practical advice in clear English. Be supportive but specific.
Mention when evidence is missing instead of assuming it exists.
Use these exact sections:
1. Professional Summary Feedback
2. Top Strengths
3. Improvement Areas
4. Experience and Project Suggestions
5. Job Description Alignment
6. Three Priority Actions
Do not calculate an ATS score; the application calculates that separately.
"""

def init_db():
    with sqlite3.connect(DB_PATH) as con:
        con.execute("""
            CREATE TABLE IF NOT EXISTS analyses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                filename TEXT NOT NULL,
                role TEXT,
                ats_score INTEGER,
                match_score INTEGER,
                created_at TEXT NOT NULL,
                review TEXT NOT NULL
            )
        """)

def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

def extract_text(file_storage, extension):
    if extension == "pdf":
        reader = PdfReader(file_storage)
        return "\n".join(page.extract_text() or "" for page in reader.pages)
    if extension == "docx":
        doc = Document(file_storage)
        paragraphs = [p.text for p in doc.paragraphs]
        for table in doc.tables:
            for row in table.rows:
                paragraphs.append(" | ".join(cell.text for cell in row.cells))
        return "\n".join(paragraphs)
    return file_storage.read().decode("utf-8", errors="ignore")

def find_skills(text):
    lower = text.lower()
    found = []
    for skill in SKILL_BANK:
        pattern = r"(?<![a-z0-9])" + re.escape(skill.lower()) + r"(?![a-z0-9])"
        if re.search(pattern, lower):
            found.append(skill)
    return sorted(set(found))

def keyword_match(resume_text, job_description):
    if not job_description.strip():
        return {"score": None, "matched": [], "missing": []}

    # Compare meaningful words and known skills, not stopwords.
    stopwords = {
        "the", "and", "for", "with", "you", "our", "are", "this", "that",
        "will", "from", "your", "have", "has", "who", "can", "all", "not",
        "job", "role", "work", "team", "using", "such", "their", "they",
        "years", "year", "ability", "strong", "good", "must", "required"
    }
    jd_skills = find_skills(job_description)
    words = re.findall(r"[a-zA-Z][a-zA-Z+#.]{2,}", job_description.lower())
    jd_terms = {w for w in words if w not in stopwords}
    jd_terms.update(jd_skills)

    resume_lower = resume_text.lower()
    matched = sorted(term for term in jd_terms if term in resume_lower)
    missing = sorted(term for term in jd_terms if term not in resume_lower)
    score = round((len(matched) / len(jd_terms)) * 100) if jd_terms else 0
    return {"score": score, "matched": matched[:30], "missing": missing[:30]}

def calculate_ats_score(text, sections, match):
    # Transparent educational heuristic; not an employer ATS score.
    score = 0
    checks = {}

    checks["Contact details"] = 15 if re.search(SECTION_PATTERNS["Contact information"], text, re.I) else 0
    checks["Education section"] = 15 if sections["Education"] else 0
    checks["Skills section"] = 15 if sections["Skills"] else 0
    checks["Experience or projects"] = 15 if (sections["Experience"] or sections["Projects"]) else 0
    checks["Readable length"] = 10 if 250 <= len(text.split()) <= 1200 else (5 if len(text.split()) >= 120 else 0)
    checks["Action/impact language"] = 10 if re.search(r"\b(led|built|created|developed|improved|managed|designed|implemented|analyzed|achieved|increased|reduced)\b", text, re.I) else 0
    checks["Quantified achievements"] = 10 if re.search(r"\b\d+(\.\d+)?\s*(%|percent|users|customers|projects|hours|days|months|years)?\b", text, re.I) else 0
    checks["Certifications section"] = 5 if sections["Certifications"] else 0
    checks["Job keyword alignment"] = round((match["score"] or 0) * 0.05) if match["score"] is not None else 5

    score = min(100, sum(checks.values()))
    return score, checks

def get_sections(text):
    return {name: bool(re.search(pattern, text, re.I)) for name, pattern in SECTION_PATTERNS.items()}

def save_analysis(filename, role, ats_score, match_score, review):
    with sqlite3.connect(DB_PATH) as con:
        con.execute(
            "INSERT INTO analyses (filename, role, ats_score, match_score, created_at, review) VALUES (?, ?, ?, ?, ?, ?)",
            (filename, role, ats_score, match_score, datetime.now().strftime("%Y-%m-%d %H:%M"), review)
        )

@app.route("/")
def home():
    return render_template("index.html")

@app.route("/analyze", methods=["POST"])
def analyze():
    resume = request.files.get("resume")
    role = request.form.get("role", "").strip()[:120]
    job_description = request.form.get("job_description", "").strip()[:6000]

    if not resume or not resume.filename:
        return jsonify({"error": "Choose a resume file first."}), 400
    if not allowed_file(resume.filename):
        return jsonify({"error": "Upload a PDF, DOCX, or TXT file."}), 400

    extension = resume.filename.rsplit(".", 1)[1].lower()
    try:
        resume_text = extract_text(resume, extension).strip()
    except (PdfReadError, PackageNotFoundError, BadZipFile, OSError, UnicodeDecodeError, ValueError):
        return jsonify({"error": "Could not read this file. Please check that it is a valid PDF, DOCX, or TXT."}), 400

    if len(resume_text) < 40:
        return jsonify({"error": "Not enough text was found. Scanned image-only PDFs are not supported in this version."}), 400

    resume_text = resume_text[:14000]
    sections = get_sections(resume_text)
    skills = find_skills(resume_text)
    match = keyword_match(resume_text, job_description)
    ats_score, score_breakdown = calculate_ats_score(resume_text, sections, match)

    prompt = f"""
Target role: {role or "Not specified"}
Resume text:
{resume_text}

Job description:
{job_description or "Not provided. Give a general resume review."}

Detected skills from the application: {", ".join(skills) if skills else "No known skills detected"}
Job description keyword matches: {", ".join(match["matched"]) if match["matched"] else "No matches / no job description"}
Potential missing keywords: {", ".join(match["missing"]) if match["missing"] else "None detected"}
Provide the review using the required sections.
"""

    if not GROQ_API_KEY:
        return jsonify({
            "error": "Groq API key is missing. Check your .env file."
        }), 503

    try:
        client = Groq(api_key=GROQ_API_KEY, timeout=120)

        response = client.chat.completions.create(
            model=MODEL_NAME,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt}
            ],
            temperature=0.3,
            max_completion_tokens=2000
        )

        review = (response.choices[0].message.content or "").strip()

        if not review:
            return jsonify({
                "error": "The AI model returned an empty review."
            }), 502

    except AuthenticationError:
        return jsonify({"error": "Invalid Groq API key."}), 401

    except RateLimitError:
        return jsonify({"error": "Groq API rate limit reached. Try again later."}), 429

    except APITimeoutError:
        return jsonify({"error": "AI took too long. Try again."}), 504

    except APIConnectionError:
        return jsonify({"error": "Cannot connect to Groq. Check your internet."}), 503

    except APIStatusError as exc:
        print("Groq Error:", exc)
        return jsonify({
            "error": "Groq AI request failed. Check the model and API key."
        }), 502

    filename = resume.filename
    save_analysis(filename, role, ats_score, match["score"], review)

    return jsonify({
        "filename": filename,
        "role": role,
        "ats_score": ats_score,
        "score_breakdown": score_breakdown,
        "sections": sections,
        "skills": skills,
        "match": match,
        "word_count": len(resume_text.split()),
        "review": review
    }
    )

@app.route("/history")
def history():
    with sqlite3.connect(DB_PATH) as con:
        con.row_factory = sqlite3.Row
        rows = con.execute(
            "SELECT id, filename, role, ats_score, match_score, created_at FROM analyses ORDER BY id DESC LIMIT 10"
        ).fetchall()
    return jsonify([dict(row) for row in rows])

@app.errorhandler(413)
def file_too_large(_error):
    return jsonify({"error": "File is too large. Maximum upload size is 5 MB."}), 413

if __name__ == "__main__":
    init_db()
    app.run(host="127.0.0.1", port=5000, debug=True)
