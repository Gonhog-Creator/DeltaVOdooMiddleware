from flask import Blueprint, jsonify

from auth import require_auth
from errors import ApiError
from mapping import get_mapping
from odoo_client import odoo_client

status_bp = Blueprint("status", __name__)


@status_bp.route("/status/production-orders/<external_ref>", methods=["GET"])
@require_auth
def production_order_status(external_ref):
    mapping = get_mapping("production_order", external_ref)
    if not mapping:
        raise ApiError(
            "PRODUCTION_ORDER_NOT_FOUND", "Orden de producción no encontrada", status_code=404
        )

    records = odoo_client.read("mrp.production", [mapping.odoo_id])
    if not records:
        raise ApiError(
            "PRODUCTION_ORDER_NOT_FOUND",
            "Orden de producción no encontrada en Odoo",
            status_code=404,
        )

    order = records[0]
    return jsonify(
        {
            "external_ref": external_ref,
            "odoo_id": order["id"],
            "state": order.get("state"),
            "product_qty": order.get("product_qty"),
            "qty_produced": order.get("qty_produced"),
            "date_planned_start": order.get("date_planned_start"),
            "date_finished": order.get("date_finished"),
        }
    )


@status_bp.route("/status/inventory/<product_external_ref>", methods=["GET"])
@require_auth
def inventory_status(product_external_ref):
    mapping = get_mapping("product", product_external_ref)
    if not mapping:
        raise ApiError("PRODUCT_NOT_FOUND", "Producto no encontrado", status_code=404)

    records = odoo_client.read(
        "product.template", [mapping.odoo_id], fields=["qty_available", "virtual_available"]
    )
    if not records:
        raise ApiError("PRODUCT_NOT_FOUND", "Producto no encontrado en Odoo", status_code=404)

    product = records[0]
    return jsonify(
        {
            "product_external_ref": product_external_ref,
            "odoo_id": product["id"],
            "qty_available": product.get("qty_available"),
            "virtual_available": product.get("virtual_available"),
        }
    )


@status_bp.route("/status/payments/<external_ref>", methods=["GET"])
@require_auth
def payment_status(external_ref):
    mapping = get_mapping("payment", external_ref)
    if not mapping:
        raise ApiError("PAYMENT_NOT_FOUND", "Pago no encontrado", status_code=404)

    records = odoo_client.read("account.payment", [mapping.odoo_id], fields=["state", "amount"])
    if not records:
        raise ApiError("PAYMENT_NOT_FOUND", "Pago no encontrado en Odoo", status_code=404)

    payment = records[0]
    return jsonify(
        {
            "external_ref": external_ref,
            "odoo_id": payment["id"],
            "state": payment.get("state"),
            "amount": payment.get("amount"),
        }
    )
