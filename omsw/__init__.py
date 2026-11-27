"""Online Medicine Shopping Website (OMSW) — Flask application factory."""
from flask import Flask

from .config import Config


def create_app(config_class=Config) -> Flask:
    app = Flask(__name__, instance_relative_config=False)
    app.config.from_object(config_class)

    from . import db
    db.init_app(app)

    from .adapters.notifier import build_notifier
    app.extensions["notifier"] = build_notifier(app.config)

    from .adapters.payment_gateway import SimulatedGateway
    app.extensions["payment_gateway"] = SimulatedGateway()

    from . import security
    security.init_app(app)

    from .controllers import register_blueprints
    register_blueprints(app)

    from . import cli
    cli.init_app(app)

    from . import formatting
    formatting.init_app(app)

    from .controllers.errors import init_app as init_errors
    init_errors(app)
    return app
