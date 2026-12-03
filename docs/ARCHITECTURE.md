# PlaceIQ Architecture, ER & Data-Flow Diagrams

## 1. System Architecture
```mermaid
flowchart LR
  Browser["React 18 + Vite + Tailwind (Student / TPO / Recruiter)"] -->|HTTPS + JWT| API["FastAPI /api/v1"]
  API -->|SQLAlchemy 2 ORM| DB[("PostgreSQL / SQLite")]
  API -->|Joblib + SHAP| ML["ML Placement Predictor"]
  API -->|PyMuPDF + python-docx + TF-IDF| NLP["Resume Analyzer & JD Matcher"]
  API -->|Server-side Key / Mock Fallback| Gemini["Gemini AI Service"]
```

## 2. Entity-Relationship (ER) Diagram
```mermaid
erDiagram
  USERS ||--o| STUDENTS : has
  USERS ||--o| RECRUITERS : has
  USERS ||--o{ NOTIFICATIONS : receives
  STUDENTS ||--o{ STUDENT_SKILLS : possesses
  SKILLS ||--o{ STUDENT_SKILLS : catalog
  STUDENTS ||--o{ PROJECTS : builds
  STUDENTS ||--o{ INTERNSHIPS : completes
  STUDENTS ||--o{ CERTIFICATIONS : earns
  STUDENTS ||--o{ RESUMES : uploads
  STUDENTS ||--o{ PREDICTIONS : receives
  STUDENTS ||--o{ ROADMAPS : follows
  STUDENTS ||--o{ QUIZ_ATTEMPTS : takes
  STUDENTS ||--o{ MOCK_INTERVIEWS : practices
  COMPANIES ||--o{ RECRUITERS : employs
  COMPANIES ||--o{ JOBS : posts
  JOBS ||--o{ DRIVES : schedules
  JOBS ||--o{ APPLICATIONS : receives
  STUDENTS ||--o{ APPLICATIONS : submits
```

## 3. Data-Flow Diagram (DFD — ML & Drive Pipeline)
```mermaid
flowchart TD
  S["Student Profile, Quiz & Mock Scores"] --> FE["Feature Extractor (12 non-protected features)"]
  FE --> ML["Trained Classifier + Package Regressor"]
  ML --> SHAP["SHAP Explainer (Top Drivers)"]
  SHAP --> UI["Prediction Dashboard + What-If Simulator"]
  TPO["TPO Creates Drive (CGPA, Backlogs, Branches)"] --> ELIG["Eligibility Engine"]
  ELIG --> NOTIF["Auto-Notify Eligible Students (In-App + EmailLog)"]
```
