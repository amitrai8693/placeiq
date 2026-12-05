import logging
import time
from abc import ABC, abstractmethod
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Callable, Deque, Dict, Optional, Tuple
import httpx

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.models.platform import EmailLog

logger = logging.getLogger("placeiq.email")

TEST_MAILBOX: Deque[Dict[str, Any]] = deque(maxlen=250)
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


def _neo_wrapper(app_name: str, badge_bg: str, headline: str, body_html: str) -> str:
    return f"""<!DOCTYPE html>
<html lang="en">
  <body style="margin:0;padding:24px;background-color:#FAF7F0;font-family:Arial,Helvetica,sans-serif;color:#111111;">
    <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="max-width:540px;margin:0 auto;background:#FFFFFF;border:3px solid #111111;border-radius:14px;box-shadow:6px 6px 0 #111111;">
      <tr>
        <td style="padding:18px 24px;border-bottom:3px solid #111111;background:{badge_bg};">
          <strong style="font-size:18px;letter-spacing:-0.02em;color:#111111;">{app_name}</strong>
        </td>
      </tr>
      <tr>
        <td style="padding:24px;">
          <h1 style="margin:0 0 10px 0;font-size:20px;color:#111111;">{headline}</h1>
          {body_html}
        </td>
      </tr>
    </table>
  </body>
</html>"""


def build_otp_email_template(
    code: str,
    purpose: str,
    expiry_minutes: int = 5,
    app_name: str = "PlaceIQ",
) -> RenderedEmail:
    if purpose == "reset_password":
        subject = "Reset your password"
        headline = "Password Reset Verification Code"
        subtitle = "Enter the 6-digit code below to reset your password."
    else:
        subject = "Your login code"
        headline = "Two-Step Login Verification"
        subtitle = "Enter the 6-digit code below on the PlaceIQ verification screen."

    body_html = f"""
      <p style="margin:0 0 18px 0;font-size:14px;line-height:1.5;color:#333333;">{subtitle}</p>
      <div style="margin:16px 0;padding:18px;background:#FFFDF7;border:3px solid #111111;border-radius:12px;text-align:center;box-shadow:4px 4px 0 #111111;">
        <span style="font-family:'Courier New',monospace;font-size:34px;font-weight:800;letter-spacing:10px;color:#C8173F;">{code}</span>
      </div>
      <p style="margin:16px 0 8px 0;font-size:13px;font-weight:700;color:#111111;">
        This code expires in {expiry_minutes} minutes and works once.
      </p>
      <p style="margin:16px 0 0 0;padding-top:12px;border-top:2px solid #E5E0D5;font-size:12px;line-height:1.5;color:#555555;">
        If this wasn't you, ignore this email and change your password.
      </p>
    """
    html_body = _neo_wrapper(app_name, "#FFE04D", headline, body_html)
    text_body = (
        f"{app_name} - {headline}\n\n"
        f"{subtitle}\n\n"
        f"Your 6-digit verification code: {code}\n"
        f"Expires in {expiry_minutes} minutes (single use).\n\n"
        f"If this wasn't you, ignore this email and change your password.\n"
    )
    return RenderedEmail(subject=subject, html_body=html_body, text_body=text_body)


def build_invite_email_template(
    invite_url: str,
    role: str = "TPO",
    app_name: str = "PlaceIQ",
) -> RenderedEmail:
    role_label = "Admin" if role.upper() == "ADMIN" else "TPO"
    subject = f"You are invited as {role_label}"
    headline = f"You are invited as {role_label} on {app_name}"
    body_html = f"""
      <p style="margin:0 0 16px 0;font-size:14px;line-height:1.5;color:#333333;">
        An Administrator has invited you to activate your <strong>{role_label}</strong> account on {app_name}.
      </p>
      <div style="margin:20px 0;">
        <a href="{invite_url}" style="display:inline-block;padding:12px 20px;background:#C8173F;color:#FFFFFF;text-decoration:none;font-weight:800;border:3px solid #111111;border-radius:12px;box-shadow:4px 4px 0 #111111;">
          Set Your Password &amp; Activate
        </a>
      </div>
      <p style="margin:12px 0 8px 0;font-size:12px;color:#555555;">
        This one-time invite link expires in 24 hours.
      </p>
      <p style="margin:12px 0 0 0;font-size:12px;color:#555555;">
        If you did not expect this invitation, ignore this email.
      </p>
    """
    html_body = _neo_wrapper(app_name, "#FFE04D", headline, body_html)
    text_body = (
        f"{app_name} - {headline}\n\n"
        f"Set your password using this one-time link (expires in 24 hours):\n{invite_url}\n\n"
        f"If you did not expect this invitation, ignore this email.\n"
    )
    return RenderedEmail(subject=subject, html_body=html_body, text_body=text_body)


