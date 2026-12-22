import logging
import os
import smtplib
from email.message import EmailMessage

logger = logging.getLogger("zaptruv.email")


def send_account_email(to_email: str, subject: str, body: str) -> bool:
    host = os.getenv("SMTP_HOST", "").strip()
    username = os.getenv("SMTP_USER", "").strip()
    password = os.getenv("SMTP_PASS", "")
    sender = os.getenv("SMTP_FROM", "").strip() or username
    port = int(os.getenv("SMTP_PORT", "587"))

    if not host or not sender:
        logger.warning(
            "Email delivery is not configured. Development email for %s:\n%s",
            to_email,
            body,
        )
        return False

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = sender
    message["To"] = to_email
    message.set_content(body)

    try:
        with smtplib.SMTP(host, port, timeout=20) as server:
            server.ehlo()
            server.starttls()
            server.ehlo()
            if username:
                server.login(username, password)
            server.send_message(message)
        return True
    except Exception:
        logger.exception("Could not deliver account email to %s", to_email)
        return False
