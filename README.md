# PlaceIQ — AI Career Intelligence & Placement Prediction Platform

**PlaceIQ** is a full-stack, Neo-Brutalist **AI Campus Placement Operating System** built as an **MCA Semester 1 Project (2026–27)** at **Thakur Institute of Management Studies, Career Development & Research (TIMSCDR)**. It unifies explainable Machine Learning placement readiness, NLP ATS resume analysis, Gemini 3 career mentoring, and role-isolated TPO & Admin analytics on top of verified institutional placement records.

- **Live Production App:** [https://placeiq86.vercel.app/](https://placeiq86.vercel.app/)
- **Authors:** **Amit Rai** (Batch D, Roll No. 185) & **Shrishti Modi** (Batch C, Roll No. 143)
- **Project Mentor:** **Mira Gohil** | **Institute:** TIMSCDR, Mumbai

---

## Core Architecture & Highlights

| Layer | Technologies Used | Verified Scale / Role |
|---|---|---|
| **Frontend UI** | React 18.3, TypeScript 5, Vite 6, Tailwind CSS, Recharts, TanStack Query v5 | 3 role portals (`Student`, `TPO`, `Admin`), Accessibility Drawer (`High Contrast`, `Dark Mode`, `Large Text`, `Reduce Motion`), SSE streaming UI |
| **Backend API** | FastAPI (Python 3.12), Pydantic v2, Uvicorn | `18` domain routers exposing **`128` OpenAPI operations** under `/api/v1` + WebSocket Live Voice relay |
| **Database & ORM** | SQLAlchemy 2.0, Alembic, Neon Serverless PostgreSQL (Prod), SQLite (Dev) | **`50` normalized tables** with strict check constraints & foreign-key integrity |
| **Machine Learning** | Scikit-learn, XGBoost, SHAP, Joblib | 5-Fold Stratified CV across 12 non-protected features (`LogisticRegression` winner: **`0.9932` ROC-AUC**, `0.9769` F1, `96.5%` accuracy) + `RandomForestRegressor` LPA estimator |
| **NLP & Documents** | PyMuPDF (`fitz`), `python-docx`, `scikit-learn` TF-IDF, ReportLab, OpenPyXL | 6-factor 100-pt ATS Resume Analyzer with prompt-injection sanitization, 3-template PDF Resume Builder, `.xlsx`/`.pdf` TPO exports |
| **Generative AI** | Google `google-genai` SDK (`gemini-3-flash-preview` & `gemini-3.1-flash-live-preview`) | Context-grounded `<5s` SSE Career AI Coach (12s failover), Multilingual Hybrid Voice/Text Mock Interviews |
| **Security & Auth** | PyJWT (`HS256`), `bcrypt` (cost 12), Brevo SMTP HTTP API v3 | `@gmail.com` allowlist, MCA FY roster claim, 6-digit HMAC-SHA256 OTP (`3m` Admin / `5m` Student), last-2 password history guard, `HttpOnly SameSite=Strict` refresh cookies, Admin step-up auth |

---

## Portal Capabilities

### 1. Student Intelligence Portal (`/dashboard`, `/student/*`)
- **Roster Claim & Two-Step OTP Login:** Claim pre-loaded MCA First Year records (`Batches A–E`, 300 roster rows) with live password policy strength meter and 6-digit HMAC-SHA256 Email OTP 2FA.
- **Profile, Skills Matrix & ML Lock Gate:** Manage academics (`CGPA`, active backlogs, `10th`/`12th %`), `1–5` proficiency ratings across 45 catalog skills, projects, internships, and certifications. `compute_completeness()` enforces 4 core prerequisites before unlocking ML predictions.
- **ATS Resume Builder & AI Analyzer:** Sync profile data directly into 3 single-column ATS PDF templates (ReportLab) or upload PDF/DOCX resumes for 6-factor ATS scoring (`0–100`) and TF-IDF cosine Job Description matching.
- **Explainable ML & What-If Simulator:** Inspect predicted placement probability, risk tier, expected LPA band, per-student **SHAP** push/pull bars, and test interactive `POST /predictions/simulate` sliders.
- **Skill Gap Radar, Roadmaps, Drives & Practice:** Benchmark skills against 20 industry roles via Recharts Radar charts, generate adaptive weekly roadmaps, apply to eligibility-verified drives (`evaluate_eligibility()`), take 10 timed quizzes (`250` questions), practice hybrid AI mock interviews, and chat with the floating **Gemini 3 Career Coach**.

### 2. TPO Placement Cell (`/tpo/*`) & Admin Control Panel (`/admin-panel/*`)
- **CSV Roster Import & Batch Dashboard:** Preview bulk student imports with dry-run row validation across Batches `A–E` before database commit.
- **ML At-Risk Student Radar & Drive Automation:** Flag high-risk candidates for mentoring nudges, create campus drives that automatically compute and notify qualifying eligible students, and export Excel/PDF cohort reports.
- **TIMSCDR Official Placement Hub:** Syncs and presents verified institutional statistics (`899` confirmed placement records, `283` recruiters, `170` training sessions, `39` alumni profiles) with source attribution and `robots.txt` compliance.
- **System Admin Governance:** Invite TPO coordinators, toggle user access, enforce step-up password confirmation on destructive actions, and inspect immutable audit/email delivery logs.

---

## Quick Start (Local Development)

### Prerequisites
- Python `3.12+`
- Node.js `18+` / `20+`
- Optional: Docker & Docker Compose, or a free Google AI Studio `GEMINI_API_KEY` + Brevo API key for live AI/email outside dev console mode.

### Setup & Run
```bash
# 1. Clone repository
git clone https://github.com/amitrai8693/placeiq.git
cd placeiq

# 2. Install backend & frontend dependencies
cd backend && pip install -r requirements.txt && cd ../frontend && npm install && cd ..

# 3. Configure environment variables
cp .env.example backend/.env

# 4. Run database migrations & train ML + SHAP artifacts
cd backend && alembic upgrade head && cd ..
python ml/train.py

# 5. Start Backend (Terminal 1) & Frontend (Terminal 2)
cd backend && uvicorn app.main:app --reload --port 8000
cd frontend && npm run dev -- --port 5173
```

- **Frontend:** `http://localhost:5173`
- **Backend API & Interactive Swagger Docs:** `http://localhost:8000/docs`

> On fresh boot, `scripts/create_admin.py` can provision an initial System Admin, after which Admin invites TPOs (`POST /api/v1/admin/tpo-invites`) and TPO imports the MCA cohort CSV (`POST /api/v1/tpo/roster/import`) so students can claim accounts via `/register`.

---

## Environment Configuration (`.env.example`)

| Variable | Purpose | Default / Example |
|---|---|---|
| `ENV` / `ENVIRONMENT` | Enables strict production checks (`postgres` + real email required when `production`) | `development` |
| `DATABASE_URL` | PostgreSQL TLS URI (prod) or SQLite URI (dev) | `sqlite:///./placeiq.db` |
| `JWT_SECRET` / `JWT_ALGORITHM` | HS256 secret signing access (`15m`/`10m` Admin) & refresh (`7d`) tokens | dev placeholder |
| `OTP_HMAC_SECRET` | Secret digest key for single-use 6-digit Email OTPs | dev placeholder |
| `EMAIL_MODE` / `BREVO_API_KEY` | Mail transport (`console` in dev; `brevo` or `resend` required in prod) | `console` |
| `ALLOWED_EMAIL_DOMAINS` | Comma-separated email domain allowlist | `gmail.com` |
| `GEMINI_API_KEY` / `GEMINI_MODEL` | Google Gemini API key and default streaming text model | `gemini-3-flash-preview` |
| `GEMINI_LIVE_MODEL` | Multimodal Gemini Live Voice session model | `gemini-3.1-flash-live-preview` |
| `CORS_ORIGINS` | Allowed frontend browser origins | `http://localhost:5173,https://placeiq86.vercel.app` |
| `VITE_API_URL` | Frontend API base URL override (`defaults to /api/v1 on remote hosts`) | `http://localhost:8000/api/v1` |

---

## ML Benchmarks & Automated QA

Evaluated in `ml/train.py` (`ml/artifacts/model_metadata.json`, `N = 1,000`, `12` academic & readiness features, 5-Fold Stratified CV):

| Model | CV F1-Score | CV ROC-AUC | CV Accuracy | Composite Score |
|---|---|---|---|---|
| **Logistic Regression (Selected)** | **0.9769** | **0.9932** | **0.9650** | **0.9851** |
| XGBoost Classifier | 0.9623 | 0.9836 | 0.9430 | 0.9729 |
| Random Forest Classifier | 0.9526 | 0.9743 | 0.9280 | 0.9635 |

### Running Tests & Static Checks
```bash
# Backend integration & security suite (25 tests)
cd backend && pytest -q

# Frontend UI & accessibility suite (12 tests)
cd frontend && npm test -- --run

# Lint, TypeScript typecheck & production bundle
cd frontend && npm run lint && npx tsc --noEmit && npm run build
```

---

## Project Structure

```text
placeiq/
├── api/                    # Vercel Serverless Python entrypoint (index.py)
├── backend/
│   ├── alembic/            # SQLAlchemy schema migrations
│   ├── app/
│   │   ├── core/           # Config, DB engine, error handlers & JWT/password security
│   │   ├── models/         # 50 normalized SQLAlchemy ORM tables
│   │   ├── routers/        # 18 FastAPI domain routers (128 endpoints)
│   │   └── services/       # ML inference, SHAP, ATS NLP, OTP, Brevo & Gemini 3 AI
│   └── tests/              # Pytest API, OTP security, Gemini & TIMSCDR hub suites
├── frontend/
│   └── src/
│       ├── components/     # Neo-Brutalist UI primitives, Accessibility & Career Coach
│       ├── pages/          # Student, TPO, Admin & TIMSCDR Hub React pages
│       └── test/           # Vitest + React Testing Library UI suite
├── ml/                     # Training pipeline (train.py), MODEL_CARD.md & artifacts
├── scripts/                # Admin provisioning, CSV roster import & Postgres sync utilities
├── docs/                   # Architecture, API Summary, User Manual & Viva Script
├── vercel.json             # Production SPA + Python Serverless rewrite routing
└── README.md
```

---

## Documentation Index
- [System Architecture, ER & Data-Flow Diagrams](docs/ARCHITECTURE.md)
- [REST API v1 Specification Summary](docs/API_SUMMARY.md)
- [ML Model Card & Fairness Audit](ml/MODEL_CARD.md)
- [Platform User Manual](docs/USER_MANUAL.md)
- [Viva Presentation & Demo Script](docs/VIVA_DEMO_SCRIPT.md)
