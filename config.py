import os

from dotenv import load_dotenv

load_dotenv()


def _normalize_db_url(url: str) -> str:
    if url.startswith("postgres://"):
        return url.replace("postgres://", "postgresql://", 1)
    return url


class Config:
    ODOO_URL = os.environ.get("ODOO_URL", "http://localhost:8069")
    ODOO_DB = os.environ.get("ODOO_DB", "odoo")
    ODOO_USER = os.environ.get("ODOO_USER", "")
    ODOO_PASSWORD = os.environ.get("ODOO_PASSWORD", "")
    ODOO_API_KEY = os.environ.get("ODOO_API_KEY", "")

    JWT_SECRET = os.environ.get("JWT_SECRET", "dev_secret_change_me")
    JWT_EXPIRES_IN = int(os.environ.get("JWT_EXPIRES_IN", 3600))

    MAPPING_DB_URL = _normalize_db_url(
        os.environ.get("MAPPING_DB_URL")
        or os.environ.get("DATABASE_URL")
        or "sqlite:///mapping.db"
    )

    DELTAV_WEBHOOK_URL = os.environ.get("DELTAV_WEBHOOK_URL", "")
    DELTAV_WEBHOOK_SECRET = os.environ.get("DELTAV_WEBHOOK_SECRET", "")

    FLASK_ENV = os.environ.get("FLASK_ENV", "production")
    PORT = int(os.environ.get("PORT", 5000))
