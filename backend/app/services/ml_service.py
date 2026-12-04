import json
import os
from typing import Any, Dict, List
import joblib
import numpy as np
import pandas as pd
import shap
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.platform import MockInterview, Prediction, Quiz, QuizAttempt
from app.models.student import Certification, Internship, Project, Student, StudentSkill

settings = get_settings()

_MODEL_STATE: Dict[str, Any] = {
    "model": None,
    "pkg_model": None,
    "metadata": None,
    "explainer": None,
    "background": None,
}


def load_models() -> None:
    model_dir = settings.ML_MODEL_DIR
    model_path = os.path.join(model_dir, "placement_model.joblib")
    pkg_path = os.path.join(model_dir, "package_model.joblib")
    meta_path = os.path.join(model_dir, "model_metadata.json")
    bg_path = os.path.join(model_dir, "shap_background.pkl")

    if not os.path.exists(model_path) or not os.path.exists(meta_path):
        return

    model = joblib.load(model_path)
    pkg_model = joblib.load(pkg_path) if os.path.exists(pkg_path) else None
    with open(meta_path, "r", encoding="utf-8") as f:
        metadata = json.load(f)
    bg = pd.read_pickle(bg_path) if os.path.exists(bg_path) else None

    explainer = None
    try:
        winner = metadata.get("winning_model", "")
        if winner == "LogisticRegression" and hasattr(model, "named_steps"):
            scaler = model.named_steps["scaler"]
            clf = model.named_steps["clf"]
            bg_scaled = scaler.transform(bg) if bg is not None else np.zeros((1, len(metadata["feature_columns"])))
            explainer = shap.LinearExplainer(clf, bg_scaled)
        else:
            explainer = shap.TreeExplainer(model)
    except Exception:
        explainer = None

    _MODEL_STATE.update({
        "model": model,
        "pkg_model": pkg_model,
        "metadata": metadata,
        "explainer": explainer,
        "background": bg,
    })


def get_model_metadata() -> Dict[str, Any]:
    if _MODEL_STATE["metadata"] is None:
        load_models()
    return _MODEL_STATE["metadata"] or {
        "model_version": "untrained",
        "winning_model": "none",
        "cv_comparison": [],
    }


def extract_student_features(db: Session, student: Student) -> Dict[str, float]:
    projects_cnt = db.query(Project).filter(Project.student_id == student.user_id).count()
    intern_cnt = db.query(Internship).filter(Internship.student_id == student.user_id).count()
    cert_cnt = db.query(Certification).filter(Certification.student_id == student.user_id).count()
    skills = db.query(StudentSkill).filter(StudentSkill.student_id == student.user_id).all()
    skills_cnt = len(skills)
    avg_skill = float(np.mean([s.level for s in skills])) if skills else 2.0

    attempts = (
        db.query(QuizAttempt, Quiz)
        .join(Quiz, QuizAttempt.quiz_id == Quiz.id)
        .filter(QuizAttempt.student_id == student.user_id)
        .all()
    )
    apt_scores = [a.score for a, q in attempts if q.category in ("Aptitude", "Logical", "Verbal")]
    code_scores = [a.score for a, q in attempts if q.category in ("DSA", "CS Core")]

    interviews = [
        m for m in db.query(MockInterview).filter(MockInterview.student_id == student.user_id).all()
        if m.score and m.score > 0
    ]
    comm_score = float(np.mean([m.score for m in interviews])) if interviews else 6.8
    comm_score = max(1.0, min(10.0, comm_score))

    return {
        "cgpa": float(student.cgpa),
        "backlogs": float(student.backlogs),
        "tenth_pct": float(student.tenth_pct if student.tenth_pct > 0 else 75.0),
        "twelfth_pct": float(student.twelfth_pct if student.twelfth_pct > 0 else 74.0),
        "projects_count": float(projects_cnt),
        "internships_count": float(intern_cnt),
        "certifications_count": float(cert_cnt),
        "skills_count": float(skills_cnt),
        "avg_skill_level": round(avg_skill, 2),
        "aptitude_avg": round(float(np.mean(apt_scores)), 1) if apt_scores else 68.0,
        "coding_avg": round(float(np.mean(code_scores)), 1) if code_scores else 65.0,
        "communication_score": round(comm_score, 1),
    }


