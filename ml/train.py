import json
import os
import sys
from datetime import datetime, timezone
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score, roc_auc_score
from sklearn.model_selection import StratifiedKFold, cross_validate
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
BACKEND_DIR = os.path.join(ROOT_DIR, "backend")
ARTIFACTS_DIR = os.path.join(os.path.dirname(__file__), "artifacts")
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

FEATURE_COLUMNS = [
    "cgpa",
    "backlogs",
    "tenth_pct",
    "twelfth_pct",
    "projects_count",
    "internships_count",
    "certifications_count",
    "skills_count",
    "avg_skill_level",
    "aptitude_avg",
    "coding_avg",
    "communication_score",
]

FEATURE_LABELS = {
    "cgpa": "CGPA",
    "backlogs": "Active Backlogs",
    "tenth_pct": "10th Percentage",
    "twelfth_pct": "12th Percentage",
    "projects_count": "Projects Built",
    "internships_count": "Internships",
    "certifications_count": "Certifications",
    "skills_count": "Skill Count",
    "avg_skill_level": "Avg Skill Proficiency",
    "aptitude_avg": "Aptitude Quiz Avg",
    "coding_avg": "Coding/DSA Quiz Avg",
    "communication_score": "Communication / Mock Interview",
}


def load_training_dataframe() -> pd.DataFrame:
    os.chdir(BACKEND_DIR)
    from app.core.database import SessionLocal
    from app.models.platform import PlacementHistory

    db = SessionLocal()
    try:
        rows = db.query(PlacementHistory).all()
        if len(rows) < 50:
            raise RuntimeError("Not enough rows in placement_history; run scripts/seed.py first.")
        data = [
            {
                "cgpa": r.cgpa,
                "backlogs": r.backlogs,
                "tenth_pct": r.tenth_pct,
                "twelfth_pct": r.twelfth_pct,
                "projects_count": r.projects_count,
                "internships_count": r.internships_count,
                "certifications_count": r.certifications_count,
                "skills_count": r.skills_count,
                "avg_skill_level": r.avg_skill_level,
                "aptitude_avg": r.aptitude_avg,
                "coding_avg": r.coding_avg,
                "communication_score": r.communication_score,
                "placed": r.placed,
                "package_lpa": r.package_lpa,
            }
            for r in rows
        ]
        return pd.DataFrame(data)
    finally:
        db.close()


def train_and_evaluate(version_tag: str | None = None) -> dict:
    os.makedirs(ARTIFACTS_DIR, exist_ok=True)
    df = load_training_dataframe()
    X = df[FEATURE_COLUMNS]
    y = df["placed"].astype(int)

    candidates = {
        "LogisticRegression": Pipeline([
            ("scaler", StandardScaler()),
            ("clf", LogisticRegression(max_iter=1000, random_state=42)),
        ]),
        "RandomForest": RandomForestClassifier(
            n_estimators=180, max_depth=8, min_samples_leaf=3, random_state=42
        ),
        "XGBoost": XGBClassifier(
            n_estimators=160,
            max_depth=4,
            learning_rate=0.08,
            subsample=0.85,
            colsample_bytree=0.85,
            eval_metric="logloss",
            random_state=42,
        ),
    }

    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    comparison = []
    best_name = None
    best_score = -1.0
    best_estimator = None

    for name, est in candidates.items():
        scores = cross_validate(
            est,
            X,
            y,
            cv=cv,
            scoring=["f1", "roc_auc", "accuracy"],
            n_jobs=1,
        )
        mean_f1 = float(np.mean(scores["test_f1"]))
        mean_auc = float(np.mean(scores["test_roc_auc"]))
        mean_acc = float(np.mean(scores["test_accuracy"]))
        composite = (mean_f1 + mean_auc) / 2.0

        comparison.append({
            "model": name,
            "cv_f1": round(mean_f1, 4),
            "cv_roc_auc": round(mean_auc, 4),
            "cv_accuracy": round(mean_acc, 4),
            "composite_score": round(composite, 4),
        })
        if composite > best_score:
            best_score = composite
            best_name = name
            best_estimator = est

    assert best_estimator is not None and best_name is not None
    best_estimator.fit(X, y)

    # Full-fit training reference stats & package regressor on placed cohort
    placed_df = df[df["placed"] == 1]
    pkg_reg = RandomForestRegressor(n_estimators=120, max_depth=7, random_state=42)
    pkg_reg.fit(placed_df[FEATURE_COLUMNS], placed_df["package_lpa"])

    y_pred = best_estimator.predict(X)
    y_prob = best_estimator.predict_proba(X)[:, 1]
    version = version_tag or datetime.now(timezone.utc).strftime("v%Y%m%d-%H%M%S")

    metadata = {
        "model_version": version,
        "winning_model": best_name,
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "training_rows": int(len(df)),
        "placed_rate": round(float(y.mean()), 4),
        "feature_columns": FEATURE_COLUMNS,
        "feature_labels": FEATURE_LABELS,
        "feature_means": {col: round(float(X[col].mean()), 3) for col in FEATURE_COLUMNS},
        "cv_comparison": comparison,
        "in_sample_f1": round(float(f1_score(y, y_pred)), 4),
        "in_sample_roc_auc": round(float(roc_auc_score(y, y_prob)), 4),
        "in_sample_accuracy": round(float(accuracy_score(y, y_pred)), 4),
        "fairness_note": "Strictly excludes protected attributes (gender, caste, religion, ethnicity).",
    }

    joblib.dump(best_estimator, os.path.join(ARTIFACTS_DIR, "placement_model.joblib"))
    joblib.dump(pkg_reg, os.path.join(ARTIFACTS_DIR, "package_model.joblib"))
    # Save small background sample for Kernel/Tree SHAP if needed
    X.sample(min(100, len(X)), random_state=42).to_pickle(
        os.path.join(ARTIFACTS_DIR, "shap_background.pkl")
    )
    with open(os.path.join(ARTIFACTS_DIR, "model_metadata.json"), "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2)

    print(f"Trained PlaceIQ ML pipeline -> Winner: {best_name} ({version})")
    for row in comparison:
        print(f"  {row['model']}: F1={row['cv_f1']}, ROC-AUC={row['cv_roc_auc']}, Acc={row['cv_accuracy']}")
    return metadata


if __name__ == "__main__":
    train_and_evaluate()
