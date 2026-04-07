from apps.ingestion.exceptions import StepExecutionError


def scan_file(job, config):
    if not config.security_scan_enabled:
        return {"clean": True, "scanner": "disabled", "skipped": True}
    if not job.document_version.file_path:
        raise StepExecutionError("scanning", "SCAN_INPUT_MISSING", "Missing source for scan.")
    return {"clean": True, "scanner": "mock-scanner"}
