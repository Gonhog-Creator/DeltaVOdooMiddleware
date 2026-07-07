from datetime import datetime, timezone

from flask import Blueprint, jsonify

from odoo_client import odoo_client

health_bp = Blueprint("health", __name__)


@health_bp.route("/health", methods=["GET"])
def health():
    status = odoo_client.health_check()
    return jsonify(
        {
            "status": "healthy" if status["connected"] else "degraded",
            "odoo_version": status.get("version"),
            "odoo_connected": status["connected"],
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    )
