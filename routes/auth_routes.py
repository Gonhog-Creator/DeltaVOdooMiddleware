from flask import Blueprint, jsonify, request

from auth import generate_token
from config import Config

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/auth/token", methods=["POST"])
def token():
    data = request.get_json(force=True) or {}
    api_key = data.get("api_key", "")
    access_token = generate_token(api_key)
    return jsonify(
        {
            "access_token": access_token,
            "token_type": "bearer",
            "expires_in": Config.JWT_EXPIRES_IN,
        }
    )
