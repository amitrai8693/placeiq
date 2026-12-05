import csv
import hashlib
import io
import secrets
from typing import Any, Dict, List, Optional, Tuple
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import hash_password
from app.models.platform import AuditLog
from app.models.student import Batch, ImportHistory, Student
from app.models.user import User

VALID_DIVISIONS = {"A", "B", "C", "D", "E"}


def normalize_sheet_name(raw: str) -> str:
    """Normalize whitespace, strip trailing spaces, and apply consistent title casing."""
    collapsed = " ".join((raw or "").strip().split())
    return collapsed.title()


def derive_display_name(normalized_full: str) -> str:
    """
    Privacy rule: derive display_name strictly from the first two words
    (Surname + FirstName), formatted as 'FirstName Surname'.
    Parents' names (words 3..N) are NEVER stored or returned.
    """
    words = normalized_full.split()
    if not words:
        return ""
    if len(words) == 1:
        return words[0]
    surname, first_name = words[0], words[1]
    return f"{first_name} {surname}"


def compute_name_hash(normalized_full: str) -> str:
    settings = get_settings()
    payload = f"{settings.NAME_HASH_SALT}:{normalized_full.lower()}".encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def parse_and_validate_roster(content: bytes) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], Dict[str, int]]:
    text = content.decode("utf-8-sig", errors="replace")
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        return [], [{"row": 1, "reason": "Empty CSV or missing header row"}], {d: 0 for d in sorted(VALID_DIVISIONS)}

    norm_headers = {h.strip().lower(): h for h in reader.fieldnames if h}
    required = {"roll_no", "name_on_sheet", "batch"}
    if not required.issubset(set(norm_headers.keys())):
        missing = sorted(required - set(norm_headers.keys()))
        return [], [{"row": 1, "reason": f"Missing required columns: {', '.join(missing)}"}], {
            d: 0 for d in sorted(VALID_DIVISIONS)
        }

    valid_rows: List[Dict[str, Any]] = []
    errors: List[Dict[str, Any]] = []
    batch_counts = {d: 0 for d in sorted(VALID_DIVISIONS)}
    seen_rolls = set()

    for row_num, raw_row in enumerate(reader, start=2):
        row = {k.strip().lower(): (v or "").strip() for k, v in raw_row.items() if k}
        raw_roll = row.get("roll_no", "")
        raw_name = row.get("name_on_sheet", "")
        raw_batch = row.get("batch", "").upper()

        # Skip completely blank trailing lines
        if not raw_roll and not raw_name and not raw_batch:
            continue

        try:
            roll_int = int(raw_roll)
            if roll_int <= 0:
                raise ValueError()
        except ValueError:
            errors.append({"row": row_num, "reason": "roll_no must be a positive integer"})
            continue

        if raw_batch not in VALID_DIVISIONS:
            errors.append({"row": row_num, "reason": "batch must be one of A, B, C, D, E"})
            continue

        norm_name = normalize_sheet_name(raw_name)
        if not norm_name:
            errors.append({"row": row_num, "reason": "name_on_sheet cannot be empty"})
            continue

        roll_str = str(roll_int)
        if roll_str in seen_rolls:
            errors.append({"row": row_num, "reason": "duplicate roll_no within CSV"})
            continue
        seen_rolls.add(roll_str)

        display_name = derive_display_name(norm_name)
        name_hash = compute_name_hash(norm_name)
        # Immediately discard raw/normalized full sheet name after deriving display_name & hash
        del norm_name
        del raw_name

        batch_counts[raw_batch] += 1
        valid_rows.append({
            "roll_no": roll_str,
            "display_name": display_name,
            "batch_division": raw_batch,
            "name_hash": name_hash,
        })

    return valid_rows, errors, batch_counts


def preview_roster_csv(db: Session, content: bytes) -> Dict[str, Any]:
    valid_rows, errors, batch_counts = parse_and_validate_roster(content)
    existing_rolls = {
        r[0] for r in db.query(Student.roll_no).filter(Student.program == "MCA", Student.year == "FY").all()
    }
    # Also check global roll_no uniqueness
    all_rolls = {r[0] for r in db.query(Student.roll_no).all()} | existing_rolls

    new_count = sum(1 for r in valid_rows if r["roll_no"] not in all_rolls)
    update_count = len(valid_rows) - new_count
    duplicate_count = sum(1 for e in errors if "duplicate" in e["reason"].lower())

    return {
        "dry_run": True,
        "total_rows": len(valid_rows) + len(errors),
        "valid_rows": len(valid_rows),
        "new_count": new_count,
        "update_count": update_count,
        "duplicate_count": duplicate_count,
        "invalid_count": len(errors),
        "batch_counts": batch_counts,
        "errors": errors,
    }


