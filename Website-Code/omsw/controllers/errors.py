"""Friendly error pages. Details are logged, never shown to the user."""
from flask import render_template

MESSAGES = {
    400: ("Request not accepted", "The form expired or contained something we could not accept. Go back, reload the page and try again."),
    403: ("Not allowed", "Your account does not have access to this page."),
    404: ("Page not found", "The page you asked for does not exist or is no longer available."),
    405: ("Not allowed", "That action cannot be done from this address."),
    413: ("File too large", "The uploaded file is too large. Prescription files can be at most 5 MB."),
    500: ("Something went wrong", "An unexpected error occurred. Nothing was charged. Try again in a moment."),
}


def init_app(app):
    def handler(err):
        code = getattr(err, "code", 500) or 500
        title, message = MESSAGES.get(code, MESSAGES[500])
        description = getattr(err, "description", None)
        if code == 400 and description and "form expired" in description:
            message = description
        return render_template("errors/error.html", code=code, title=title, message=message), code

    for code in MESSAGES:
        app.register_error_handler(code, handler)
