from apps.ingestion.exceptions import StepExecutionError


def validate_file(job, config):
    version = job.document_version
    if not version.file_path:
        raise StepExecutionError("validating", "FILE_NOT_FOUND", "Document path missing.")
    if version.file_size > config.max_file_size_mb * 1024 * 1024:
        raise StepExecutionError("validating", "FILE_TOO_LARGE", "File exceeds max size.")
    if config.allowed_mime_types and version.mime_type not in config.allowed_mime_types:
        raise StepExecutionError("validating", "INVALID_MIME_TYPE", "Mime type not allowed.")
    if not version.file_hash:
        raise StepExecutionError("validating", "HASH_MISSING", "Missing file hash.")
    return {"valid": True, "mime_type": version.mime_type, "file_size": version.file_size}
