"""Adapter for INotificationService (SRS v2.0, class diagram V3).

OutboxNotifier keeps sent messages in memory and, in development, writes them as .eml files to instance/outbox
(open them to follow verification and reset links).
SmtpNotifier sends real e-mail through the configured SMTP server.
"""
import logging
import smtplib
from dataclasses import dataclass, field
from datetime import datetime, timezone
from email.message import EmailMessage

log = logging.getLogger("omsw.notifier")


@dataclass
class Message:
    to: str
    subject: str
    body: str
    sent_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


class OutboxNotifier:
    """Development/test transport. Messages stay in memory and, when a folder is configured, are written as .eml
    files you can open (instance/outbox). The log gets recipient and subject only: bodies carry one-time links,
    which must never reach the application log (NFR-020)."""

    def __init__(self, folder=None):
        self.messages: list[Message] = []
        self.folder = folder

    def send(self, to: str, subject: str, body: str) -> bool:
        msg = Message(to, subject, body)
        self.messages.append(msg)
        if self.folder:
            import os
            os.makedirs(self.folder, exist_ok=True)
            eml = EmailMessage()
            eml["To"], eml["Subject"] = to, subject
            eml.set_content(body)
            name = f"{msg.sent_at:%Y%m%d-%H%M%S-%f}.eml"
            with open(os.path.join(self.folder, name), "wb") as fh:
                fh.write(bytes(eml))
        log.info("E-mail queued to %s: %s", to, subject)
        return True


class SmtpNotifier:
    def __init__(self, host, port, user, password, sender):
        self.host, self.port, self.user, self.password, self.sender = host, port, user, password, sender

    def send(self, to: str, subject: str, body: str) -> bool:
        msg = EmailMessage()
        msg["From"], msg["To"], msg["Subject"] = self.sender, to, subject
        msg.set_content(body)
        try:
            with smtplib.SMTP(self.host, self.port, timeout=15) as smtp:
                smtp.starttls()
                if self.user:
                    smtp.login(self.user, self.password)
                smtp.send_message(msg)
            return True
        except (smtplib.SMTPException, OSError):
            # NFR-011: a mail failure must not fail the business transaction; it is logged for retry.
            log.exception("E-mail to %s failed", to)
            return False


def build_notifier(config):
    if config.get("NOTIFIER") == "smtp":
        return SmtpNotifier(config["SMTP_HOST"], config["SMTP_PORT"], config["SMTP_USER"],
                            config["SMTP_PASSWORD"], config["MAIL_FROM"])
    return OutboxNotifier(config.get("OUTBOX_FOLDER"))
