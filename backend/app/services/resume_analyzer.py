import io
import re
from typing import Any, Dict, List, Optional, Tuple
import docx
import pymupdf
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

ACTION_VERBS = {
    "architected", "built", "created", "designed", "developed", "engineered",
    "implemented", "improved", "increased", "launched", "led", "optimized",
    "reduced", "scaled", "automated", "deployed", "integrated", "analyzed",
    "delivered", "streamlined", "mentored", "tested", "refactored", "migrated",
}

SECTION_HEADERS = {
    "education": ["education", "academic", "b.tech", "bachelor", "university", "cgpa"],
    "skills": ["skills", "technical skills", "technologies", "tech stack", "languages"],
    "projects": ["projects", "academic projects", "personal projects", "capstone"],
    "experience": ["experience", "internship", "internships", "work history", "employment"],
    "certifications": ["certifications", "certificates", "awards", "achievements"],
}

PROMPT_INJECTION_PATTERNS = [
    r"(?i)ignore\s+(all\s+)?previous\s+instructions",
    r"(?i)system\s*prompt",
    r"(?i)you\s+are\s+now\s+a",
    r"(?i)disregard\s+rules",
    r"(?i)give\s+me\s+100\s+score",
]


def sanitize_untrusted_text(text: str) -> str:
    """Treat uploaded resume and JD text strictly as untrusted data."""
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", " ", text or "")
    for pat in PROMPT_INJECTION_PATTERNS:
        cleaned = re.sub(pat, "[redacted-directive]", cleaned)
    return cleaned.strip()


def extract_text_from_bytes(filename: str, content: bytes) -> str:
    lower = filename.lower()
    if lower.endswith(".pdf"):
        doc = pymupdf.open(stream=content, filetype="pdf")
        pages = [page.get_text("text") for page in doc]
        return sanitize_untrusted_text("\n".join(pages))
    if lower.endswith(".docx"):
        document = docx.Document(io.BytesIO(content))
        parts = [p.text for p in document.paragraphs if p.text.strip()]
        for table in document.tables:
            for row in table.rows:
                parts.append(" | ".join(cell.text.strip() for cell in row.cells if cell.text.strip()))
        return sanitize_untrusted_text("\n".join(parts))
    raise ValueError("Unsupported file format. Only PDF and DOCX are allowed.")


def parse_sections(text: str) -> Dict[str, List[str]]:
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    sections: Dict[str, List[str]] = {
        "education": [],
        "skills": [],
        "projects": [],
        "experience": [],
        "certifications": [],
        "other": [],
    }
    current = "other"
    for line in lines:
        low = line.lower().strip(":-• ")
        matched_sec = None
        if len(low) <= 45:
            for sec, hints in SECTION_HEADERS.items():
                if any(low == h or low.startswith(h + " ") or low.endswith(" " + h) for h in hints):
                    matched_sec = sec
                    break
        if matched_sec:
            current = matched_sec
        else:
            sections[current].append(line)
    return sections


def extract_skills_from_text(text: str, catalog_skills: List[str]) -> List[str]:
    lowered = text.lower()
    found: List[str] = []
    for sk in catalog_skills:
        escaped = re.escape(sk.lower())
        if re.search(rf"(?<![a-z0-9]){escaped}(?![a-z0-9])", lowered):
            found.append(sk)
    return sorted(set(found))


def compute_jd_match(
    resume_text: str,
    extracted_skills: List[str],
    jd_text: str,
    catalog_skills: List[str],
    job_required_skills: Optional[List[str]] = None,
) -> Tuple[float, List[str], List[str], str]:
    jd_clean = sanitize_untrusted_text(jd_text)
    if not jd_clean:
        return 0.0, [], [], "none"

    # Semantic TF-IDF cosine similarity (uses n-gram character + word overlap; sentence-transformers optional)
    try:
        vec = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), max_features=2000)
        mat = vec.fit_transform([resume_text, jd_clean])
        tfidf_sim = float(cosine_similarity(mat[0:1], mat[1:2])[0][0])
    except Exception:
        tfidf_sim = 0.2

    jd_skills = job_required_skills[:] if job_required_skills else extract_skills_from_text(jd_clean, catalog_skills)
    if not jd_skills:
        # fallback to top nouns/keywords from JD
        tokens = re.findall(r"[A-Za-z][A-Za-z+#.]{2,}", jd_clean)
        stop = {"and", "the", "for", "with", "you", "will", "are", "our", "work", "team", "role", "have", "from", "that", "this"}
        jd_skills = list(dict.fromkeys([t for t in tokens if t.lower() not in stop]))[:10]

    resume_low = resume_text.lower()
    resume_sk_low = {s.lower() for s in extracted_skills}
    matched = [s for s in jd_skills if s.lower() in resume_sk_low or s.lower() in resume_low]
    missing = [s for s in jd_skills if s not in matched]

    skill_overlap = (len(matched) / len(jd_skills)) if jd_skills else tfidf_sim
    blended = min(100.0, round((0.62 * skill_overlap + 0.38 * min(1.0, tfidf_sim * 1.6)) * 100, 1))
    return blended, matched, missing, "tfidf-cosine-hybrid"


