import logging
import smtplib
import time
from abc import ABC, abstractmethod
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timezone
from email.message import EmailMessage
from typing import Any, Callable, Deque, Dict, Optional, Tuple
import httpx

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.models.platform import EmailLog

logger = logging.getLogger("placeiq.email")

TEST_MAILBOX: Deque[Dict[str, Any]] = deque(maxlen=200)
_PROVIDER_OVERRIDE: Optional["EmailProvider"] = None


def mask_email(email: str) -> str:
    """Mask email for UI & logs, e.g. 'amit.rai@gmail.com' -> 'a***@gmail.com'."""
    if not email or "@" not in email:
        return "***"
    local, dom = email.split("@", 1)
    first_char = local[:1] if local else "*"
    return f"{first_char}***@{dom}"


@dataclass
class RenderedEmail:
    subject: str
    html_body: str
    text_body: str


def build_otp_email_template(
    code: str,
    purpose: str,
    expiry_minutes: int = 5,
    app_name: str = "PlaceIQ",
) -> RenderedEmail:
    if purpose == "reset_password":
        subject = "Reset your password"
        headline = "Password Reset Verification Code"
        subtitle = "Use the 6-digit security code below to reset your password."
    elif purpose == "roster_activation":
        subject = f"Your {app_name} roster activation code"
        headline = "Student Roster Activation Code"
        subtitle = "Enter the 6-digit code below to verify your email and claim your student account."
    else:
        subject = "Your login code"
        headline = "Two-Step Sign-In Verification"
        subtitle = "Enter the 6-digit code below on the PlaceIQ verification screen."

    html_body = f"""<!DOCTYPE html>
<html lang="en">
  <body style="margin:0;padding:24px;background-color:#FAF7F0;font-family:Arial,Helvetica,sans-serif;color:#111111;">
    <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="max-width:520px;margin:0 auto;background:#FFFFFF;border:3px solid #111111;border-radius:14px;box-shadow:6px 6px 0 #111111;">
      <tr>
        <td style="padding:20px 24px;border-bottom:3px solid #111111;background:#FFE04D;">
          <strong style="font-size:18px;letter-spacing:-0.02em;color:#111111;">{app_name}</strong>
        </td>
      </tr>
      <tr>
        <td style="padding:24px;">
          <h1 style="margin:0 0 8px 0;font-size:20px;color:#111111;">{headline}</h1>
          <p style="margin:0 0 20px 0;font-size:14px;line-height:1.5;color:#333333;">{subtitle}</p>
          <div style="margin:16px 0;padding:18px;background:#FFFDF7;border:3px solid #111111;border-radius:12px;text-align:center;box-shadow:4px 4px 0 #111111;">
            <span style="font-family:'Courier New',monospace;font-size:34px;font-weight:800;letter-spacing:10px;color:#C8173F;">{code}</span>
          </div>
          <p style="margin:16px 0 8px 0;font-size:13px;font-weight:700;color:#111111;">
            This code expires in {expiry_minutes} minutes and can only be used once.
          </p>
          <p style="margin:16px 0 0 0;padding-top:12px;border-top:2px solid #E5E0D5;font-size:12px;line-height:1.5;color:#555555;">
            If this wasn't you, ignore this email and change your password.
          </p>
        </td>
      </tr>
    </table>
  </body>
</html>"""

    text_body = (
        f"{app_name} — {headline}\n\n"
        f"{subtitle}\n\n"
        f"Your 6-digit verification code: {code}\n"
        f"Expires in {expiry_minutes} minutes (single use).\n\n"
        f"If this wasn't you, ignore this email and change your password.\n"
    )
    return RenderedEmail(subject=subject, html_body=html_body, text_body=text_body)


class EmailProvider(ABC):
    name: str = "base"

    @abstractmethod
    def send(self, to_email: str, subject: str, html_body: str, text_body: str) -> None:
        raise NotImplementedError


class SmtpEmailProvider(EmailProvider):
    name = "smtp"

    def send(self, to_email: str, subject: str, html_body: str, text_body: str) -> None:
        settings = get_settings()
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = settings.EMAIL_FROM
        msg["To"] = to_email
        msg.set_content(text_body)
        msg.add_alternative(html_body, subtype="html")

        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10) as smtp:
            smtp.ehlo()
            smtp.starttls()
            smtp.ehlo()
            if settings.SMTP_USER and settings.SMTP_PASSWORD:
                smtp.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            smtp.send_message(msg)


