# PlaceIQ Placement Prediction Model Card

## Model Overview
- **Purpose**: Predict campus placement readiness probability (`0-100%`), risk tier (`Low`, `Medium`, `High`), and expected compensation band (`LPA`) for final-year undergraduate students.
- **Candidate Models Evaluated**:
  1. Logistic Regression (`StandardScaler` + L2-regularized LogisticRegression)
  2. Random Forest Classifier (`n_estimators=180, max_depth=8`)
  3. XGBoost Classifier (`n_estimators=160, max_depth=4, lr=0.08`)
- **Selection Criterion**: 5-fold Stratified Cross-Validation composite of **F1-score** and **ROC-AUC**.
- **Explainability**: Per-student **SHAP** attributions (`LinearExplainer` / `TreeExplainer`) surfacing top positive and negative drivers.

## Training Data & Roster Separation
- Source: `placement_history` table (1,000 historical/synthetic campus placement records across 2022–2025 cohorts).
- **Real Roster Isolation**: The real MCA FY student roster (`students` table) has no placement outcomes and is **never used as ML training data**; it is used strictly for inference after a student activates their account and fills minimum profile fields.
- Features (12 non-protected academic & readiness signals):
  - `cgpa`, `backlogs`, `tenth_pct`, `twelfth_pct`
  - `projects_count`, `internships_count`, `certifications_count`
  - `skills_count`, `avg_skill_level`
  - `aptitude_avg`, `coding_avg`, `communication_score`

## Fairness & Ethics Note
- **Protected & Identifier Attributes Excluded**: Gender, caste, religion, ethnicity, socioeconomic status, home location, **`batch_division` (A–E)**, and **`roll_no`** are **never collected or used** as model features.
- **Intended Use**: Career coaching, early academic intervention ("At-Risk Radar"), and student self-reflection via the What-If simulator.
- **Prohibited Use**: Must NOT be used to automatically reject or bar students from applying to eligible drives.

## Limitations
- Trained on synthetic-calibrated campus distributions; accuracy on external colleges requires local historical retraining via the Admin `/api/v1/predictions/retrain` endpoint.
- Soft skills and domain-specific interview dynamics are approximated via mock interview & quiz averages.
