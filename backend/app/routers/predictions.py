from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user, require_roles
from app.core.errors import AppError
from app.models.student import Student
from app.models.user import User
from app.services.ml_service import (
    extract_student_features,
    get_model_metadata,
    load_models,
    predict_and_store_for_student,
    predict_from_features,
)

router = APIRouter(prefix="/predictions", tags=["predictions"])


class WhatIfInput(BaseModel):
    cgpa: float = Field(..., ge=0.0, le=10.0)
    backlogs: int = Field(..., ge=0, le=20)
    tenth_pct: float = Field(..., ge=0.0, le=100.0)
    twelfth_pct: float = Field(..., ge=0.0, le=100.0)
    projects_count: int = Field(..., ge=0, le=20)
    internships_count: int = Field(..., ge=0, le=10)
    certifications_count: int = Field(..., ge=0, le=20)
    skills_count: int = Field(..., ge=0, le=30)
    avg_skill_level: float = Field(..., ge=0.0, le=5.0)
    aptitude_avg: float = Field(..., ge=0.0, le=100.0)
    coding_avg: float = Field(..., ge=0.0, le=100.0)
    communication_score: float = Field(..., ge=0.0, le=10.0)


@router.get("/me")
def get_my_prediction(
    current_user: User = Depends(require_roles("student")),
    db: Session = Depends(get_db),
):
    student = db.query(Student).filter(Student.user_id == current_user.id).first()
    if not student:
        raise AppError(404, "STUDENT_NOT_FOUND", "Student profile not found")
    res = predict_and_store_for_student(db, student)
    res["metadata"] = get_model_metadata()
    return res


@router.post("/simulate")
def simulate_what_if(
    payload: WhatIfInput,
    _current_user: User = Depends(require_roles("student")),
):
    res = predict_from_features(payload.model_dump())
    return res


@router.get("/model-card")
def get_model_info(_current_user: User = Depends(get_current_user)):
    return get_model_metadata()


@router.post("/retrain")
def retrain_model(
    _admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    import sys
    import os
    ml_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "ml"))
    if ml_dir not in sys.path:
        sys.path.insert(0, ml_dir)
    from train import train_and_evaluate

    meta = train_and_evaluate()
    load_models()

    # Refresh predictions for all students
    students = db.query(Student).all()
    for st in students:
        feats = extract_student_features(db, st)
        res = predict_from_features(feats)
        from app.models.platform import Prediction
        db.add(
            Prediction(
                student_id=st.user_id,
                probability=res["probability"],
                risk_level=res["risk_level"],
                predicted_package_band=res["predicted_package_band"],
                factors=res["factors"],
                model_version=meta["model_version"],
            )
        )
    db.commit()
    return {"message": "Model retrained and student predictions refreshed", "metadata": meta}