class ResendEmailProvider(EmailProvider):
    name = "resend"

    def send(self, to_email: str, subject: str, html_body: str, text_body: str) -> None:
        settings = get_settings()
        if not settings.RESEND_API_KEY:
            raise RuntimeError("RESEND_API_KEY is not configured")
        resp = httpx.post(
            "https://api.resend.com/emails",
            headers={
                "Authorization": f"Bearer {settings.RESEND_API_KEY}",
                "Content-Type": "application/json",
            },
            json={
                "from": settings.EMAIL_FROM,
                "to": [to_email],
                "subject": subject,
                "html": html_body,
                "text": text_body,
            },
            timeout=10.0,
        )
        if resp.status_code >= 400:
            raise RuntimeError(f"Resend API error {resp.status_code}")


class ConsoleEmailProvider(EmailProvider):
    name = "console"

    def send(self, to_email: str, subject: str, html_body: str, text_body: str) -> None:
        settings = get_settings()
        if settings.is_production:
            raise RuntimeError("ConsoleEmailProvider cannot be used in production")
        # Never log raw OTPs or full recipient emails
        logger.info("Dev console email dispatched: subject=%r recipient=%s", subject, mask_email(to_email))
        TEST_MAILBOX.append(
            {
                "to_email": to_email,
                "masked_email": mask_email(to_email),
                "subject": subject,
                "html_body": html_body,
                "text_body": text_body,
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
        )


def set_email_provider_override(provider: Optional[EmailProvider]) -> None:
    global _PROVIDER_OVERRIDE
    _PROVIDER_OVERRIDE = provider


def get_email_provider() -> EmailProvider:
    if _PROVIDER_OVERRIDE is not None:
        return _PROVIDER_OVERRIDE
    settings = get_settings()
    mode = (settings.EMAIL_MODE or "console").strip().lower()
    if settings.is_production and mode == "console":
        raise RuntimeError("EMAIL_MODE='console' is disallowed when ENV/ENVIRONMENT=production")
    if mode == "smtp":
        return SmtpEmailProvider()
    if mode == "resend":
        return ResendEmailProvider()
    return ConsoleEmailProvider()


def deliver_email_with_retries(
    log_id: int,
    to_email: str,
    subject: str,
    html_body: str,
    text_body: str,
    provider: Optional[EmailProvider] = None,
    session_factory: Callable = SessionLocal,
    backoff_seconds: Tuple[float, ...] = (0.5, 1.5),
) -> bool:
    prov = provider or get_email_provider()
    last_err = ""
    attempts_used = 0
    succeeded = False

    for attempt in range(1, 4):
        attempts_used = attempt
        try:
            prov.send(to_email, subject, html_body, text_body)
            succeeded = True
            break
        except Exception as exc:
            last_err = type(exc).__name__
            if attempt <= len(backoff_seconds) and prov.name in ("smtp", "resend"):
                time.sleep(backoff_seconds[attempt - 1])

    db = session_factory()
    try:
        log_row = db.query(EmailLog).filter(EmailLog.id == log_id).first()
        if log_row:
            log_row.provider = prov.name
            log_row.attempts = attempts_used
            log_row.delivery_status = "sent" if succeeded else "failed"
            log_row.last_error = "" if succeeded else last_err
            db.commit()
    finally:
        db.close()

    return succeeded


def create_email_log_entry(db, to_email: str, subject: str, purpose: str) -> EmailLog:
    """Record delivery metadata without ever writing plain OTPs or unmasked emails to DB."""
    settings = get_settings()
    entry = EmailLog(
        to_email=mask_email(to_email),
        subject=subject,
        body=f"Verification email ({purpose}) queued.",
        provider=(_PROVIDER_OVERRIDE.name if _PROVIDER_OVERRIDE else settings.EMAIL_MODE),
        delivery_status="queued",
        attempts=0,
        last_error="",
    )
    db.add(entry)
    db.flush()
    return entry
