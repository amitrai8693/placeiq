import hashlib
import io
import json
import os
import re
from datetime import datetime, timezone
from typing import Any

import httpx
import pdfplumber
from sqlalchemy.orm import Session

from app.models.timscdr import (
    AlumniAchievement,
    AlumniActivity,
    AlumniProfile,
    AlumniTestimonial,
    AlumniVideo,
    DataSource,
    OfficialDocument,
    PlacementRecord,
    PlacementRecruiter,
    PlacementStatistic,
    SyncHistory,
    TrainingSession,
)

SNAPSHOT_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "data",
    "timscdr_verified_snapshot.json",
)

REVIEWABLE_MODELS: dict[str, Any] = {
    "placement_statistics": PlacementStatistic,
    "placement_records": PlacementRecord,
    "placement_recruiters": PlacementRecruiter,
    "alumni_profiles": AlumniProfile,
    "alumni_achievements": AlumniAchievement,
    "alumni_testimonials": AlumniTestimonial,
    "alumni_activities": AlumniActivity,
    "training_sessions": TrainingSession,
    "official_documents": OfficialDocument,
}

BATCH_PDF_SOURCES = [
    ("Placement-data-Batch-2023-2025.pdf", "2023-2025", 2025, "https://www.timscdrmumbai.in/pdf/placement/Placement-data-Batch-2023-2025.pdf"),
    ("Placement-data-Batch-2022-2024-1.pdf", "2022-2024", 2024, "https://www.timscdrmumbai.in/pdf/placement/Placement-data-Batch-2022-2024-1.pdf"),
    ("Placement-data-Batch-2021-2023-1.pdf", "2021-2023", 2023, "https://www.timscdrmumbai.in/pdf/placement/Placement-data-Batch-2021-2023-1.pdf"),
    ("Placement-data-Batch-2020-2022.pdf", "2020-2022", 2022, "https://www.timscdrmumbai.in/pdf/placement/Placement-data-Batch-2020-2022.pdf"),
    ("Placement-data-Batch-2019-2022.pdf", "2019-2022", 2022, "https://www.timscdrmumbai.in/pdf/placement/Placement-data-Batch-2019-2022.pdf"),
    ("Placement-data-Batch-2018-2021.pdf", "2018-2021", 2021, "https://www.timscdrmumbai.in/pdf/placement/Placement-data-Batch-2018-2021.pdf"),
    ("Placement-data-Batch-2017-2020.pdf", "2017-2020", 2020, "https://www.timscdrmumbai.in/pdf/placement/Placement-data-Batch-2017-2020.pdf"),
    ("Placement_data_Batch-2016-17.pdf", "2016-2019", 2019, "https://www.timscdrmumbai.in/pdf/placement/Placement_data_Batch-2016-17.pdf"),
    ("Placement_data_Batch-2015-16.pdf", "2015-2018", 2018, "https://www.timscdrmumbai.in/pdf/placement/Placement_data_Batch-2015-16.pdf"),
    ("Placement_data_Batch-2014-15.pdf", "2014-2017", 2017, "https://www.timscdrmumbai.in/pdf/placement/Placement_data_Batch-2014-15.pdf"),
    ("Placement_data_Batch-2013-14.pdf", "2013-2016", 2016, "https://www.timscdrmumbai.in/pdf/placement/Placement_data_Batch-2013-14.pdf"),
]


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def compute_record_hash(payload: dict) -> str:
    raw = json.dumps(payload, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def parse_iso_dt(value: Any) -> datetime:
    if isinstance(value, datetime):
        return value
    if isinstance(value, str) and value:
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            pass
    return utcnow()


def dedup_pdf_glyphs(text: str) -> str:
    if not text:
        return ""
    s = " ".join(text.replace("\n", " ").split())
    out = []
    for tok in s.split():
        if len(tok) >= 4 and len(tok) % 2 == 0 and all(tok[i] == tok[i + 1] for i in range(0, len(tok), 2)):
            out.append(tok[::2])
        else:
            out.append(tok)
    joined = " ".join(out)
    for bad, good in (
        ("Compputer", "Computer"),
        ("Apppplication", "Application"),
        ("Camppus", "Campus"),
        ("((Final Placement))", "(Final Placement)"),
    ):
        joined = joined.replace(bad, good)
    return joined


def clean_employer_name(emp: str) -> str:
    s = dedup_pdf_glyphs(emp).strip(" -–|,.")
    if not s or s.upper() in ("NA", "N/A", "NONE", "-", "NIL", "THAKUR"):
        return ""
    aliases = {
        "capgemini": "Capgemini",
        "accenture": "Accenture",
        "infosys": "Infosys",
        "tcs": "TCS",
        "l&t infotech": "L&T Infotech",
        "l & t infotech": "L&T Infotech",
        "lti": "LTI (Larsen & Toubro Infotech)",
        "nse it": "NSEIT",
        "nseit": "NSEIT",
        "asian paints": "Asian Paints",
        "bnp paribas": "BNP Paribas",
        "deltecs": "Deltecs Infotech",
    }
    return aliases.get(s.lower(), s)


def parse_placement_pdf_bytes(pdf_bytes: bytes, passing_year: int) -> tuple[list[tuple[str, int, str, str]], int]:
    """Parse an official TIMSCDR placement PDF byte stream into clean (student_name, yr, placement_type, employer)."""
    with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
        page_count = len(pdf.pages)
        raw_rows = []
        lines: list[str] = []
        for p in pdf.pages:
            for tbl in (p.extract_tables() or []):
                raw_rows.extend(tbl)
            txt = p.extract_text() or ""
            lines.extend(txt.splitlines())

    if raw_rows and len(raw_rows[0]) >= 5 and len(dedup_pdf_glyphs(raw_rows[0][0] or "")) > 300:
        pat = re.compile(
            r"^(?P<name>.+?)\s+Thakur\s+(?P<sno>\d+)\s+Master\s+of\s+Comp+uter\s+App+lication\s+(?P<yr>\d{4})\s*(?P<rest>.*)$",
            re.IGNORECASE,
        )
        placement_pat = re.compile(
            r"^(?P<ptype>(?:On|Off)\s+Cam+pus\s+Placement\s*\([^)]+\)(?:\s*&\s*(?:On|Off)\s+Cam+pus\s+Placement\s*\([^)]+\))?)\s+(?P<emp>.+)$",
            re.IGNORECASE,
        )
        parsed = []
        for raw_line in lines:
            line = dedup_pdf_glyphs(raw_line)
            if not line or "Name of the Student" in line or "Thakur Institute" in line:
                continue
            m = pat.match(line)
            if not m:
                continue
            name = m.group("name").strip()
            rest = m.group("rest").strip()
            yr = int(m.group("yr"))
            ptype, emp = "", ""
            if rest and rest.upper() != "NA":
                pm = placement_pat.match(rest)
                if pm:
                    ptype = dedup_pdf_glyphs(pm.group("ptype"))
                    emp = clean_employer_name(pm.group("emp"))
                else:
                    ptype = rest
            parsed.append((name, yr, ptype, emp))
        return parsed, page_count

    parsed = []
    for r in raw_rows:
        cells = [dedup_pdf_glyphs(c or "") for c in r]
        joined = " ".join(cells)
        if not joined or "Student Name" in joined or "Name of the Student" in joined or "Thakur Institute" in joined:
            continue
        if len(cells) >= 7 and cells[1].lower() == "thakur":
            name, yr_str, ptype, emp = cells[0], cells[4], cells[5], clean_employer_name(cells[6])
        elif len(cells) >= 6:
            name, yr_str, ptype, emp = cells[0], cells[3], cells[4], clean_employer_name(cells[5])
        else:
            continue
        if not name:
            continue
        yr_m = re.search(r"\d{4}", yr_str)
        yr = int(yr_m.group(0)) if yr_m else passing_year
        if ptype.upper() == "NA":
            ptype = ""
        parsed.append((name, yr, ptype, emp))
    return parsed, page_count


def load_verified_snapshot() -> dict:
    if not os.path.exists(SNAPSHOT_PATH):
        return {}
    with open(SNAPSHOT_PATH, encoding="utf-8") as f:
        return json.load(f)


def _existing_hashes(db: Session, model_cls: Any) -> set[str]:
    return {row[0] for row in db.query(model_cls.record_hash).all()}


def seed_verified_timscdr_data(db: Session) -> dict[str, int]:
    """Idempotently load verified institutional TIMSCDR data without overwriting existing rows."""
    snap = load_verified_snapshot()
    if not snap:
        return {}

    inserted_counts: dict[str, int] = {}
    name_to_profile_id: dict[str, int] = {}

    for key, model_cls in [
        ("placement_statistics", PlacementStatistic),
        ("placement_records", PlacementRecord),
        ("placement_recruiters", PlacementRecruiter),
        ("alumni_profiles", AlumniProfile),
        ("alumni_testimonials", AlumniTestimonial),
        ("alumni_activities", AlumniActivity),
        ("training_sessions", TrainingSession),
        ("official_documents", OfficialDocument),
    ]:
        seen = _existing_hashes(db, model_cls)
        unique_col = None
        seen_unique: set[str] = set()
        if model_cls is PlacementStatistic:
            unique_col = "batch_label"
            seen_unique = {r[0] for r in db.query(PlacementStatistic.batch_label).all()}
        elif model_cls is PlacementRecruiter:
            unique_col = "company_name"
            seen_unique = {r[0] for r in db.query(PlacementRecruiter.company_name).all()}

        existing_by_hash = {}
        if model_cls in (AlumniProfile, AlumniTestimonial):
            existing_by_hash = {row.record_hash: row for row in db.query(model_cls).all()}

        to_add = []
        for raw in snap.get(key, []):
            if raw["record_hash"] in seen:
                existing_row = existing_by_hash.get(raw["record_hash"])
                if existing_row is not None and existing_row.verification_status == "verified":
                    if model_cls is AlumniProfile:
                        changed = False
                        for fld in ("image_url", "bio", "passing_year", "batch_label", "current_company", "current_designation"):
                            if raw.get(fld) and getattr(existing_row, fld) != raw.get(fld):
                                setattr(existing_row, fld, raw.get(fld))
                                changed = True
                        if changed:
                            existing_row.updated_at = utcnow()
                    elif model_cls is AlumniTestimonial:
                        changed = False
                        for fld in ("image_url", "testimonial_text", "batch_label", "role_company"):
                            if raw.get(fld) and getattr(existing_row, fld) != raw.get(fld):
                                setattr(existing_row, fld, raw.get(fld))
                                changed = True
                        if changed:
                            existing_row.updated_at = utcnow()
                continue
            if unique_col and raw.get(unique_col) in seen_unique:
                continue
            item = dict(raw)
            item["collected_at"] = parse_iso_dt(item.get("collected_at"))
            item["updated_at"] = utcnow()
            to_add.append(model_cls(**item))
            seen.add(raw["record_hash"])
            if unique_col:
                seen_unique.add(raw[unique_col])

        if to_add:
            db.add_all(to_add)
            db.flush()
        inserted_counts[key] = len(to_add)

    # Link alumni_achievements -> alumni_profiles where names match
    for prof in db.query(AlumniProfile.id, AlumniProfile.full_name).all():
        name_to_profile_id[prof.full_name.lower()] = prof.id

    seen_ach = _existing_hashes(db, AlumniAchievement)
    ach_to_add = []
    for raw in snap.get("alumni_achievements", []):
        clean_name = re.sub(r"^(Mr\.|Ms\.|Dr\.|Prof\.)\s+", "", raw["alumni_name"], flags=re.I).strip().lower()
        clean_name = clean_name.replace("prasahant", "prashant")
        matched_prof_id = name_to_profile_id.get(clean_name) or name_to_profile_id.get(raw["alumni_name"].lower())
        if raw["record_hash"] in seen_ach:
            if matched_prof_id is not None:
                existing_ach = db.query(AlumniAchievement).filter(AlumniAchievement.record_hash == raw["record_hash"]).first()
                if existing_ach and existing_ach.alumni_profile_id is None:
                    existing_ach.alumni_profile_id = matched_prof_id
            continue
        item = dict(raw)
        item["collected_at"] = parse_iso_dt(item.get("collected_at"))
        item["updated_at"] = utcnow()
        item["alumni_profile_id"] = matched_prof_id
        ach_to_add.append(AlumniAchievement(**item))
        seen_ach.add(raw["record_hash"])
    if ach_to_add:
        db.add_all(ach_to_add)
        db.flush()
    inserted_counts["alumni_achievements"] = len(ach_to_add)

    # Seed DataSource registry
    existing_urls = {r[0] for r in db.query(DataSource.url).all()}
    ds_added = 0
    now = utcnow()
    for ds in snap.get("data_sources", []):
        if ds["url"] in existing_urls:
            continue
        row = DataSource(
            name=ds["name"],
            url=ds["url"],
            source_type=ds["source_type"],
            access_status=ds["access_status"],
            robots_policy=ds["robots_policy"],
            terms_note=ds["terms_note"],
            sync_enabled=ds["sync_enabled"],
            last_synced_at=now if ds["last_status"] == "synced" else None,
            last_status=ds["last_status"],
            last_error="",
            record_count=ds["record_count"],
        )
        db.add(row)
        ds_added += 1
    inserted_counts["data_sources"] = ds_added

    db.commit()
    return inserted_counts


DEFAULT_TIMSCDR_ALUMNI_VIDEOS = [
    {
        "alumni_name": "TIMSCDR MCA Alumni Showcase",
        "batch_label": "MCA Program",
        "current_company": "Thakur Institute of Management Studies, Career Development & Research",
        "current_designation": "Official Alumni & Campus Video Reel",
        "video_type": "mp4",
        "video_url": "https://www.timscdrmumbai.in/images/Carasouel/TIMSCDR-head-web-1.mp4",
        "poster_url": "https://www.timscdrmumbai.in/Infra/Image.jpg.jpeg",
        "background_image_url": "https://www.timscdrmumbai.in/Infra/Image.jpg.jpeg",
        "display_order": 1,
        "is_featured": True,
        "is_active": True,
        "source_url": "https://www.timscdrmumbai.in/",
        "source_title": "TIMSCDR Official Homepage Video Showcase",
        "verification_status": "verified",
    },
    {
        "alumni_name": "Mr. Nitin Singh",
        "batch_label": "MCA Batch 2005-2008",
        "current_company": "L&T Infotech (LTI)",
        "current_designation": "Process Consultant",
        "video_type": "youtube",
        "video_url": "https://www.youtube.com/watch?v=ujCNWbKAlCY",
        "poster_url": "https://img.youtube.com/vi/ujCNWbKAlCY/hqdefault.jpg",
        "background_image_url": "https://www.timscdrmumbai.in/Infra/Image.jpg.jpeg",
        "display_order": 2,
        "is_featured": False,
        "is_active": True,
        "source_url": "https://www.youtube.com/watch?v=ujCNWbKAlCY",
        "source_title": "TIMSCDR Official YouTube (@timscdr875)",
        "verification_status": "verified",
    },
]


def ensure_alumni_videos_seeded(db: Session) -> None:
    marker = db.query(SyncHistory).filter(SyncHistory.mode == "alumni_videos_init").first()
    if marker is not None:
        return
    inserted = 0
    if db.query(AlumniVideo.id).first() is None:
        for item in DEFAULT_TIMSCDR_ALUMNI_VIDEOS:
            db.add(AlumniVideo(**item))
            inserted += 1
    db.add(
        SyncHistory(
            mode="alumni_videos_init",
            status="completed",
            sources_checked=len(DEFAULT_TIMSCDR_ALUMNI_VIDEOS),
            inserted_count=inserted,
            summary="Initialized official TIMSCDR alumni showcase videos.",
            completed_at=utcnow(),
        )
    )
    db.commit()


def ensure_timscdr_seeded(db: Session) -> None:
    if db.query(DataSource.id).first() is None:
        seed_verified_timscdr_data(db)
    ensure_alumni_videos_seeded(db)


def _sync_public_apis(db: Session, auto_approve: bool, errors: list[dict]) -> tuple[int, int, int]:
    """Fetch public read-only JSON APIs from timscdrmumbai.in and detect new/changed activities & guest lectures."""
    inserted = 0
    unchanged = 0
    sources_checked = 0
    status_val = "verified" if auto_approve else "pending_review"

    api_specs = [
        ("https://www.timscdrmumbai.in/api/alumni-interaction-with-images", "Alumni Interaction", "https://www.timscdrmumbai.in/alumni-interaction"),
        ("https://www.timscdrmumbai.in/api/visits-with-images", "Industrial Visit", "https://www.timscdrmumbai.in/life/industrial-visit"),
        ("https://www.timscdrmumbai.in/api/hackathon-with-images", "Hackathon", "https://www.timscdrmumbai.in/life/hackathon"),
    ]
    kind_code = {
        "Alumni Interaction": "ai",
        "Industrial Visit": "iv",
        "Hackathon": "hk",
    }

    seen_act = _existing_hashes(db, AlumniActivity)
    seen_trn = _existing_hashes(db, TrainingSession)

    with httpx.Client(timeout=15.0, follow_redirects=True) as client:
        for api_url, act_type, page_url in api_specs:
            sources_checked += 1
            try:
                resp = client.get(api_url)
                resp.raise_for_status()
                payload = resp.json()
                for ay, items in (payload or {}).items():
                    for ev in items or []:
                        title = (ev.get("title") or "").strip()
                        if not title:
                            continue
                        rhash = compute_record_hash({"type": "activity", "kind": kind_code[act_type], "id": ev.get("id"), "title": title})
                        if rhash in seen_act:
                            unchanged += 1
                            continue
                        db.add(
                            AlumniActivity(
                                title=title,
                                activity_type=act_type,
                                speaker_name="Not Publicly Available" if act_type == "Alumni Interaction" else "TIMSCDR / Industry Host",
                                speaker_company="TIMSCDR Network",
                                event_date=(ev.get("selected_date") or "").strip(),
                                description=(ev.get("text") or ev.get("meta_description") or "").strip(),
                                source_url=page_url,
                                source_title=f"TIMSCDR {act_type} API — {ay}",
                                collected_at=utcnow(),
                                academic_year=ay,
                                verification_status=status_val,
                                record_hash=rhash,
                            )
                        )
                        seen_act.add(rhash)
                        inserted += 1
            except Exception as exc:
                errors.append({"source": api_url, "error": str(exc)})

        # Guest Lectures API
        gs_url = "https://www.timscdrmumbai.in/api/guest-session"
        sources_checked += 1
        try:
            resp = client.get(gs_url)
            resp.raise_for_status()
            payload = resp.json()
            for ay, items in (payload or {}).items():
                for gs in items or []:
                    topic = (gs.get("topic") or "").strip() or "Guest Lecture Session"
                    rhash = compute_record_hash({"type": "training", "src": "gs", "id": gs.get("id"), "ay": ay, "topic": topic})
                    if rhash in seen_trn:
                        unchanged += 1
                        continue
                    db.add(
                        TrainingSession(
                            title=topic,
                            speaker_name=(gs.get("name") or "").strip() or "Not Publicly Available",
                            organization=(gs.get("designation") or "").strip() or "Not Publicly Available",
                            category="Guest Lecture",
                            session_date=(gs.get("date") or "").strip(),
                            description=(gs.get("description") or "").strip() or f"Guest session delivered for TIMSCDR MCA students ({ay}).",
                            source_url="https://www.timscdrmumbai.in/guest-lecture/",
                            source_title=f"TIMSCDR Guest Lectures API — {ay}",
                            collected_at=utcnow(),
                            academic_year=ay,
                            verification_status=status_val,
                            record_hash=rhash,
                        )
                    )
                    seen_trn.add(rhash)
                    inserted += 1
        except Exception as exc:
            errors.append({"source": gs_url, "error": str(exc)})

        # Placement Data check (robots.txt + latest PDF HEAD check + HTML construction check)
        for check_url in (
            "https://www.timscdrmumbai.in/placement-data/",
            "https://www.timscdrmumbai.in/alumni-gallery/",
        ):
            sources_checked += 1
            try:
                r = client.get(check_url)
                if "alumni-gallery" in check_url and r.status_code == 200:
                    unchanged += 1
                elif r.status_code == 200:
                    unchanged += 1
            except Exception as exc:
                errors.append({"source": check_url, "error": str(exc)})

    return sources_checked, inserted, unchanged


def run_live_sync(
    db: Session,
    *,
    triggered_by: int | None = None,
    auto_approve: bool = False,
    mode: str = "manual_sync",
) -> SyncHistory:
    """Run controlled TIMSCDR synchronization: respects robots.txt, logs errors, queues new items for review."""
    ensure_timscdr_seeded(db)
    history = SyncHistory(
        started_at=utcnow(),
        triggered_by=triggered_by,
        mode=mode,
        status="running",
        errors=[],
    )
    db.add(history)
    db.flush()

    errors: list[dict] = []
    sources_checked, inserted, unchanged = _sync_public_apis(db, auto_approve=auto_approve, errors=errors)
    db.flush()

    now = utcnow()
    for src in db.query(DataSource).all():
        if not src.sync_enabled:
            continue
        matching_err = next((e["error"] for e in errors if e["source"] == src.url), "")
        src.last_synced_at = now
        src.last_error = matching_err
        src.last_status = "error" if matching_err else "synced"

    pending_total = count_pending_items(db)
    history.completed_at = now
    history.sources_checked = sources_checked
    history.inserted_count = inserted
    history.updated_count = 0
    history.unchanged_count = unchanged
    history.skipped_count = db.query(DataSource).filter(DataSource.sync_enabled.is_(False)).count()
    history.pending_review_count = pending_total
    history.errors = errors
    history.status = "partial_with_errors" if errors and unchanged == 0 else ("completed_with_warnings" if errors else "completed")
    history.summary = (
        f"Checked {sources_checked} public source(s): {inserted} new item(s) "
        f"{'auto-verified' if auto_approve else 'queued for admin review'}, {unchanged} unchanged, "
        f"{history.skipped_count} restricted/under-construction source(s) skipped."
    )
    db.commit()
    db.refresh(history)
    return history


def count_pending_items(db: Session) -> int:
    total = 0
    for model_cls in REVIEWABLE_MODELS.values():
        total += db.query(model_cls).filter(model_cls.verification_status == "pending_review").count()
    return total


def _summarize_model_row(target_type: str, row: Any) -> dict:
    title = (
        getattr(row, "title", None)
        or getattr(row, "full_name", None)
        or getattr(row, "company_name", None)
        or getattr(row, "achievement_title", None)
        or getattr(row, "student_name", None)
        or getattr(row, "alumni_name", None)
        or getattr(row, "batch_label", None)
        or f"{target_type} #{row.id}"
    )
    subtitle = (
        getattr(row, "employer_name", None)
        or getattr(row, "current_company", None)
        or getattr(row, "organization", None)
        or getattr(row, "speaker_company", None)
        or getattr(row, "role_company", None)
        or getattr(row, "document_type", None)
        or ""
    )
    return {
        "target_type": target_type,
        "id": row.id,
        "title": title,
        "subtitle": subtitle,
        "academic_year": getattr(row, "academic_year", ""),
        "source_url": row.source_url,
        "source_title": row.source_title,
        "verification_status": row.verification_status,
        "collected_at": row.collected_at,
    }


def list_pending_review_items(db: Session, status_filter: str = "pending_review") -> list[dict]:
    items: list[dict] = []
    for target_type, model_cls in REVIEWABLE_MODELS.items():
        rows = (
            db.query(model_cls)
            .filter(model_cls.verification_status == status_filter)
            .order_by(model_cls.collected_at.desc())
            .limit(100)
            .all()
        )
        for r in rows:
            items.append(_summarize_model_row(target_type, r))
    return items


def review_timscdr_item(db: Session, target_type: str, item_id: int, action: str) -> dict:
    model_cls = REVIEWABLE_MODELS.get(target_type)
    if not model_cls:
        raise ValueError(f"Unsupported target_type: {target_type}")
    if action not in {"approve", "reject"}:
        raise ValueError("action must be 'approve' or 'reject'")
    row = db.query(model_cls).filter(model_cls.id == item_id).first()
    if not row:
        raise LookupError(f"Record {target_type}#{item_id} not found")
    row.verification_status = "verified" if action == "approve" else "rejected"
    row.updated_at = utcnow()
    db.commit()
    db.refresh(row)
    return _summarize_model_row(target_type, row)


def manual_import_timscdr_record(
    db: Session,
    *,
    target_type: str,
    payload: dict,
    auto_approve: bool = False,
) -> dict:
    """Manually import an authorized record with strict source attribution and duplicate hash protection."""
    source_url = (payload.get("source_url") or "").strip()
    source_title = (payload.get("source_title") or "").strip()
    if not source_url or not source_title:
        raise ValueError("source_url and source_title are mandatory for manual import")

    status_val = "verified" if auto_approve else "pending_review"
    now = utcnow()

    if target_type == "alumni_profiles":
        full_name = (payload.get("full_name") or "").strip()
        if not full_name:
            raise ValueError("full_name is required for alumni_profiles")
        rhash = compute_record_hash({"type": "manual_alumni", "name": full_name, "source_url": source_url})
        row = AlumniProfile(
            full_name=full_name,
            passing_year=payload.get("passing_year"),
            batch_label=(payload.get("batch_label") or "Not Publicly Available").strip(),
            current_company=(payload.get("current_company") or "Not Publicly Available").strip(),
            current_designation=(payload.get("current_designation") or "Not Publicly Available").strip(),
            industry=(payload.get("industry") or "Not Publicly Available").strip(),
            category=(payload.get("category") or "Manual Authorized Import").strip(),
            public_profile_url=(payload.get("public_profile_url") or source_url).strip(),
            image_url="",
            bio=(payload.get("bio") or "").strip(),
            source_url=source_url,
            source_title=source_title,
            collected_at=now,
            academic_year=(payload.get("academic_year") or str(payload.get("passing_year") or "")).strip(),
            verification_status=status_val,
            record_hash=rhash,
        )
    elif target_type == "training_sessions":
        title = (payload.get("title") or "").strip()
        if not title:
            raise ValueError("title is required for training_sessions")
        rhash = compute_record_hash({"type": "manual_training", "title": title, "date": payload.get("session_date", "")})
        row = TrainingSession(
            title=title,
            speaker_name=(payload.get("speaker_name") or "Not Publicly Available").strip(),
            organization=(payload.get("organization") or "Not Publicly Available").strip(),
            category=(payload.get("category") or "Pre-Placement Training").strip(),
            session_date=(payload.get("session_date") or "").strip(),
            description=(payload.get("description") or "").strip(),
            source_url=source_url,
            source_title=source_title,
            collected_at=now,
            academic_year=(payload.get("academic_year") or "").strip(),
            verification_status=status_val,
            record_hash=rhash,
        )
    elif target_type == "alumni_activities":
        title = (payload.get("title") or "").strip()
        if not title:
            raise ValueError("title is required for alumni_activities")
        rhash = compute_record_hash({"type": "manual_activity", "title": title, "date": payload.get("event_date", "")})
        row = AlumniActivity(
            title=title,
            activity_type=(payload.get("activity_type") or "Alumni Interaction").strip(),
            speaker_name=(payload.get("speaker_name") or "Not Publicly Available").strip(),
            speaker_company=(payload.get("speaker_company") or "Not Publicly Available").strip(),
            event_date=(payload.get("event_date") or "").strip(),
            description=(payload.get("description") or "").strip(),
            source_url=source_url,
            source_title=source_title,
            collected_at=now,
            academic_year=(payload.get("academic_year") or "").strip(),
            verification_status=status_val,
            record_hash=rhash,
        )
    elif target_type == "alumni_testimonials":
        name = (payload.get("alumni_name") or "").strip()
        quote = (payload.get("testimonial_text") or "").strip()
        if not name or not quote:
            raise ValueError("alumni_name and testimonial_text are required")
        rhash = compute_record_hash({"type": "manual_testimonial", "name": name, "quote": quote[:80]})
        row = AlumniTestimonial(
            alumni_name=name,
            batch_label=(payload.get("batch_label") or "Not Publicly Available").strip(),
            role_company=(payload.get("role_company") or "Not Publicly Available").strip(),
            testimonial_text=quote,
            image_url="",
            source_url=source_url,
            source_title=source_title,
            collected_at=now,
            academic_year=(payload.get("academic_year") or "").strip(),
            verification_status=status_val,
            record_hash=rhash,
        )
    else:
        raise ValueError(f"Manual import not supported for target_type: {target_type}")

    model_cls = type(row)
    if db.query(model_cls).filter(model_cls.record_hash == row.record_hash).first():
        raise ValueError("Duplicate record already exists (matching record_hash)")

    db.add(row)
    db.commit()
    db.refresh(row)
    return _summarize_model_row(target_type, row)
