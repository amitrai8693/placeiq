# PlaceIQ REST API v1 Summary

Interactive OpenAPI documentation is served live at `GET /docs`.

| Domain | Prefix | Key Endpoints |
|---|---|---|
| **Auth & RBAC** | `/api/v1/auth` | `POST /register`, `POST /login`, `POST /refresh`, `POST /logout`, `POST /forgot-password`, `GET /me` |
| **Student Profile** | `/api/v1/students` | `GET /me`, `PUT /me` (with live completeness score & missing items) |
| **Skills** | `/api/v1/skills` | `GET ""`, `POST /me`, `DELETE /me/{skill_id}` |
| **Projects & Exp** | `/api/v1/projects` | `POST/PUT/DELETE ""`, `POST/DELETE /internships`, `POST/DELETE /certifications` |
| **Resume Builder** | `/api/v1/resumes` | `POST /export-pdf` (ATS single-column PDF export) |
| **AI Resume Analyzer** | `/api/v1/analyzer` | `POST /analyze` (PDF/DOCX upload + JD match), `GET /history`, `GET /open-jobs` |
| **ML Predictions** | `/api/v1/predictions` | `GET /me`, `POST /simulate` (What-If), `GET /model-card`, `POST /retrain` (Admin) |
| **Roles & Skill Gap** | `/api/v1/roles` | `GET ""`, `GET /skill-gap` |
| **Roadmaps** | `/api/v1/roadmaps` | `GET /me`, `POST /generate`, `PATCH /{id}/tasks` |
| **Jobs & Applications** | `/api/v1/jobs`, `/api/v1/applications` | `GET /jobs/recommended`, `GET /applications/me`, `POST /applications`, `DELETE /applications/{id}` |
| **Practice Quizzes** | `/api/v1/quizzes` | `GET ""`, `GET /{id}`, `POST /{id}/submit`, `GET /stats/me` |
| **AI Mock Interview** | `/api/v1/interviews` | `POST /start`, `POST /{id}/answer`, `GET /history` |
| **Career Chatbot** | `/api/v1/chat` | `GET /history`, `POST /message`, `POST /stream` |
| **TPO / Admin** | `/api/v1/admin` | `GET /analytics`, `GET /students`, `POST /students/import-csv`, `GET /at-risk`, `POST /nudge`, `GET/POST /drives`, `PATCH /drives/bulk-status`, `GET /reports/export`, `GET/POST /announcements`, `GET /audit-logs` |
| **Recruiter** | `/api/v1/recruiter` | `GET/PUT /company`, `GET/POST/PUT /jobs`, `GET /candidates`, `PATCH /applications/{id}` |
| **Common** | `/api/v1/common` | `GET /notifications`, `PATCH /notifications/{id}/read`, `POST /notifications/read-all`, `GET /alumni`, `GET /market-trends`, `GET /search`, `POST /change-password`, `GET /export-data`, `DELETE /delete-account` |
