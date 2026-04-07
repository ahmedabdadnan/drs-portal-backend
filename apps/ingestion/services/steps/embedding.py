from apps.documents.models import DocumentChunk
from apps.ingestion.exceptions import StepExecutionError


def run_embedding(job, config):
    chunks = DocumentChunk.objects.filter(document_version=job.document_version, embedding_status=DocumentChunk.EmbeddingStatus.PENDING)
    if not chunks.exists():
        return {"embedded": 0, "failed": 0, "model": config.embedding_model}

    embedded = 0
    failed = 0
    for chunk in chunks:
        try:
            chunk.mark_embedding_processing(actor=job.triggered_by)
            chunk.mark_embedding_completed(
                vector_id=f"{job.id}-{chunk.chunk_index}",
                model=config.embedding_model,
                dim=config.embedding_dimensions,
                actor=job.triggered_by,
            )
            embedded += 1
        except Exception:
            failed += 1
            chunk.mark_embedding_failed("EMBEDDING_FAILED", "Embedding generation failed")
    job.embedded_chunks += embedded
    job.save(update_fields=["embedded_chunks", "updated_at"])
    if embedded == 0 and failed > 0:
        raise StepExecutionError("embedding", "ALL_CHUNKS_FAILED", "All chunks failed during embedding.")
    return {"embedded": embedded, "failed": failed, "model": config.embedding_model}
