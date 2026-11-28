"""INotificationService adapters (FR-081, NFR-026, NFR-031)."""
import smtplib

from omsw.adapters.notifier import OutboxNotifier, SmtpNotifier, build_notifier


class FakeSMTP:
    sent = []
    fail = False

    def __init__(self, host, port, timeout):
        self.host, self.port = host, port

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def starttls(self):
        pass

    def login(self, user, password):
        self.user = user

    def send_message(self, msg):
        if FakeSMTP.fail:
            raise smtplib.SMTPServerDisconnected("gone")
        FakeSMTP.sent.append(msg)


def test_smtp_notifier_sends_and_reports_failure(monkeypatch):
    monkeypatch.setattr(smtplib, "SMTP", FakeSMTP)
    n = SmtpNotifier("mail.example.com", 587, "user", "pw", "no-reply@omsw.local")
    assert n.send("a@example.com", "Hello", "Body") is True
    msg = FakeSMTP.sent[-1]
    assert (msg["To"], msg["Subject"], msg["From"]) == ("a@example.com", "Hello", "no-reply@omsw.local")
    FakeSMTP.fail = True
    try:
        assert n.send("a@example.com", "Hello", "Body") is False         # logged, not raised (NFR-026)
    finally:
        FakeSMTP.fail = False


def test_outbox_writes_eml_files(tmp_path):
    n = OutboxNotifier(str(tmp_path))
    n.send("a@example.com", "Verify", "Open https://x/verify/abc")
    files = list(tmp_path.glob("*.eml"))
    assert len(files) == 1 and b"verify/abc" in files[0].read_bytes()


def test_build_notifier_picks_transport():
    assert isinstance(build_notifier({"NOTIFIER": "outbox"}), OutboxNotifier)
    smtp = build_notifier({"NOTIFIER": "smtp", "SMTP_HOST": "h", "SMTP_PORT": 25, "SMTP_USER": "", "SMTP_PASSWORD": "",
                           "MAIL_FROM": "x@y.z"})
    assert isinstance(smtp, SmtpNotifier)
