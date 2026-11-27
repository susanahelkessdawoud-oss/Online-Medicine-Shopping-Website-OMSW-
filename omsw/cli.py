"""Command-line tasks: flask --app omsw init-db | create-admin."""
import click
from flask.cli import with_appcontext

from .db import init_db
from .security import password_problems


@click.command("init-db")
@with_appcontext
def init_db_command():
    """Create all tables and the default settings (safe to re-run)."""
    init_db()
    click.echo("Database initialised.")


@click.command("create-admin")
@click.option("--name", prompt="Full name")
@click.option("--email", prompt="E-mail")
@click.option("--phone", default="", help="Optional phone number")
@click.password_option("--password", prompt="Password")
@with_appcontext
def create_admin_command(name, email, phone, password):
    """Create an active admin (pharmacist) account. The password is prompted, never stored in plain text."""
    from .services.accounts import AccountService
    from .services import validation
    errors = {}
    email = validation.email(errors, email)
    problems = password_problems(password)
    if problems:
        errors["password"] = " ".join(problems)
    svc = AccountService()
    if "email" not in errors and svc.users.by_email(email):
        errors["email"] = "An account with this e-mail already exists."
    if errors:
        raise click.ClickException(" ".join(errors.values()))
    svc.create_user(name, email, phone or None, password, role="ADMIN", active=True)
    click.echo(f"Admin {email} created.")


def init_app(app):
    app.cli.add_command(init_db_command)
    app.cli.add_command(create_admin_command)
