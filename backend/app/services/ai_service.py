import re
from typing import Any, Dict, List
import httpx
from app.core.config import get_settings

settings = get_settings()

UNSAFE_TOPICS = [
    "hack", "exploit", "bypass", "cheat", "steal", "weapon", "bomb",
    "gambling", "politics", "celebrity gossip", "write malware", "ddos",
]

MOCK_QUESTIONS = {
    "Technical": {
        "Easy": [
            "Explain the difference between a list and a tuple in Python, or var/let/const in JavaScript.",
            "What is indexing in SQL databases and when can an index hurt write performance?",
            "Walk through how HTTP GET differs from POST and what status codes 200, 401, and 403 mean.",
        ],
        "Medium": [
            "Design a rate-limited REST API endpoint. How do you choose between token bucket and sliding window?",
            "Explain ACID properties in relational databases and give an example of a race condition prevented by transactions.",
            "How would you optimize a slow React dashboard rendering 5,000 rows from an API?",
        ],
        "Hard": [
            "Architect a scalable campus placement notification system handling 50,000 concurrent drive alerts.",
            "Compare tree-based ML models (XGBoost) vs Logistic Regression for tabular prediction when interpretability matters.",
            "Explain how you prevent SQL injection, XSS, and prompt injection in an AI-powered web application.",
        ],
    },
    "HR": {
        "Easy": ["Tell me about yourself and why you are interested in this role."],
        "Medium": ["What is one technical mistake you made in a project, and how did you resolve it?"],
        "Hard": ["If you receive two competing campus offers or tight deadlines, how do you handle ethical trade-offs?"],
    },
    "Behavioral": {
        "Easy": ["Describe a team project where you helped unblock a teammate."],
        "Medium": ["Tell me about a time you had to learn a completely new framework under a tight deadline (STAR format)."],
        "Hard": ["Describe a disagreement with a teammate on technical architecture and how you reached consensus."],
    },
}


def get_interview_questions(role: str, difficulty: str) -> List[Dict[str, str]]:
    diff = difficulty if difficulty in ("Easy", "Medium", "Hard") else "Medium"
    tech_pool = MOCK_QUESTIONS["Technical"][diff]
    hr_q = MOCK_QUESTIONS["HR"][diff][0]
    beh_q = MOCK_QUESTIONS["Behavioral"][diff][0]
    return [
        {"category": "Technical", "question": f"[{role}] {tech_pool[0]}"},
        {"category": "Technical", "question": f"[{role}] {tech_pool[1]}"},
        {"category": "Behavioral", "question": beh_q},
        {"category": "HR", "question": hr_q},
    ]


async def evaluate_interview_answer(
    role: str,
    difficulty: str,
    category: str,
    question: str,
    answer: str,
) -> Dict[str, Any]:
    if settings.GEMINI_API_KEY:
        try:
            prompt = (
                f"You are a senior technical interviewer evaluating a candidate for {role} ({difficulty}). "
                f"Category: {category}. Question: {question}\nCandidate Answer: {answer}\n"
                "Return JSON with keys: score (1-10 number), strengths (list of 2 strings), "
                "improvements (list of 2 strings), sample_answer (concise ideal answer string)."
            )
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{settings.GEMINI_MODEL}:generateContent?key={settings.GEMINI_API_KEY}"
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.post(url, json={"contents": [{"parts": [{"text": prompt}]}]})
                if resp.status_code == 200:
                    data = resp.json()
                    txt = data["candidates"][0]["content"]["parts"][0]["text"]
                    import json
                    match = re.search(r"\{.*\}", txt, re.S)
                    if match:
                        parsed = json.loads(match.group(0))
                        parsed["engine"] = "gemini-api"
                        return parsed
        except Exception:
            pass

    # Deterministic Mock AI Evaluation Engine (clearly marked)
    words = re.findall(r"\b\w+\b", answer or "")
    wc = len(words)
    has_tech_terms = any(
        k in answer.lower()
        for k in ("complexity", "index", "cache", "api", "async", "database", "react", "model", "metric", "star", "team", "test", "scale", "o(")
    )
    has_numbers = bool(re.search(r"\d+", answer or ""))

    base = 4.5
    if wc >= 25:
        base += 1.8
    elif wc >= 12:
        base += 1.0
    if has_tech_terms:
        base += 1.7
    if has_numbers:
        base += 1.0
    score = round(min(9.5, max(2.0, base)), 1)

    strengths = []
    if wc >= 18:
        strengths.append("Provided a structured, detailed explanation rather than a one-line reply.")
    if has_tech_terms:
        strengths.append("Used concrete engineering/domain terminology relevant to the role.")
    if not strengths:
        strengths.append("Clear, direct communication style.")

    improvements = []
    if wc < 25:
        improvements.append("Elaborate with a concrete example, edge case, or trade-off analysis.")
    if not has_numbers:
        improvements.append("Quantify impact or complexity (e.g., Big-O time/space, latency %, or team size).")
    if category == "Behavioral" and "result" not in answer.lower():
        improvements.append("Frame behavioral stories using Situation → Task → Action → Result (STAR).")

    sample = (
        f"For a {role} role, a strong answer defines the core concept first, compares trade-offs (e.g., latency vs consistency or O(log n) vs O(n)), "
        "and closes with a real project example showing measurable impact."
    )

    return {
        "score": score,
        "strengths": strengths,
        "improvements": improvements,
        "sample_answer": sample,
        "engine": "mock-ai-engine (set GEMINI_API_KEY for live LLM)",
    }


