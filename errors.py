import uuid

from flask import jsonify


class ApiError(Exception):
    def __init__(self, code, message, status_code=400, details=None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details or {}


def _error_response(error: ApiError):
    request_id = f"req_{uuid.uuid4().hex[:10]}"
    body = {
        "error": {
            "code": error.code,
            "message": error.message,
            "details": error.details,
            "request_id": request_id,
        }
    }
    return jsonify(body), error.status_code


def register_error_handlers(app):
    @app.errorhandler(ApiError)
    def handle_api_error(error):
        return _error_response(error)

    @app.errorhandler(404)
    def handle_not_found(error):
        return _error_response(ApiError("NOT_FOUND", "Recurso no encontrado", status_code=404))

    @app.errorhandler(Exception)
    def handle_generic_error(error):
        return _error_response(ApiError("INTERNAL_ERROR", str(error), status_code=500))
