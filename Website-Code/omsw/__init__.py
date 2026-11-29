"""Online Medicine Shopping Website (OMSW) — Flask application factory."""
from flask import Flask

from .config import Config


def create_app(config_class=Config) -> Flask:
    app = Flask(__name__, instance_relative_config=False)
    app.config.from_object(config_class)
    if not app.config["TESTING"] and app.config["SECRET_KEY"] == "dev-only-change-me":
        app.logger.warning("OMSW_SECRET_KEY is not set: using the development key. Sessions and (without "
                           "OMSW_FILE_KEY) prescription encryption are NOT secure. Set both before going live.")

    from . import db
    db.init_app(app)

    from .adapters.notifier import build_notifier
    app.extensions["notifier"] = build_notifier(app.config)

    from .adapters.payment_gateway import SimulatedGateway
    app.extensions["payment_gateway"] = SimulatedGateway()

    from .adapters.file_storage import PrescriptionStore, ProductImageStore
    app.extensions["prescription_store"] = PrescriptionStore(
        app.config["UPLOAD_FOLDER"], app.config.get("FILE_ENCRYPTION_KEY") or app.config["SECRET_KEY"])
    app.extensions["product_image_store"] = ProductImageStore(app.config["PRODUCT_IMAGE_FOLDER"])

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
