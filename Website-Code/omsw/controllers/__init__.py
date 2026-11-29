def register_blueprints(app):
    from . import auth
    app.register_blueprint(auth.bp)
    from . import account
    app.register_blueprint(account.bp)
    from . import catalog
    app.register_blueprint(catalog.bp)
    from . import admin
    app.register_blueprint(admin.bp)
    app.register_blueprint(admin.media)
    from . import admin_inventory
    app.register_blueprint(admin_inventory.bp)
    from . import cart, checkout
    app.register_blueprint(cart.bp)
    app.register_blueprint(checkout.bp)
    from . import orders, admin_orders
    app.register_blueprint(orders.bp)
    app.register_blueprint(admin_orders.bp)
    from . import admin_users
    app.register_blueprint(admin_users.bp)
