from flask import Flask, request

from activity_log import log_activity
from config import Config
from errors import register_error_handlers
from mapping import init_db
from routes.auth_routes import auth_bp
from routes.boms import boms_bp
from routes.contacts import contacts_bp
from routes.dashboard import dashboard_bp
from routes.health import health_bp
from routes.payments import payments_bp
from routes.products import products_bp
from routes.status import status_bp
from routes.webhooks import webhooks_bp

EXCLUDED_LOG_PATHS = ("/v1/health", "/v1/activity", "/v1/mappings", "/dashboard")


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
    app.register_blueprint(dashboard_bp)

    @app.after_request
    def _log_inbound(response):
        if request.path.startswith("/v1/") and request.path not in EXCLUDED_LOG_PATHS:
            external_ref = None
            if request.is_json:
                external_ref = (request.get_json(silent=True) or {}).get("external_ref")
            if not external_ref:
                parts = request.path.strip("/").split("/")
                if len(parts) >= 3:
                    external_ref = parts[-1]

            path_parts = request.path.strip("/").split("/")
            entity_type = path_parts[1] if len(path_parts) > 1 else None

            log_activity(
                direction="inbound",
                entity_type=entity_type,
                external_ref=external_ref,
                method=request.method,
                path=request.path,
                status_code=response.status_code,
                summary=f"{request.method} {request.path} -> {response.status_code}",
            )
        return response

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=Config.PORT, debug=Config.FLASK_ENV == "development")
