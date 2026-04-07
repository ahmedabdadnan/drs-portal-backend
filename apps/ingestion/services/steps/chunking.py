from apps.documents.models import DocumentChunk
from apps.ingestion.exceptions import StepExecutionError


def run_chunking(job, config):
    version = job.document_version
    text = (version.extracted_text or version.original_file_name or "").strip()
    if not text:
        raise StepExecutionError("chunking", "EMPTY_TEXT", "No extracted text available for chunking.")

    chunk_payloads = [{"text": text, "language": version.language, "chunk_index": 0}]
    created = DocumentChunk.build_from_version(version, chunk_payloads, actor=job.triggered_by)
    job.total_chunks = len(created)
    job.save(update_fields=["total_chunks", "updated_at"])
    return {"chunk_count": len(created), "strategy": config.chunk_strategy}
