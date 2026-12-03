# PlaceIQ — AI Career Intelligence & Placement Prediction Platform

PlaceIQ is a full-stack + ML campus placement operating system built with **React + Vite + TypeScript + Tailwind CSS**, **FastAPI + SQLAlchemy 2 + Alembic**, and **scikit-learn + XGBoost + SHAP**.

---

## Quick Start (Under 5 Commands)

```bash
# 1. Install backend & frontend dependencies
cd backend && pip install -r requirements.txt && cd ../frontend && npm install && cd ..

# 2. Apply database migrations & seed 150 students, 15 companies, 30 jobs, 250 quizzes, 1000 ML rows
cd backend && alembic upgrade head && python ../scripts/seed.py && cd ..

# 3. Train placement ML pipeline & save joblib + SHAP artifacts
python ml/train.py

# 4. Run Backend (terminal 1) & Frontend (terminal 2)
cd backend && uvicorn app.main:app --reload --port 8000
cd frontend && npm run dev -- --port 5173
```

### Or One-Command Docker Compose
```bash
docker compose up --build
```

- **Frontend**: `http://localhost:5173`
- **Backend API & OpenAPI Docs**: `http://localhost:8000/docs`

---

## Environment Variables (`.env.example`)
| Variable | Purpose | Default |
|---|---|---|
| `DATABASE_URL` | PostgreSQL or SQLite URI | `sqlite:///./placeiq.db` |
| `JWT_SECRET_KEY` | HS256 signing secret | dev placeholder |
| `GEMINI_API_KEY` | Optional Gemini API key (server-side only; mock AI engine runs automatically if empty) | `""` |
| `GEMINI_MODEL` | Gemini model ID | `gemini-2.5-flash` |
| `CORS_ORIGINS` | Allowed frontend origins | `http://localhost:5173` |
| `VITE_API_URL` | Frontend API base URL | `http://localhost:8000/api/v1` |

---

## Default Seeded Logins (Per Role)
| Role | Email | Password | Portal Route |
|---|---|---|---|
| **Student** | `student1@placeiq.edu` (up to `student150@placeiq.edu`) | `Student@123` | `/student` |
| **TPO / Admin** | `tpo@placeiq.edu` | `Admin@123` | `/admin` |
| **Recruiter** | `recruiter1@techcorp.com` / `recruiter2@cloudnova.io` | `Recruiter@123` | `/recruiter` |

---

## Documentation Index
- [Architecture, ER & Data-Flow Diagrams](docs/ARCHITECTURE.md)
- [REST API v1 Summary](docs/API_SUMMARY.md)
- [ML Model Card & Fairness Note](ml/MODEL_CARD.md)
- [User Manual](docs/USER_MANUAL.md)
- [10-Minute Viva Presentation Demo Script](docs/VIVA_DEMO_SCRIPT.md)
