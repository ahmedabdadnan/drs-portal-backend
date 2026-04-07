from __future__ import annotations

from copy import deepcopy

from rest_framework.exceptions import ValidationError


EMAIL_ALLOWED_KEYS = {"connection", "auth", "scope", "ingestion", "sync"}
WHATSAPP_ALLOWED_KEYS = {"tenant", "scope", "ingestion", "sync"}
OMIT_ALLOWED_KINDS = {"sender_email", "sender_domain", "subject_contains", "group_id", "attachment_mime"}
OMIT_ALLOWED_OPERATORS = {"equals", "contains", "starts_with", "ends_with"}


def _require_dict(value, field_name: str):
    if not isinstance(value, dict):
        raise ValidationError({field_name: "Must be an object."})
    return value


def _require_list(value, field_name: str):
    if not isinstance(value, list):
        raise ValidationError({field_name: "Must be a list."})
    return value


def validate_source_config(source_type: str, config: dict) -> dict:
    config = _require_dict(config or {}, "config")
    if source_type == "email":
        unknown = set(config.keys()) - EMAIL_ALLOWED_KEYS
        if unknown:
            raise ValidationError({"config": f"Unsupported email config keys: {sorted(unknown)}"})

        connection = _require_dict(config.get("connection", {}), "config.connection")
        required_conn = {"host", "port", "protocol", "ssl_mode"}
        if not required_conn.issubset(connection.keys()):
            raise ValidationError({"config.connection": f"Missing required keys: {sorted(required_conn - set(connection.keys()))}"})
        if connection["protocol"] not in {"imap", "graph_api"}:
            raise ValidationError({"config.connection.protocol": "Must be one of: imap, graph_api"})

        auth = _require_dict(config.get("auth", {}), "config.auth")
        if auth.get("mode") not in {"password", "oauth2"}:
            raise ValidationError({"config.auth.mode": "Must be one of: password, oauth2"})

        scope = _require_dict(config.get("scope", {}), "config.scope")
        _require_list(scope.get("folders", []), "config.scope.folders")

        ingestion = _require_dict(config.get("ingestion", {}), "config.ingestion")
        if "batch_size" in ingestion and int(ingestion["batch_size"]) <= 0:
            raise ValidationError({"config.ingestion.batch_size": "Must be greater than zero."})

        sync = _require_dict(config.get("sync", {}), "config.sync")
        if sync.get("realtime_enabled") and not sync.get("cursor_strategy"):
            raise ValidationError({"config.sync.cursor_strategy": "Required when realtime_enabled=true"})

    elif source_type == "whatsapp":
        unknown = set(config.keys()) - WHATSAPP_ALLOWED_KEYS
        if unknown:
            raise ValidationError({"config": f"Unsupported whatsapp config keys: {sorted(unknown)}"})
        tenant = _require_dict(config.get("tenant", {}), "config.tenant")
        if not tenant.get("workspace_id"):
            raise ValidationError({"config.tenant.workspace_id": "This field is required."})
        scope = _require_dict(config.get("scope", {}), "config.scope")
        _require_list(scope.get("group_ids", []), "config.scope.group_ids")
    else:
        if not isinstance(config, dict):
            raise ValidationError({"config": "Must be an object."})

    return deepcopy(config)


def validate_omit_filters(omit_filters: list) -> list:
    rules = _require_list(omit_filters or [], "omit_filters")
    if len(rules) > 100:
        raise ValidationError({"omit_filters": "Maximum 100 rules allowed."})

    normalized = []
    seen = set()
    for idx, rule in enumerate(rules):
        if not isinstance(rule, dict):
            raise ValidationError({"omit_filters": f"Rule at index {idx} must be an object."})
        kind = str(rule.get("kind", "")).strip().lower()
        operator = str(rule.get("operator", "equals")).strip().lower()
        value = str(rule.get("value", "")).strip()
        enabled = bool(rule.get("enabled", True))
        reason = str(rule.get("reason", "")).strip()

        if kind not in OMIT_ALLOWED_KINDS:
            raise ValidationError({"omit_filters": f"Rule {idx} invalid kind: {kind}"})
        if operator not in OMIT_ALLOWED_OPERATORS:
            raise ValidationError({"omit_filters": f"Rule {idx} invalid operator: {operator}"})
        if not value:
            raise ValidationError({"omit_filters": f"Rule {idx} value cannot be empty."})

        key = (kind, operator, value.lower())
        if key in seen:
            raise ValidationError({"omit_filters": f"Duplicate rule at index {idx}."})
        seen.add(key)

        normalized.append(
            {
                "kind": kind,
                "operator": operator,
                "value": value,
                "enabled": enabled,
                "reason": reason,
                "created_by": rule.get("created_by"),
                "created_at": rule.get("created_at"),
            }
        )

    return normalized
