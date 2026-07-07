from datetime import datetime, timezone

from flask import Blueprint, jsonify, request

from auth import require_auth
from errors import ApiError
from mapping import get_mapping, upsert_mapping
from odoo_client import odoo_client
from validators import require_fields

payments_bp = Blueprint("payments", __name__)

ENTITY_TYPE = "payment"
ODOO_MODEL = "account.payment"


def _resolve_partner_id(external_ref):
    mapping = get_mapping("contact", external_ref)
    if not mapping:
        raise ApiError(
            "CONTACT_NOT_FOUND",
            f"Contacto {external_ref} no encontrado, debe crearse antes del pago",
            status_code=400,
        )
    return mapping.odoo_id


@payments_bp.route("/payments", methods=["POST"])
@require_auth
def create_payment():
    data = request.get_json(force=True) or {}
    require_fields(
        data, ["external_ref", "payment_type", "partner_type", "partner_external_ref", "amount"]
    )

    external_ref = data["external_ref"]

    existing = get_mapping(ENTITY_TYPE, external_ref)
    if existing:
        raise ApiError(
            "PAYMENT_ALREADY_EXISTS",
            "El pago ya fue registrado",
            status_code=409,
            details={"odoo_id": existing.odoo_id},
        )

    partner_id = _resolve_partner_id(data["partner_external_ref"])

    values = {
        "payment_type": data["payment_type"],
        "partner_type": data["partner_type"],
        "partner_id": partner_id,
        "amount": data["amount"],
        "date": data.get("payment_date"),
        "memo": data.get("memo"),
    }
    values = {k: v for k, v in values.items() if v is not None}

    payment_id = odoo_client.create(ODOO_MODEL, values)
    odoo_client.execute_kw(ODOO_MODEL, "action_post", [[payment_id]])

    upsert_mapping(ENTITY_TYPE, external_ref, payment_id, ODOO_MODEL)

    now = datetime.now(timezone.utc).isoformat()
    return (
        jsonify(
            {
                "status": "created",
                "external_ref": external_ref,
                "odoo_id": payment_id,
                "payment_type": data["payment_type"],
                "partner_type": data["partner_type"],
                "amount": data["amount"],
                "state": "posted",
                "created_at": now,
            }
        ),
        201,
    )


@payments_bp.route("/payments/<external_ref>", methods=["GET"])
@require_auth
def get_payment(external_ref):
    mapping = get_mapping(ENTITY_TYPE, external_ref)
    if not mapping:
        raise ApiError("PAYMENT_NOT_FOUND", "Pago no encontrado", status_code=404)

    records = odoo_client.read(ODOO_MODEL, [mapping.odoo_id])
    if not records:
        raise ApiError("PAYMENT_NOT_FOUND", "Pago no encontrado en Odoo", status_code=404)

    payment = records[0]
    return jsonify(
        {
            "external_ref": external_ref,
            "odoo_id": payment["id"],
            "payment_type": payment.get("payment_type"),
            "partner_type": payment.get("partner_type"),
            "amount": payment.get("amount"),
            "state": payment.get("state"),
            "date": payment.get("date"),
            "memo": payment.get("memo"),
        }
    )
