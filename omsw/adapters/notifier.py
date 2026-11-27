"""Adapter for INotificationService (SRS v2.0, class diagram V3).

OutboxNotifier keeps sent messages in memory and writes them to the application log; it is the
development/test transport (the verification and reset links can be read from the log).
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
    def __init__(self):
        self.messages: list[Message] = []

    def send(self, to: str, subject: str, body: str) -> bool:
        self.messages.append(Message(to, subject, body))
        log.info("E-mail to %s | %s\n%s", to, subject, body)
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
    return OutboxNotifier()
