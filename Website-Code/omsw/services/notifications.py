"""Sends templated e-mails through INotificationService (FR-075..FR-081, NFR-026, NFR-031).

A sending failure is logged and never raised, so it cannot roll back the business transaction.
"""
import logging

from flask import current_app, render_template

log = logging.getLogger("omsw.notifications")


def send(template: str, to: str, subject: str, **context) -> bool:
    try:
        body = render_template(f"email/{template}.txt", base_url=current_app.config["BASE_URL"], **context)
        ok = current_app.extensions["notifier"].send(to, subject, body)
    except Exception:                                   # noqa: BLE001 — any transport error is non-fatal
        log.exception("Notification %s to %s raised", template, to)
        return False
    if not ok:
        log.warning("Notification %s to %s was not delivered", template, to)
    return ok


def send_after_commit(template: str, to: str, subject: str, **context):
    """Queue an e-mail so it goes out only if the surrounding transaction commits."""
    from ..db import after_commit
    after_commit(lambda: send(template, to, subject, **context))
