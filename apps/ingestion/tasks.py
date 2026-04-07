from celery import shared_task
from django.utils import timezone

from apps.ingestion.enums import IngestionState
from apps.ingestion.models import IngestionJob
from apps.ingestion.services import IngestionService


@shared_task(
    bind=True,
    max_retries=0,
    acks_late=True,
    reject_on_worker_lost=True,
    time_limit=1800,
    soft_time_limit=1500,
)
def execute_ingestion_pipeline(self, job_id: str):
    IngestionService.execute_pipeline(job_id)


@shared_task
def poll_retryable_jobs():
    jobs = IngestionJob.objects.filter(
        state=IngestionState.FAILED,
        is_dead_letter=False,
        next_retry_at__lte=timezone.now(),
    ).select_related("company")
    for job in jobs:
        IngestionService.retry_job(job.id)