def sync_batch_counts(db: Session) -> None:
    for div in sorted(VALID_DIVISIONS):
        cnt = (
            db.query(Student)
            .filter(Student.program == "MCA", Student.year == "FY", Student.batch_division == div)
            .count()
        )
        batch_row = (
            db.query(Batch)
            .filter(Batch.program == "MCA", Batch.year == "FY", Batch.division == div)
            .first()
        )
        if batch_row:
            batch_row.student_count = cnt
        else:
            db.add(Batch(program="MCA", year="FY", division=div, student_count=cnt))


def commit_roster_csv(
    db: Session,
    content: bytes,
    actor_user_id: Optional[int],
    filename: str = "roster.csv",
) -> Dict[str, Any]:
    valid_rows, errors, batch_counts = parse_and_validate_roster(content)
    if errors and len(valid_rows) == 0:
        return {
            "dry_run": False,
            "total_rows": len(errors),
            "inserted_count": 0,
            "updated_count": 0,
            "unchanged_count": 0,
            "error_count": len(errors),
            "batch_counts": batch_counts,
            "errors": errors,
        }

    existing_students = {
        st.roll_no: st for st in db.query(Student).all()
    }
    unusable_hash = hash_password(secrets.token_urlsafe(32))

    inserted = 0
    updated = 0
    unchanged = 0

    for item in valid_rows:
        existing = existing_students.get(item["roll_no"])
        if existing:
            changed = False
            # Do not overwrite student-edited display_name once profile is claimed
            if not existing.profile_claimed and existing.display_name != item["display_name"]:
                existing.display_name = item["display_name"]
                usr = db.query(User).filter(User.id == existing.user_id).first()
                if usr:
                    usr.name = item["display_name"]
                changed = True
            if existing.batch_division != item["batch_division"]:
                existing.batch_division = item["batch_division"]
                changed = True
            if existing.name_hash != item["name_hash"]:
                existing.name_hash = item["name_hash"]
                changed = True
            if existing.program != "MCA" or existing.year != "FY" or existing.academic_year != "2026-27":
                existing.program = "MCA"
                existing.year = "FY"
                existing.academic_year = "2026-27"
                existing.semester = 1
                changed = True
            if changed:
                updated += 1
            else:
                unchanged += 1
        else:
            usr = User(
                name=item["display_name"],
                email=None,
                password_hash=unusable_hash,
                role="STUDENT",
                status="ACTIVE",
                is_active=True,
            )
            db.add(usr)
            db.flush()
            st = Student(
                user_id=usr.id,
                roll_no=item["roll_no"],
                display_name=item["display_name"],
                program="MCA",
                year="FY",
                batch_division=item["batch_division"],
                academic_year="2026-27",
                semester=1,
                profile_claimed=False,
                name_hash=item["name_hash"],
                is_active=True,
                branch="MCA",
                passout_year=2028,
            )
            db.add(st)
            existing_students[item["roll_no"]] = st
            inserted += 1

    db.flush()
    sync_batch_counts(db)

    # Privacy: never store student names or roll numbers in ImportHistory or AuditLog
    db.add(
        ImportHistory(
            imported_by=actor_user_id,
            filename=filename,
            total_rows=len(valid_rows) + len(errors),
            inserted_count=inserted,
            updated_count=updated,
            error_count=len(errors),
            batch_counts=batch_counts,
            status="completed" if not errors else "completed_with_errors",
        )
    )
    db.add(
        AuditLog(
            actor_user_id=actor_user_id,
            action="ROSTER_IMPORT",
            target_type="batches",
            target_id="MCA-FY",
            details={
                "inserted": inserted,
                "updated": updated,
                "unchanged": unchanged,
                "errors": len(errors),
                "batch_counts": batch_counts,
            },
        )
    )
    db.commit()

    return {
        "dry_run": False,
        "total_rows": len(valid_rows) + len(errors),
        "inserted_count": inserted,
        "updated_count": updated,
        "unchanged_count": unchanged,
        "error_count": len(errors),
        "batch_counts": batch_counts,
        "errors": errors,
    }
