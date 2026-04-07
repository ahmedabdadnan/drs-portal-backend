from apps.ingestion.services.strategies import ExtractionStrategyRegistry


def run_extract_documents(job, config):
    mime_type = (job.document_version.mime_type or "").lower()
    if mime_type.startswith("image/"):
        mime_type = "image/*"
    handler = ExtractionStrategyRegistry.resolve(job.source_type, mime_type)
    if not handler:
        handler = ExtractionStrategyRegistry.resolve(job.source_type, "*")
    return handler(job, config) if handler else {"strategy": "none"}
