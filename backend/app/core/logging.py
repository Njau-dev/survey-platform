from datetime import UTC, datetime
import json
import logging


_SAFE_EXTRA_FIELDS = (
    "request_id",
    "upstream_request_id",
    "operation",
    "route",
    "method",
    "institution_domain",
    "status_code",
    "duration_ms",
    "outcome",
    "error_category",
    "created_count",
    "updated_count",
    "activated_count",
    "deactivated_count",
    "admin_id",
    "campaign_id",
    "campaign_institution_id",
    "version_id",
    "previous_status",
    "next_status",
    "added_count",
    "removed_count",
    "enabled_count",
    "disabled_count",
    "error_count",
    "participant_state",
    "new_participant",
    "analytics_view",
    "suppressed",
    "export_included_free_text",
    "export_row_count",
)


class SafeJsonFormatter(logging.Formatter):
    """Format only explicitly allow-listed operational metadata."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, object] = {
            "timestamp": datetime.now(UTC).isoformat(),
            "level": record.levelname.lower(),
            "logger": record.name,
            "message": record.getMessage(),
        }
        for field in _SAFE_EXTRA_FIELDS:
            value = getattr(record, field, None)
            if value is not None:
                payload[field] = value
        if record.exc_info:
            payload["error_category"] = type(record.exc_info[1]).__name__
        return json.dumps(payload, separators=(",", ":"), ensure_ascii=True)


def configure_logging() -> None:
    """Configure structured logs for application modules without replacing server logs."""
    app_logger = logging.getLogger("app")
    if any(getattr(handler, "_survey_safe_json", False) for handler in app_logger.handlers):
        return

    handler = logging.StreamHandler()
    handler.setFormatter(SafeJsonFormatter())
    handler._survey_safe_json = True  # type: ignore[attr-defined]
    app_logger.addHandler(handler)
    app_logger.setLevel(logging.INFO)
    app_logger.propagate = False
