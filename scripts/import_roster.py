import argparse
import json
import os
import sys

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
BACKEND_DIR = os.path.join(ROOT_DIR, "backend")
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

os.chdir(BACKEND_DIR)

from app.core.database import Base, SessionLocal, engine  # noqa: E402
from app.services.roster_service import commit_roster_csv, preview_roster_csv  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description="Privacy-safe MCA FY roster importer")
    parser.add_argument(
        "--file",
        default=os.path.join(ROOT_DIR, "data", "mca_fy_roster.csv"),
        help="Path to roster CSV file",
    )
    parser.add_argument("--commit", action="store_true", help="Commit changes (default is dry-run preview)")
    args = parser.parse_args()

    if not os.path.exists(args.file):
        print(f"Error: Roster file not found at {args.file}", file=sys.stderr)
        sys.exit(1)

    with open(args.file, "rb") as f:
        content = f.read()

    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        if args.commit:
            res = commit_roster_csv(db, content, actor_user_id=None, filename=os.path.basename(args.file))
        else:
            res = preview_roster_csv(db, content)
        # Never print raw student names or roll numbers
        print(json.dumps(res, indent=2))
    finally:
        db.close()


if __name__ == "__main__":
    main()
