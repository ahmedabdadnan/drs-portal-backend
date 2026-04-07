from dataclasses import dataclass

from apps.ingestion.security.providers import ExternalSecretProvider, InternalDbSecretProvider


@dataclass
class ConnectorFetchResult:
    items: list
    next_cursor: str = ""


class BaseConnector:
    source_type = "base"

    def fetch_since(self, cursor: str | None = None) -> ConnectorFetchResult:
        return ConnectorFetchResult(items=[], next_cursor=cursor or "")

    def handle_event(self, event: dict) -> list[dict]:
        return []

    def to_source_record(self, raw: dict) -> dict:
        raise NotImplementedError

    def resolve_credentials(self, credentials_ref: str) -> dict:
        if not credentials_ref:
            return {}
        if credentials_ref.startswith("vault://internal/"):
            return InternalDbSecretProvider().get(credentials_ref)
        return ExternalSecretProvider().get(credentials_ref)


class DocumentsConnector(BaseConnector):
    source_type = "document"

    def to_source_record(self, raw: dict) -> dict:
        return {"source_type": self.source_type, **raw}


class EmailConnector(BaseConnector):
    source_type = "email"

    def to_source_record(self, raw: dict) -> dict:
        return {"source_type": self.source_type, **raw}


class WhatsAppConnector(BaseConnector):
    source_type = "whatsapp"

    def to_source_record(self, raw: dict) -> dict:
        return {"source_type": self.source_type, **raw}


class OdooConnector(BaseConnector):
    source_type = "odoo"

    def to_source_record(self, raw: dict) -> dict:
        return {"source_type": self.source_type, **raw}
