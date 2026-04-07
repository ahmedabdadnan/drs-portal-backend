from apps.companies.models import Company
from apps.documents.models import Document
from apps.ingestion.models import IngestionJob


def dashboard_callback(request, context):
    company_filter = {}
    if not request.user.is_superuser:
        membership = request.user.company_memberships.filter(state="active").first()
        if membership:
            company_filter = {"company": membership.company}
        else:
            company_filter = {"company_id": None}

    context.update(
        {
            "cards": [
                {"title": "Active Companies", "metric": Company.objects.filter(state="active").count(), "icon": "business"},
                {"title": "Total Documents", "metric": Document.objects.filter(**company_filter).count(), "icon": "description"},
                {
                    "title": "Ingestion In Progress",
                    "metric": IngestionJob.objects.filter(
                        state__in=["validating", "scanning", "ocr", "chunking", "embedding", "vector_push", "retrying"],
                        **company_filter,
                    ).count(),
                    "icon": "manufacturing",
                },
                {
                    "title": "Dead Letters",
                    "metric": IngestionJob.objects.filter(is_dead_letter=True, **company_filter).count(),
                    "icon": "report_problem",
                },
            ]
        }
    )
    return context
