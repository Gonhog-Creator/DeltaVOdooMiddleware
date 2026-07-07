from errors import ApiError


def require_fields(data, fields):
    missing = [f for f in fields if f not in data or data[f] in (None, "")]
    if missing:
        raise ApiError(
            "VALIDATION_ERROR",
            "Faltan campos requeridos",
            status_code=400,
            details={"missing_fields": missing},
        )
