import re
from typing import Any


EQUIPMENT_ID_RE = re.compile(r"^[A-Z0-9][A-Z0-9_-]{1,31}$")
CONTROL_CHARS_RE = re.compile(r"[\x00-\x1f\x7f]")


class ValidationError(ValueError):
    def __init__(self, field: str, message: str):
        self.field = field
        self.message = message
        super().__init__(f"{field}: {message}")


def normalize_equipment_id(raw_id: Any) -> str:
    if not isinstance(raw_id, str):
        raise ValidationError("id", "ID must be a string")
    equipment_id = raw_id.strip().upper()
    if not EQUIPMENT_ID_RE.fullmatch(equipment_id):
        raise ValidationError(
            "id",
            "Use 2-32 characters: uppercase letters, numbers, underscore or hyphen",
        )
    return equipment_id


def validate_dynamic_fields(raw_fields: Any) -> dict[str, str]:
    if not isinstance(raw_fields, dict):
        raise ValidationError("fields", "Fields must be an object")
    if len(raw_fields) > 100:
        raise ValidationError("fields", "At most 100 fields are allowed")

    fields: dict[str, str] = {}
    for raw_key, raw_value in raw_fields.items():
        if not isinstance(raw_key, str):
            raise ValidationError("fields", "Field names must be strings")

        key = raw_key.strip()
        if not key:
            raise ValidationError("fields", "Field names cannot be empty")
        if len(key) > 80:
            raise ValidationError(key, "Field name is too long")
        if CONTROL_CHARS_RE.search(key) or key.startswith("$") or "." in key:
            raise ValidationError(key, "Field name contains unsafe characters")

        if raw_value is None:
            value = ""
        elif isinstance(raw_value, (str, int, float, bool)):
            value = str(raw_value).strip()
        else:
            raise ValidationError(key, "Field values must be simple text or numbers")

        if CONTROL_CHARS_RE.search(value):
            raise ValidationError(key, "Field value contains control characters")
        if len(value) > 1000:
            raise ValidationError(key, "Field value is too long")

        fields[key] = value

    return fields


def validate_equipment_payload(payload: Any, require_id: bool) -> tuple[str | None, dict[str, str]]:
    if not isinstance(payload, dict):
        raise ValidationError("body", "Request body must be a JSON object")

    equipment_id = None
    if require_id:
        equipment_id = normalize_equipment_id(payload.get("id"))
    elif "id" in payload:
        raise ValidationError("id", "Equipment ID cannot be changed")

    fields = validate_dynamic_fields(payload.get("fields", {}))
    return equipment_id, fields