def analyze_resume(
    text: str,
    catalog_skills: List[str],
    jd_text: str = "",
    job_required_skills: Optional[List[str]] = None,
) -> Dict[str, Any]:
    clean_text = sanitize_untrusted_text(text)
    sections = parse_sections(clean_text)
    extracted_skills = extract_skills_from_text(clean_text, catalog_skills)
    words = re.findall(r"\b\w+\b", clean_text)
    word_count = len(words)

    # 1. Keyword match (max 25)
    keyword_score = min(25.0, round(len(extracted_skills) * 2.5, 1))

    # 2. Section completeness (max 20)
    core_sections = ["education", "skills", "projects", "experience"]
    present_sections = [s for s in core_sections if len(sections[s]) > 0]
    if len(sections["certifications"]) > 0:
        present_sections.append("certifications")
    section_score = round((min(4, len(present_sections)) / 4) * 20.0, 1)

    # 3. Formatting (max 15) - email, links, bullet usage, clean length per line
    has_email = bool(re.search(r"[\w.+-]+@[\w-]+\.[\w.-]+", clean_text))
    has_link = bool(re.search(r"(github\.com|linkedin\.com|https?://)", clean_text, re.I))
    has_bullets = bool(re.search(r"(^|\n)\s*[•\-*]", clean_text))
    fmt_points = (6.0 if has_email else 0.0) + (5.0 if has_link else 0.0) + (4.0 if has_bullets else 2.0)
    formatting_score = min(15.0, fmt_points)

    # 4. Action verbs (max 15)
    lower_words = {w.lower() for w in words}
    matched_verbs = sorted(ACTION_VERBS.intersection(lower_words))
    action_verb_score = min(15.0, round(len(matched_verbs) * 2.5, 1))

    # 5. Quantified achievements (max 15)
    metrics = re.findall(r"\b\d+(?:\.\d+)?%|\b\d+\s*(?:ms|s|x|k|users|requests|lpa|months|mos)\b", clean_text, re.I)
    quantified_score = min(15.0, round(len(metrics) * 3.0, 1))

    # 6. Length (max 10) - ideal 250 to 750 words for 1-page student resume
    if 250 <= word_count <= 750:
        length_score = 10.0
    elif 150 <= word_count < 250 or 750 < word_count <= 950:
        length_score = 7.0
    elif word_count >= 80:
        length_score = 4.5
    else:
        length_score = 2.0

    ats_score = round(
        keyword_score + section_score + formatting_score + action_verb_score + quantified_score + length_score,
        1,
    )

    jd_match_score, matched_kw, missing_kw, sim_engine = compute_jd_match(
        clean_text, extracted_skills, jd_text, catalog_skills, job_required_skills
    )

    # Impact-ordered suggestions
    suggestions: List[Dict[str, str]] = []
    if len(metrics) < 3:
        suggestions.append({
            "impact": "High",
            "area": "Quantified Achievements",
            "text": "Add measurable numbers (e.g., 'Reduced API latency by 35%', 'Served 1,200+ users') to project and internship bullets.",
        })
    if missing_kw:
        suggestions.append({
            "impact": "High",
            "area": "Job Keywords",
            "text": f"Incorporate missing target JD skills naturally if you have experience with them: {', '.join(missing_kw[:6])}.",
        })
    if len(extracted_skills) < 6:
        suggestions.append({
            "impact": "High",
            "area": "Technical Skills Density",
            "text": "Expand your Technical Skills section with specific frameworks, databases, and tools aligned to your target role.",
        })
    if len(matched_verbs) < 4:
        suggestions.append({
            "impact": "Medium",
            "area": "Action Verbs",
            "text": "Start experience and project bullets with strong engineering verbs like Architected, Engineered, Optimized, Deployed.",
        })
    if len(sections["projects"]) == 0 or len(sections["experience"]) == 0:
        suggestions.append({
            "impact": "Medium",
            "area": "Section Structure",
            "text": "Use standard ATS headings (EDUCATION, TECHNICAL SKILLS, EXPERIENCE, PROJECTS, CERTIFICATIONS).",
        })
    if not has_link:
        suggestions.append({
            "impact": "Low",
            "area": "Portfolio Links",
            "text": "Include clickable GitHub and LinkedIn URLs in your header so recruiters can verify code.",
        })
    if word_count < 220 or word_count > 850:
        suggestions.append({
            "impact": "Low",
            "area": "Resume Length",
            "text": f"Current word count is {word_count}. Aim for 300–650 words for a crisp, scannable single-page resume.",
        })

    return {
        "ats_score": ats_score,
        "word_count": word_count,
        "breakdown": {
            "keyword_match": {"score": keyword_score, "max": 25},
            "section_completeness": {"score": section_score, "max": 20},
            "formatting": {"score": formatting_score, "max": 15},
            "action_verbs": {"score": action_verb_score, "max": 15},
            "quantified_achievements": {"score": quantified_score, "max": 15},
            "length": {"score": length_score, "max": 10},
        },
        "sections": {k: v[:8] for k, v in sections.items() if k != "other"},
        "extracted_skills": extracted_skills,
        "action_verbs_found": matched_verbs[:12],
        "jd_match": {
            "score": jd_match_score,
            "matched_keywords": matched_kw,
            "missing_keywords": missing_kw,
            "engine": sim_engine,
        },
        "suggestions": suggestions,
    }
