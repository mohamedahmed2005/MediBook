from flask import jsonify
from werkzeug.exceptions import HTTPException


class ServiceUnavailable(Exception):
    """Raised when a required service is unavailable."""


def error_response(code: str, message: str, status_code: int):
    return jsonify({
        "error": {
            "code": code,
            "message": message
        }
    }), status_code


def register_error_handlers(app):
    @app.errorhandler(ServiceUnavailable)
    def handle_service_unavailable(err):
        return error_response(
            "SERVICE_UNAVAILABLE",
            "A service needed for this request is temporarily unavailable",
            503,
        )

    @app.errorhandler(HTTPException)
    def handle_http_exception(err):
        code_map = {
            400: "VALIDATION_ERROR",
            401: "INVALID_CREDENTIALS",
            404: "NOT_FOUND",
            409: "INVALID_STATUS",
            503: "SERVICE_UNAVAILABLE",
        }
        code = code_map.get(err.code, "SERVER_ERROR")
        return error_response(code, err.description or str(err), err.code or 500)

    @app.errorhandler(Exception)
    def handle_unexpected_exception(err):
        return error_response("INTERNAL_ERROR", "An unexpected error occurred", 500)