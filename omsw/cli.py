"""Command-line tasks: flask --app omsw init-db | create-admin | load-demo-catalog."""
import click

from .db import init_db


@click.command("init-db")
def init_db_command():
    """Create all tables and the default settings (safe to re-run)."""
    init_db()
    click.echo("Database initialised.")


def init_app(app):
    app.cli.add_command(init_db_command)