def predict_from_features(features: Dict[str, float]) -> Dict[str, Any]:
    if _MODEL_STATE["model"] is None:
        load_models()

    model = _MODEL_STATE["model"]
    pkg_model = _MODEL_STATE["pkg_model"]
    meta = _MODEL_STATE["metadata"]
    explainer = _MODEL_STATE["explainer"]

    if model is None or meta is None:
        # Fallback if artifacts aren't trained yet
        cgpa = features.get("cgpa", 7.0)
        backlogs = features.get("backlogs", 0)
        prob = min(95.0, max(15.0, (cgpa - 5.0) * 16.0 - backlogs * 15.0))
        return {
            "probability": round(prob, 1),
            "risk_level": "Low" if prob >= 70 else "Medium" if prob >= 45 else "High",
            "predicted_package_band": "6-10 LPA" if prob >= 60 else "3.5-6 LPA",
            "estimated_lpa": 7.5 if prob >= 60 else 4.5,
            "factors": [],
            "model_version": "heuristic-fallback",
            "winning_model": "Heuristic",
            "features": features,
        }

    cols = meta["feature_columns"]
    labels = meta.get("feature_labels", {})
    df_row = pd.DataFrame([{c: float(features.get(c, 0.0)) for c in cols}])

    prob = float(model.predict_proba(df_row)[0][1]) * 100.0
    prob = round(min(99.5, max(1.5, prob)), 1)
    risk = "Low" if prob >= 70.0 else "Medium" if prob >= 45.0 else "High"

    est_lpa = 6.0
    if pkg_model is not None:
        est_lpa = float(pkg_model.predict(df_row)[0])
    est_lpa = round(max(3.5, est_lpa), 1)

    if prob < 45.0:
        band = "3.5 - 5.5 LPA"
    elif est_lpa >= 14.0:
        band = "14 - 20+ LPA"
    elif est_lpa >= 10.0:
        band = "10 - 14 LPA"
    elif est_lpa >= 7.0:
        band = "7 - 10 LPA"
    else:
        band = "4.5 - 7 LPA"

    # Compute SHAP attributions
    factors: List[Dict[str, Any]] = []
    try:
        winner = meta.get("winning_model", "")
        if explainer is not None:
            if winner == "LogisticRegression" and hasattr(model, "named_steps"):
                scaled = model.named_steps["scaler"].transform(df_row)
                shap_vals = explainer.shap_values(scaled)
                vals = np.array(shap_vals).reshape(-1)
            else:
                shap_vals = explainer.shap_values(df_row)
                if isinstance(shap_vals, list):
                    vals = np.array(shap_vals[1]).reshape(-1)
                elif getattr(shap_vals, "ndim", 1) == 3:
                    vals = shap_vals[0, :, 1]
                else:
                    vals = np.array(shap_vals).reshape(-1)

            for idx, col in enumerate(cols):
                imp = float(vals[idx])
                factors.append({
                    "feature": col,
                    "label": labels.get(col, col),
                    "value": round(float(features.get(col, 0.0)), 2),
                    "impact": round(imp, 4),
                    "direction": "positive" if imp >= 0 else "negative",
                })
            factors.sort(key=lambda x: abs(x["impact"]), reverse=True)
    except Exception:
        factors = []

    return {
        "probability": prob,
        "risk_level": risk,
        "predicted_package_band": band,
        "estimated_lpa": est_lpa,
        "factors": factors[:8],
        "model_version": meta["model_version"],
        "winning_model": meta["winning_model"],
        "features": features,
    }


def predict_and_store_for_student(db: Session, student: Student) -> Dict[str, Any]:
    features = extract_student_features(db, student)
    result = predict_from_features(features)
    pred = Prediction(
        student_id=student.user_id,
        probability=result["probability"],
        risk_level=result["risk_level"],
        predicted_package_band=result["predicted_package_band"],
        factors=result["factors"],
        model_version=result["model_version"],
    )
    db.add(pred)
    db.commit()
    return result
