from django.db import transaction

from apps.ingestion.enums import IngestionState
from apps.ingestion.exceptions import IngestionDomainError, StepExecutionError
from apps.ingestion.models import IngestionJob, IngestionPipelineConfig
from apps.ingestion.services.strategies import register_default_strategies
from apps.ingestion.services.steps import (
    run_chunk_documents,
    run_embed_documents,
    run_extract_documents,
    run_vector_push,
    scan_file,
    validate_file,
    verify_index,
)


class IngestionService:
    @staticmethod
    @transaction.atomic
    def start_ingestion(document_version, triggered_by=None):
        config = IngestionPipelineConfig.get_or_create_default(document_version.company)
        job = IngestionJob.create_for_version(document_version, triggered_by=triggered_by)
        job.max_retries = config.max_retries
        job.save(update_fields=["max_retries", "updated_at"])
        return job

    @staticmethod
    def execute_pipeline(job_id):
        register_default_strategies()
        job = IngestionJob.objects.select_related("document_version", "company", "project", "document").get(pk=job_id)
        config = IngestionPipelineConfig.get_or_create_default(job.company)

        steps = [
            (IngestionState.VALIDATING, validate_file),
            (IngestionState.SCANNING, scan_file),
            (IngestionState.OCR, run_extract_documents),
            (IngestionState.CHUNKING, run_chunk_documents),
            (IngestionState.EMBEDDING, run_embed_documents),
            (IngestionState.VECTOR_PUSH, run_vector_push),
        ]
        for state, handler in steps:
            if job.state in [IngestionState.CANCELLED, IngestionState.VERIFIED]:
                return
            if job.state == IngestionState.CREATED and state == IngestionState.VALIDATING:
                job.advance_to(IngestionState.VALIDATING, actor=job.triggered_by)
            elif job.state != state:
                continue
            try:
                result = handler(job, config)
                job.mark_step_completed(state, metrics=result, actor=job.triggered_by)
            except StepExecutionError as exc:
                job.mark_failed(exc.error_code, str(exc), failed_step=state, actor=job.triggered_by)
                return
            except Exception as exc:
                job.mark_failed("STEP_FAILED", str(exc), failed_step=state, actor=job.triggered_by)
                return

        if job.state == IngestionState.VECTOR_PUSH:
            try:
                verify_result = verify_index(job, config)
                job.mark_step_completed(IngestionState.VECTOR_PUSH, metrics=verify_result, actor=job.triggered_by)
            except StepExecutionError as exc:
                job.mark_failed(exc.error_code, str(exc), failed_step=IngestionState.VECTOR_PUSH, actor=job.triggered_by)

    @staticmethod
    def retry_job(job_id, actor=None):
        job = IngestionJob.objects.get(pk=job_id)
        job.retry(actor=actor)
        IngestionService.execute_pipeline(job.id)

    @staticmethod
    def cancel_job(job_id, reason, actor=None):
        job = IngestionJob.objects.get(pk=job_id)
        job.cancel(reason=reason, actor=actor)

    @staticmethod
    def force_reindex(document_version_id, actor=None):
        terminal_job = (
            IngestionJob.objects.filter(document_version_id=document_version_id)
            .order_by("-created_at")
            .first()
        )
        if not terminal_job:
            raise IngestionDomainError("No job found for this version.")
        new_job = terminal_job.force_reindex(actor=actor)
        return new_job
