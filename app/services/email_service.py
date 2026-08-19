"""
Outbound email notifications.

The only email currently sent by the system is a rejection notice,
triggered when an institution sends a logbook back to a student with
corrections. Kept as a thin, swappable module so the SMTP details can
be replaced with a transactional email provider later without touching
calling code.
"""

import logging
import smtplib
from email.message import EmailMessage

from app.config import get_settings

settings = get_settings()
logger = logging.getLogger(__name__)


def send_email(to_address: str, subject: str, body: str) -> None:
    """
    Send a plain-text email.

    Failures are logged rather than raised, so a transient SMTP outage
    never blocks the underlying business action (e.g. a rejection is
    still recorded in the database even if the notification email fails).
    """
    message = EmailMessage()
    message["From"] = settings.email_from
    message["To"] = to_address
    message["Subject"] = subject
    message.set_content(body)

    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port) as server:
            server.starttls()
            if settings.smtp_username:
                server.login(settings.smtp_username, settings.smtp_password)
            server.send_message(message)
    except Exception:  # noqa: BLE001 — email delivery must never crash the request
        logger.exception("Failed to send email to %s", to_address)


def send_logbook_rejected_email(student_email: str, logbook_type: str, reason: str) -> None:
    """Notify a student that their logbook was rejected, with corrections needed."""
    subject = f"Action required: your {logbook_type} logbook needs corrections"
    body = (
        f"Your {logbook_type} logbook was reviewed and requires corrections "
        f"before it can be approved.\n\nReason given by your institution:\n{reason}\n\n"
        "Please log in, make the necessary corrections, and resubmit."
    )
    send_email(student_email, subject, body)
