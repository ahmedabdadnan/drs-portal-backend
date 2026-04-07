from apps.ingestion.models import IngestionJob


def get_active_jobs_badge(request):
    count = IngestionJob.objects.filter(
        state__in=["validating", "scanning", "ocr", "chunking", "embedding", "vector_push", "retrying"]
    ).count()
    return count if count > 0 else None


def get_dead_letter_badge(request):
    count = IngestionJob.objects.filter(is_dead_letter=True).count()
    return count if count > 0 else None
