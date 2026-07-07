import requests
from flask import Blueprint, jsonify, request

from config import Config

webhooks_bp = Blueprint("webhooks", __name__)


@webhooks_bp.route("/webhooks/odoo", methods=["POST"])
def receive_odoo_event():
    event = request.get_json(force=True) or {}

    if Config.DELTAV_WEBHOOK_URL:
        try:
            requests.post(Config.DELTAV_WEBHOOK_URL, json=event, timeout=5)
        except requests.RequestException:
            pass

    return jsonify({"status": "received"}), 200
