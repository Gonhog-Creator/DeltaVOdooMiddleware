from flask import Blueprint, jsonify, render_template

from activity_log import get_recent_activity
from mapping import get_all_mappings

dashboard_bp = Blueprint("dashboard", __name__)


@dashboard_bp.route("/dashboard", methods=["GET"])
def dashboard():
    return render_template("dashboard.html")


@dashboard_bp.route("/v1/activity", methods=["GET"])
def activity():
    entries = get_recent_activity()
    return jsonify(
        [
            {
                "id": e.id,
                "timestamp": e.timestamp.isoformat() if e.timestamp else None,
                "direction": e.direction,
                "entity_type": e.entity_type,
                "external_ref": e.external_ref,
                "method": e.method,
                "path": e.path,
                "status_code": e.status_code,
                "summary": e.summary,
            }
            for e in entries
        ]
    )


@dashboard_bp.route("/v1/mappings", methods=["GET"])
def mappings():
    entries = get_all_mappings()
    return jsonify(
        [
            {
                "id": m.id,
                "entity_type": m.entity_type,
                "external_ref": m.external_ref,
                "odoo_id": m.odoo_id,
                "odoo_model": m.odoo_model,
                "created_at": m.created_at.isoformat() if m.created_at else None,
                "updated_at": m.updated_at.isoformat() if m.updated_at else None,
            }
            for m in entries
        ]
    )
