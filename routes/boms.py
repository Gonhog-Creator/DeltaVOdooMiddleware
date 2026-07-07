from datetime import datetime, timezone

from flask import Blueprint, jsonify, request

from auth import require_auth
from errors import ApiError
from mapping import get_mapping, upsert_mapping
from odoo_client import odoo_client
from validators import require_fields

boms_bp = Blueprint("boms", __name__)

ENTITY_TYPE = "bom"
ODOO_MODEL = "mrp.bom"


def _resolve_product_id(external_ref):
    mapping = get_mapping("product", external_ref)
    if not mapping:
        raise ApiError(
            "PRODUCT_NOT_FOUND",
            f"Producto {external_ref} no encontrado, debe crearse antes de la BoM",
            status_code=400,
        )
    return mapping.odoo_id


@boms_bp.route("/boms", methods=["POST"])
@require_auth
def upsert_bom():
    data = request.get_json(force=True) or {}
    require_fields(data, ["external_ref", "product_external_ref", "lines"])

    external_ref = data["external_ref"]
    product_tmpl_id = _resolve_product_id(data["product_external_ref"])

    bom_line_values = []
    for line in data["lines"]:
        require_fields(line, ["product_external_ref", "product_qty"])
        component_id = _resolve_product_id(line["product_external_ref"])
        bom_line_values.append(
            (0, 0, {"product_id": component_id, "product_qty": line["product_qty"]})
        )

    values = {
        "code": data.get("code"),
        "product_tmpl_id": product_tmpl_id,
        "product_qty": data.get("product_qty", 1.0),
        "type": data.get("type", "normal"),
        "active": data.get("active", True),
        "bom_line_ids": bom_line_values,
    }
    values = {k: v for k, v in values.items() if v is not None}

    now = datetime.now(timezone.utc).isoformat()
    existing = get_mapping(ENTITY_TYPE, external_ref)

    if existing:
        odoo_client.write(ODOO_MODEL, [existing.odoo_id], values)
        bom_id = existing.odoo_id
        status = "updated"
    else:
        bom_id = odoo_client.create(ODOO_MODEL, values)
        upsert_mapping(ENTITY_TYPE, external_ref, bom_id, ODOO_MODEL)
        status = "created"

    response = {
        "status": status,
        "external_ref": external_ref,
        "odoo_id": bom_id,
        "code": data.get("code"),
        "product_qty": data.get("product_qty", 1.0),
        "type": data.get("type", "normal"),
        "lines_count": len(data["lines"]),
    }
    response["created_at" if status == "created" else "updated_at"] = now

    return jsonify(response), 201 if status == "created" else 200


@boms_bp.route("/boms/<external_ref>", methods=["GET"])
@require_auth
def get_bom(external_ref):
    mapping = get_mapping(ENTITY_TYPE, external_ref)
    if not mapping:
        raise ApiError("BOM_NOT_FOUND", "BoM no encontrada", status_code=404)

    records = odoo_client.read(ODOO_MODEL, [mapping.odoo_id])
    if not records:
        raise ApiError("BOM_NOT_FOUND", "BoM no encontrada en Odoo", status_code=404)

    bom = records[0]
    lines = odoo_client.search_read(
        "mrp.bom.line", [["bom_id", "=", mapping.odoo_id]], fields=["id", "product_id", "product_qty"]
    )

    return jsonify(
        {
            "external_ref": external_ref,
            "odoo_id": bom["id"],
            "code": bom.get("code"),
            "product_qty": bom.get("product_qty"),
            "type": bom.get("type"),
            "active": bom.get("active"),
            "lines": [
                {
                    "odoo_id": line["id"],
                    "product": {"name": line["product_id"][1] if line.get("product_id") else None},
                    "product_qty": line.get("product_qty"),
                }
                for line in lines
            ],
        }
    )