async def generate_career_chat_reply(
    message: str,
    student_context: Dict[str, Any],
) -> Dict[str, Any]:
    low = (message or "").lower()
    if any(bad in low for bad in UNSAFE_TOPICS):
        return {
            "reply": "I can only assist with campus placements, career planning, resume optimization, interview prep, and technical skills. Please ask a career-related question!",
            "engine": "safety-guardrail",
            "refused": True,
        }

    # Check unrelated non-career queries (e.g., recipes/weather)
    career_hints = (
        "job", "placement", "resume", "ats", "skill", "interview", "cgpa", "backlog",
        "roadmap", "company", "salary", "lpa", "dsa", "python", "react", "ml", "ai",
        "project", "internship", "career", "role", "prepare", "quiz", "drive", "hello", "hi", "help",
    )
    if len(low.split()) > 4 and not any(h in low for h in career_hints):
        return {
            "reply": "I'm your PlaceIQ Career Coach! I stay focused on your placement readiness, resume ATS feedback, target roles, and interview prep. How can I help your placement journey today?",
            "engine": "topic-guardrail",
            "refused": True,
        }

    if settings.GEMINI_API_KEY:
        try:
            sys_ctx = (
                f"You are PlaceIQ Career Coach for student {student_context.get('name')} "
                f"({student_context.get('branch')}, CGPA {student_context.get('cgpa')}, "
                f"Target: {student_context.get('target_role')}, Placement Prob: {student_context.get('probability')}%). "
                f"Skills: {', '.join(student_context.get('skills', [])[:10])}. "
                "Give concise, actionable, encouraging career advice."
            )
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{settings.GEMINI_MODEL}:generateContent?key={settings.GEMINI_API_KEY}"
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.post(
                    url,
                    json={"contents": [{"parts": [{"text": f"{sys_ctx}\n\nStudent Question: {message}"}]}]},
                )
                if resp.status_code == 200:
                    data = resp.json()
                    txt = data["candidates"][0]["content"]["parts"][0]["text"]
                    return {"reply": txt.strip(), "engine": "gemini-api", "refused": False}
        except Exception:
            pass

    # Context-aware deterministic fallback using server-side student profile
    name = student_context.get("name", "there").split()[0]
    cgpa = student_context.get("cgpa", 0)
    prob = student_context.get("probability", 70)
    target = student_context.get("target_role", "Software Development Engineer")
    skills = student_context.get("skills", [])

    if "resume" in low or "ats" in low:
        reply = (
            f"Hi {name}! Looking at your profile for **{target}**, make sure your resume highlights quantified outcomes "
            f"(e.g., latency reduced by X%) and surfaces your top skills ({', '.join(skills[:5]) or 'add skills in Profile'}). "
            "Run a quick scan in **AI Resume Analyzer** to check your 6-factor ATS score!"
        )
    elif "interview" in low or "dsa" in low or "prepare" in low:
        reply = (
            f"With a CGPA of **{cgpa}** and current ML readiness of **{prob}%**, focus your prep on: "
            f"1) Medium DSA problems (trees, DP, sliding window), 2) Core CS (DBMS/OS/CN), and "
            f"3) Completing 2 sessions in **Mock Interview** tailored to **{target}**."
        )
    elif "skill" in low or "roadmap" in low or "gap" in low:
        reply = (
            f"You currently have **{len(skills)} verified skills**. Visit **Skill Gap** for **{target}** to inspect any missing skills, "
            "then generate your adaptive weekly **Learning Roadmap**."
        )
    else:
        reply = (
            f"Hey {name}! Your current PlaceIQ placement probability is **{prob}%** for **{target}** "
            f"(CGPA {cgpa}, {len(skills)} skills). Ask me about improving your ATS score, closing skill gaps, "
            "preparing for upcoming campus drives, or mock interview tips!"
        )

    return {
        "reply": reply,
        "engine": "mock-ai-engine (set GEMINI_API_KEY for live Gemini)",
        "refused": False,
    }
