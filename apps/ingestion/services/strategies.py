from dataclasses import dataclass

@dataclass(frozen=True)
class SourceRecord:
    source_type: str
    source_instance_id: str | None
    external_id: str
    company_id: str
    project_id: str | None
    category_id: str | None
    content_type: str
    content_text: str
    content_metadata: dict
    ingested_at: str | None
    checksum: str
    version_key: str


class ExtractionStrategyRegistry:
    _handlers = {}

    @classmethod
    def register(cls, source_type: str, content_type: str, handler):
        cls._handlers[(source_type, content_type)] = handler

    @classmethod
    def resolve(cls, source_type: str, content_type: str):
        return cls._handlers.get((source_type, content_type)) or cls._handlers.get((source_type, "*"))


class ChunkStrategyRegistry:
    _handlers = {}

    @classmethod
    def register(cls, source_type: str, handler):
        cls._handlers[source_type] = handler

    @classmethod
    def resolve(cls, source_type: str):
        return cls._handlers.get(source_type)


class EmbeddingStrategyRegistry:
    _handlers = {}

    @classmethod
    def register(cls, source_type: str, handler):
        cls._handlers[source_type] = handler

    @classmethod
    def resolve(cls, source_type: str):
        return cls._handlers.get(source_type)


def extract_pdf(job, config):
    return {"strategy": "pdf", "mime_type": job.document_version.mime_type}


def extract_docx(job, config):
    return {"strategy": "docx", "mime_type": job.document_version.mime_type}


def extract_xlsx(job, config):
    return {"strategy": "xlsx", "mime_type": job.document_version.mime_type}


def extract_ocr(job, config):
    from apps.ingestion.services.steps.ocr import run_ocr

    return run_ocr(job, config)


def chunk_documents(job, config):
    from apps.ingestion.services.steps.chunking import run_chunking

    return run_chunking(job, config)


def embed_documents(job, config):
    from apps.ingestion.services.steps.embedding import run_embedding

    return run_embedding(job, config)


def register_default_strategies():
    ExtractionStrategyRegistry.register("document", "application/pdf", extract_pdf)
    ExtractionStrategyRegistry.register(
        "document",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        extract_docx,
    )
    ExtractionStrategyRegistry.register(
        "document",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        extract_xlsx,
    )
    ExtractionStrategyRegistry.register("document", "image/*", extract_ocr)
    ExtractionStrategyRegistry.register("document", "*", extract_pdf)
    ChunkStrategyRegistry.register("document", chunk_documents)
    EmbeddingStrategyRegistry.register("document", embed_documents)
