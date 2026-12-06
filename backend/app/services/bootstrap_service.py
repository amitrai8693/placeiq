import os
from sqlalchemy.orm import Session

from app.models.student import Student
from app.services.roster_service import commit_roster_csv

SAMPLE_ROSTER_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "data",
    "sample_roster.csv",
)


def bootstrap_empty_database(db: Session) -> None:
    """Seed sample roster fallback only when explicitly enabled on an empty database."""
    if os.environ.get("PYTEST_CURRENT_TEST"):
        return
    if os.environ.get("ENABLE_SAMPLE_ROSTER_BOOTSTRAP", "").lower() != "true":
        return
    if db.query(Student.id).first() is not None:
        return
    if not os.path.isfile(SAMPLE_ROSTER_PATH):
        return
    with open(SAMPLE_ROSTER_PATH, "rb") as fh:
        content = fh.read()
    if content:
        commit_roster_csv(db, content=content, actor_user_id=None, filename="sample_roster.csv")
