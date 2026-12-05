import argparse
import getpass
import os
import sys

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
BACKEND_DIR = os.path.join(ROOT_DIR, "backend")
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)
os.chdir(BACKEND_DIR)

from app.core.config import get_settings  # noqa: E402
from app.core.database import Base, SessionLocal, engine  # noqa: E402
from app.core.errors import AppError  # noqa: E402
from app.core.security import (  # noqa: E402
    hash_password,
    normalize_and_validate_gmail,
    reset_password_history,
    validate_password_policy,
)
from app.models import AuditLog, User  # noqa: E402


def create_admin_account(
    *,
    email: str,
    password: str,
    name: str = "System Administrator",
    allow_production: bool = False,
) -> User:
    settings = get_settings()
    if settings.is_production and not allow_production:
        raise RuntimeError(
            "Refusing to create Admin in production without --allow-production flag."
        )

    clean_gmail = normalize_and_validate_gmail(email)
    clean_name = " ".join(name.strip().split()) or "System Administrator"

    validate_password_policy(
        password,
        role="ADMIN",
        name=clean_name,
        email=clean_gmail,
    )

    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        admin_cnt = db.query(User).filter(User.role == "ADMIN").count()
        if admin_cnt >= settings.MAX_ADMINS:
            raise AppError(
                400,
                "MAX_ADMINS_REACHED",
                f"Maximum number of Admin accounts ({settings.MAX_ADMINS}) already exists.",
            )
        if db.query(User).filter(User.email == clean_gmail).first():
            raise AppError(409, "EMAIL_EXISTS", "An account with this Gmail already exists.")

        adm = User(
            name=clean_name,
            email=clean_gmail,
            password_hash=hash_password(password),
            role="ADMIN",
            status="ACTIVE",
            is_active=True,
            is_email_verified=False,
        )
        db.add(adm)
        db.flush()
        reset_password_history(db, adm, adm.password_hash)
        db.add(
            AuditLog(
                actor_user_id=adm.id,
                action="ADMIN_CREATED_CLI",
                target_type="users",
                target_id=str(adm.id),
                details={"via": "create_admin.py"},
            )
        )
        db.commit()
        db.refresh(adm)
        return adm
    finally:
        db.close()


def main():
    parser = argparse.ArgumentParser(description="Create an Admin account for PlaceIQ.")
    parser.add_argument("--email", required=True, help="Admin Gmail address (must end with @gmail.com)")
    parser.add_argument("--name", default="System Administrator", help="Admin display name")
    parser.add_argument(
        "--allow-production",
        action="store_true",
        help="Explicitly allow creating an Admin when ENV=production",
    )
    args = parser.parse_args()

    settings = get_settings()
    if settings.is_production and not args.allow_production:
        print("ERROR: Refusing to run in production without --allow-production.", file=sys.stderr)
        sys.exit(1)

    pw1 = getpass.getpass("Enter Admin password (min 12 chars, upper+lower+number+special): ")
    pw2 = getpass.getpass("Confirm Admin password: ")
    if pw1 != pw2:
        print("ERROR: Passwords do not match.", file=sys.stderr)
        sys.exit(1)

    try:
        adm = create_admin_account(
            email=args.email,
            password=pw1,
            name=args.name,
            allow_production=args.allow_production,
        )
        print(f"Created ADMIN account id={adm.id} for {adm.email}")
    except (AppError, RuntimeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
