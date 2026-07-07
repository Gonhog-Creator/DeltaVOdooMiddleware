from datetime import datetime, timezone

from flask import Blueprint, jsonify, request

from auth import require_auth
from errors import ApiError
from mapping import get_mapping, upsert_mapping
from odoo_client import odoo_client
from validators import require_fields

contacts_bp = Blueprint("contacts", __name__)

ENTITY_TYPE = "contact"
ODOO_MODEL = "res.partner"


@contacts_bp.route("/contacts", methods=["POST"])
@require_auth
def upsert_contact():
    data = request.get_json(force=True) or {}
    require_fields(data, ["external_ref", "name"])

    external_ref = data["external_ref"]
    values = {
        "name": data["name"],
        "is_company": data.get("is_company", False),
        "email": data.get("email"),
        "phone": data.get("phone"),
        "mobile": data.get("mobile"),
        "website": data.get("website"),
        "street": data.get("street"),
        "street2": data.get("street2"),
        "city": data.get("city"),
        "zip": data.get("zip"),
        "vat": data.get("vat"),
        "customer_rank": 1 if data.get("is_customer") else 0,
        "supplier_rank": 1 if data.get("is_supplier") else 0,
    }
    values = {k: v for k, v in values.items() if v is not None}

    now = datetime.now(timezone.utc).isoformat()
    existing = get_mapping(ENTITY_TYPE, external_ref)

    if existing:
        odoo_client.write(ODOO_MODEL, [existing.odoo_id], values)
        return (
            jsonify(
                {
                    "status": "updated",
                    "external_ref": external_ref,
                    "odoo_id": existing.odoo_id,
                    "name": data["name"],
                    "updated_at": now,
                }
            ),
            200,
        )

    odoo_id = odoo_client.create(ODOO_MODEL, values)
    upsert_mapping(ENTITY_TYPE, external_ref, odoo_id, ODOO_MODEL)
    return (
        jsonify(
            {
                "status": "created",
                "external_ref": external_ref,
                "odoo_id": odoo_id,
                "name": data["name"],
                "created_at": now,
            }
        ),
        201,
    )


@contacts_bp.route("/contacts/<external_ref>", methods=["GET"])
@require_auth
def get_contact(external_ref):
    mapping = get_mapping(ENTITY_TYPE, external_ref)
    if not mapping:
        raise ApiError("CONTACT_NOT_FOUND", "Contacto no encontrado", status_code=404)

    records = odoo_client.read(ODOO_MODEL, [mapping.odoo_id])
    if not records:
        raise ApiError("CONTACT_NOT_FOUND", "Contacto no encontrado en Odoo", status_code=404)

    partner = records[0]
    return jsonify(
        {
            "external_ref": external_ref,
            "odoo_id": partner["id"],
            "name": partner.get("name"),
            "is_company": partner.get("is_company"),
            "vat": partner.get("vat"),
            "email": partner.get("email"),
            "phone": partner.get("phone"),
            "mobile": partner.get("mobile"),
            "website": partner.get("website"),
            "street": partner.get("street"),
            "city": partner.get("city"),
            "zip": partner.get("zip"),
        }
    )
