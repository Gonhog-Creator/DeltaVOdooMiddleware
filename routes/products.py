from datetime import datetime, timezone

from flask import Blueprint, jsonify, request

from auth import require_auth
from errors import ApiError
from mapping import get_mapping, upsert_mapping
from odoo_client import odoo_client
from validators import require_fields

products_bp = Blueprint("products", __name__)

ENTITY_TYPE = "product"
ODOO_MODEL = "product.template"


def _get_or_create_attribute(name, values):
    existing_attr = odoo_client.search_read(
        "product.attribute", [["name", "=", name]], fields=["id"], limit=1
    )
    attribute_id = existing_attr[0]["id"] if existing_attr else odoo_client.create(
        "product.attribute", {"name": name}
    )

    value_ids = []
    for value in values:
        existing_value = odoo_client.search_read(
            "product.attribute.value",
            [["name", "=", value], ["attribute_id", "=", attribute_id]],
            fields=["id"],
            limit=1,
        )
        if existing_value:
            value_ids.append(existing_value[0]["id"])
        else:
            value_ids.append(
                odoo_client.create(
                    "product.attribute.value", {"name": value, "attribute_id": attribute_id}
                )
            )

    return attribute_id, value_ids


@products_bp.route("/products", methods=["POST"])
@require_auth
def upsert_product():
    data = request.get_json(force=True) or {}
    require_fields(data, ["external_ref", "name"])

    external_ref = data["external_ref"]
    values = {
        "name": data["name"],
        "default_code": data.get("default_code"),
        "barcode": data.get("barcode"),
        "type": data.get("type", "product"),
        "list_price": data.get("list_price", 0.0),
        "standard_price": data.get("standard_price", 0.0),
        "sale_ok": data.get("sale_ok", True),
        "purchase_ok": data.get("purchase_ok", True),
        "active": data.get("active", True),
        "description": data.get("description"),
    }
    values = {k: v for k, v in values.items() if v is not None}

    now = datetime.now(timezone.utc).isoformat()
    existing = get_mapping(ENTITY_TYPE, external_ref)

    if existing:
        odoo_client.write(ODOO_MODEL, [existing.odoo_id], values)
        template_id = existing.odoo_id
        status = "updated"
    else:
        template_id = odoo_client.create(ODOO_MODEL, values)
        upsert_mapping(ENTITY_TYPE, external_ref, template_id, ODOO_MODEL)
        status = "created"

    response = {
        "status": status,
        "external_ref": external_ref,
        "odoo_template_id": template_id,
        "name": data["name"],
    }

    attributes = data.get("attributes")
    if attributes:
        attribute_lines = []
        for attr in attributes:
            attribute_id, value_ids = _get_or_create_attribute(attr["name"], attr["values"])
            attribute_lines.append(
                (0, 0, {"attribute_id": attribute_id, "value_ids": [(6, 0, value_ids)]})
            )
        odoo_client.write(ODOO_MODEL, [template_id], {"attribute_line_ids": attribute_lines})

        variants = odoo_client.search_read(
            "product.product",
            [["product_tmpl_id", "=", template_id]],
            fields=["id", "default_code", "display_name"],
        )
        response["variants"] = [
            {"odoo_id": v["id"], "name": v["display_name"], "default_code": v.get("default_code")}
            for v in variants
        ]
        response["variants_count"] = len(variants)

    response["created_at" if status == "created" else "updated_at"] = now

    return jsonify(response), 201 if status == "created" else 200


@products_bp.route("/products/<external_ref>", methods=["GET"])
@require_auth
def get_product(external_ref):
    mapping = get_mapping(ENTITY_TYPE, external_ref)
    if not mapping:
        raise ApiError("PRODUCT_NOT_FOUND", "Producto no encontrado", status_code=404)

    records = odoo_client.read(ODOO_MODEL, [mapping.odoo_id])
    if not records:
        raise ApiError("PRODUCT_NOT_FOUND", "Producto no encontrado en Odoo", status_code=404)

    template = records[0]
    variants = odoo_client.search_read(
        "product.product",
        [["product_tmpl_id", "=", mapping.odoo_id]],
        fields=["id", "default_code", "display_name", "qty_available"],
    )

    return jsonify(
        {
            "external_ref": external_ref,
            "odoo_template_id": template["id"],
            "name": template.get("name"),
            "default_code": template.get("default_code"),
            "list_price": template.get("list_price"),
            "standard_price": template.get("standard_price"),
            "qty_available": template.get("qty_available"),
            "variants": [
                {
                    "odoo_id": v["id"],
                    "default_code": v.get("default_code"),
                    "name": v.get("display_name"),
                    "qty_available": v.get("qty_available"),
                }
                for v in variants
            ],
        }
    )
