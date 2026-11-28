"""Command-line tasks: flask --app omsw init-db | create-admin | seed-demo | backup-db."""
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


@click.command("backup-db")
@click.argument("target", type=click.Path(dir_okay=False))
@with_appcontext
def backup_db_command(target):
    """Copy the live database to TARGET with SQLite's online backup (safe while the site runs). NFR-025:
    schedule it daily, e.g. cron: 0 2 * * * flask --app omsw backup-db /backups/omsw-$(date +%F).sqlite3"""
    import os
    import sqlite3
    from .db import get_db
    os.makedirs(os.path.dirname(os.path.abspath(target)), exist_ok=True)
    dest = sqlite3.connect(target)
    try:
        get_db().backup(dest)
    finally:
        dest.close()
    click.echo(f"Backup written to {target}.")


@click.command("seed-demo")
@with_appcontext
def seed_demo_command():
    """Fill an EMPTY catalogue with fictional demo categories and products (no accounts are created)."""
    from .seed import CatalogueNotEmpty, seed_demo
    try:
        cats, products = seed_demo()
    except CatalogueNotEmpty as exc:
        raise click.ClickException(str(exc))
    click.echo(f"Demo catalogue added: {cats} categories, {products} products (fictional data).")


def init_app(app):
    app.cli.add_command(seed_demo_command)
    app.cli.add_command(backup_db_command)
    app.cli.add_command(init_db_command)
    app.cli.add_command(create_admin_command)
