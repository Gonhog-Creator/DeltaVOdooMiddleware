from flask import Flask

from config import Config
from errors import register_error_handlers
from mapping import init_db
from routes.auth_routes import auth_bp
from routes.boms import boms_bp
from routes.contacts import contacts_bp
from routes.health import health_bp
from routes.payments import payments_bp
from routes.products import products_bp
from routes.status import status_bp
from routes.webhooks import webhooks_bp


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    init_db()
    register_error_handlers(app)

    app.register_blueprint(auth_bp, url_prefix="/v1")
    app.register_blueprint(health_bp, url_prefix="/v1")
    app.register_blueprint(contacts_bp, url_prefix="/v1")
    app.register_blueprint(products_bp, url_prefix="/v1")
    app.register_blueprint(boms_bp, url_prefix="/v1")
    app.register_blueprint(payments_bp, url_prefix="/v1")
    app.register_blueprint(status_bp, url_prefix="/v1")
    app.register_blueprint(webhooks_bp, url_prefix="/v1")

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=Config.PORT, debug=Config.FLASK_ENV == "development")
