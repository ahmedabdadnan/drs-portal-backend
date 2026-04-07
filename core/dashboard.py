from datetime import timedelta

from django.utils import timezone

from core.components.scoping import get_company_filter, remap_company_filter


def dashboard_callback(request, context):
    from apps.companies.models import Company
    from apps.documents.models import Document, DocumentVersion
    from apps.ingestion.models import IngestionJob
    from apps.users.models import User

    cf = get_company_filter(request)
    last_30 = timezone.now() - timedelta(days=30)

    active_companies = Company.objects.filter(state="active").count() if request.user.is_superuser else 1
    total_documents = Document.objects.filter(state="active", **cf).count()
    ingestion_active = IngestionJob.objects.filter(
        state__in=["validating", "scanning", "ocr", "chunking", "embedding", "vector_push", "retrying"],
        **cf,
    ).count()
    ingestion_failed = IngestionJob.objects.filter(state="failed", is_dead_letter=False, **cf).count()
    dead_letters = IngestionJob.objects.filter(is_dead_letter=True, **cf).count()
    verified_last_30 = IngestionJob.objects.filter(state="verified", completed_at__gte=last_30, **cf).count()
    total_versions = DocumentVersion.objects.filter(
        document__state="active",
        **remap_company_filter(cf, "document__company"),
    ).count()
    active_users = User.objects.filter(is_active=True).count() if request.user.is_superuser else None

    context.update(
        {
            "kpi_active_companies": active_companies,
            "kpi_total_documents": total_documents,
            "kpi_total_versions": total_versions,
            "kpi_ingestion_active": ingestion_active,
            "kpi_ingestion_failed": ingestion_failed,
            "kpi_dead_letters": dead_letters,
            "kpi_verified_last_30": verified_last_30,
            "kpi_active_users": active_users,
            "is_superuser": request.user.is_superuser,
        }
    )
    return context
