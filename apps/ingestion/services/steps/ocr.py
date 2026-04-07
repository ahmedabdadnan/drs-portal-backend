from apps.documents.models import DocumentVersion


def run_ocr(job, config):
    version = job.document_version
    version.mark_ocr_processing()
    version.mark_ocr_completed()
    return {"text_length": len(version.extracted_text or ""), "language": version.language, "engine": config.ocr_engine}
