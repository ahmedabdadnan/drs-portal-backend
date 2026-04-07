import logging

logger = logging.getLogger(__name__)


def emit_event(event_name: str, payload: dict):
    logger.info("event=%s payload=%s", event_name, payload)
