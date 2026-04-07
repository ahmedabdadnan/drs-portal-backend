from apps.documents.models import DocumentChunk
from apps.ingestion.exceptions import StepExecutionError


def run_vector_push(job, config):
    chunks = DocumentChunk.objects.filter(
        document_version=job.document_version,
        embedding_status=DocumentChunk.EmbeddingStatus.COMPLETED,
    )
    if not chunks.exists():
        raise StepExecutionError("vector_push", "NO_EMBEDDINGS", "No embedded chunks available to push.")

    pushed = 0
    for chunk in chunks:
        chunk.vector_store = config.target_vector_store
        chunk.vector_index = config.target_vector_index
        if not chunk.vector_id:
            chunk.vector_id = f"{job.id}-{chunk.chunk_index}"
        chunk.save(update_fields=["vector_store", "vector_index", "vector_id", "updated_at"])
        pushed += 1

    job.pushed_chunks += pushed
    job.save(update_fields=["pushed_chunks", "updated_at"])
    return {"pushed": pushed, "index": config.target_vector_index}
