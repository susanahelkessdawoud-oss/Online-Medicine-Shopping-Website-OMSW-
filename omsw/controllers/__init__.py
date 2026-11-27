def register_blueprints(app):
    from . import auth
    app.register_blueprint(auth.bp)
