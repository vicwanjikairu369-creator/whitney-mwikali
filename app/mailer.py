import logging
import smtplib
from email.message import EmailMessage

from .config import settings

logger = logging.getLogger(__name__)


def send_owner_email(subject: str, body: str, reply_to: str = "") -> bool:
    """Send a best-effort notification; never let email failures fail a request."""
    if not settings.smtp_host:
        logger.info("Email notification (SMTP not configured): %s", subject)
        return False
    if not settings.notify_email or not settings.smtp_from:
        logger.warning("Email notification skipped: configure SMTP_FROM and NOTIFY_EMAIL")
        return False

    message = EmailMessage()
    message["Subject"] = subject[:200]
    message["From"] = settings.smtp_from
    message["To"] = settings.notify_email
    if reply_to:
        message["Reply-To"] = reply_to[:200]
    message.set_content(body[:10000])
    try:
        if settings.smtp_port == 465:
            with smtplib.SMTP_SSL(settings.smtp_host, settings.smtp_port, timeout=8) as server:
                if settings.smtp_user:
                    server.login(settings.smtp_user, settings.smtp_pass)
                server.send_message(message)
        else:
            with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=8) as server:
                server.starttls()
                if settings.smtp_user:
                    server.login(settings.smtp_user, settings.smtp_pass)
                server.send_message(message)
        return True
    except (OSError, smtplib.SMTPException) as exc:
        logger.exception("Could not send owner email notification: %s", type(exc).__name__)
        return False