def build_admin_login_alert_template(
    login_time: str,
    ip_address: str,
    device: str,
    app_name: str = "PlaceIQ",
) -> RenderedEmail:
    subject = "New admin login"
    headline = "New Admin Sign-In Alert"
    body_html = f"""
      <p style="margin:0 0 14px 0;font-size:14px;line-height:1.5;color:#333333;">
        An Admin account just signed in cleanly with two-step verification.
      </p>
      <div style="padding:14px;background:#FFFDF7;border:2px solid #111111;border-radius:10px;font-size:13px;line-height:1.6;">
        <div><strong>Time:</strong> {login_time}</div>
        <div><strong>IP Address:</strong> {ip_address or 'unknown'}</div>
        <div><strong>Device:</strong> {device or 'unknown'}</div>
      </div>
      <p style="margin:14px 0 0 0;font-size:12px;color:#555555;">
        If this wasn't you, ignore this email and change your password immediately and revoke active sessions.
      </p>
    """
    html_body = _neo_wrapper(app_name, "#FFE04D", headline, body_html)
    text_body = (
        f"{app_name} - New admin login\n\n"
        f"Time: {login_time}\nIP: {ip_address or 'unknown'}\nDevice: {device or 'unknown'}\n\n"
        f"If this wasn't you, change your password immediately.\n"
    )
    return RenderedEmail(subject=subject, html_body=html_body, text_body=text_body)


class EmailProvider(ABC):
    name: str = "base"

    @abstractmethod
    def send(self, to_email: str, subject: str, html_body: str, text_body: str) -> None:
        raise NotImplementedError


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


class BrevoEmailProvider(EmailProvider):
    name = "brevo"

    def send(self, to_email: str, subject: str, html_body: str, text_body: str) -> None:
        settings = get_settings()
        if not settings.BREVO_API_KEY:
            raise RuntimeError("BREVO_API_KEY is not configured")
        sender_email = settings.EMAIL_FROM
        sender_name = settings.APP_NAME
        if "<" in settings.EMAIL_FROM and ">" in settings.EMAIL_FROM:
            sender_name = settings.EMAIL_FROM.split("<", 1)[0].strip() or settings.APP_NAME
            sender_email = settings.EMAIL_FROM.split("<", 1)[1].split(">", 1)[0].strip()

        resp = httpx.post(
            "https://api.brevo.com/v3/smtp/email",
            headers={
                "api-key": settings.BREVO_API_KEY,
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            json={
                "sender": {"name": sender_name, "email": sender_email},
                "to": [{"email": to_email}],
                "subject": subject,
                "htmlContent": html_body,
                "textContent": text_body,
            },
            timeout=10.0,
        )
        if resp.status_code >= 400:
            raise RuntimeError(f"Brevo API error {resp.status_code}: {resp.text[:160]}")


class ConsoleEmailProvider(EmailProvider):
    name = "console"

    def send(self, to_email: str, subject: str, html_body: str, text_body: str) -> None:
        settings = get_settings()
        if settings.is_production:
            raise RuntimeError("ConsoleEmailProvider is blocked when ENV=production")
        # Never log raw OTP or full email address
        logger.info("Dev email queued/dispatched: subject=%r recipient=%s", subject, mask_email(to_email))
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
        raise RuntimeError("EMAIL_MODE='console' is blocked when ENV=production")
    if mode == "resend":
        return ResendEmailProvider()
    if mode == "brevo":
        return BrevoEmailProvider()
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
            last_err = f"{type(exc).__name__}: {str(exc)}"[:240]
            if attempt <= len(backoff_seconds) and prov.name in ("resend", "brevo"):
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
    """Record delivery metadata without writing plain OTPs, invite tokens, or raw emails to DB."""
    settings = get_settings()
    entry = EmailLog(
        to_email=mask_email(to_email),
        subject=subject,
        body=f"Transactional email ({purpose}) queued.",
        provider=(_PROVIDER_OVERRIDE.name if _PROVIDER_OVERRIDE else settings.EMAIL_MODE),
        delivery_status="queued",
        attempts=0,
        last_error="",
    )
    db.add(entry)
    db.flush()
    return entry
