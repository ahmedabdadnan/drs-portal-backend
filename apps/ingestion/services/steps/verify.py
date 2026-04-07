from apps.documents.models import DocumentChunk
from apps.ingestion.exceptions import StepExecutionError


def verify_index(job, config):
    chunks = list(DocumentChunk.objects.filter(document_version=job.document_version)[:3])
    if not chunks:
        raise StepExecutionError("vector_push", "VERIFICATION_FAILED", "No chunks found for verification.")
    matched = sum(1 for c in chunks if c.vector_id and c.vector_index == config.target_vector_index)
    if matched != len(chunks):
        raise StepExecutionError("vector_push", "INDEX_INCONSISTENT", "Vector index metadata mismatch.")
    return {"verified": True, "checked": len(chunks), "matched": matched}
