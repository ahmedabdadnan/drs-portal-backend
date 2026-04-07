import json
from collections import defaultdict
from datetime import timedelta

from django.db.models import Count
from django.db.models.functions import TruncDate
from django.utils import timezone
from django.utils.translation import gettext as _
from unfold.components import BaseComponent, register_component

from core.components.scoping import get_company_filter, remap_company_filter


@register_component
class DocumentsByMimeTypeChart(BaseComponent):
    def get_context_data(self, **kwargs):
        from apps.documents.models import DocumentVersion

        context = super().get_context_data(**kwargs)
        cf = get_company_filter(self.request)
        version_cf = remap_company_filter(cf, "document__company")
        qs = DocumentVersion.objects.filter(**version_cf).values("mime_type").annotate(count=Count("id")).order_by("-count")[:10]
        mime_display = {
            "application/pdf": "PDF",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document": "DOCX",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": "XLSX",
            "text/plain": "TXT",
            "image/png": "PNG",
            "image/jpeg": "JPEG",
            "text/csv": "CSV",
        }
        labels = [mime_display.get(row["mime_type"], (row["mime_type"] or _("Unknown"))[:20]) for row in qs]
        data = [row["count"] for row in qs]
        if not labels:
            labels = [_("No data")]
            data = [0]
        context.update(
            {
                "height": 280,
                "data": json.dumps({"labels": labels, "datasets": [{"label": _("Documents"), "data": data, "backgroundColor": "var(--color-primary-500)"}], "displayYAxis": True}),
                "options": json.dumps(
                    {
                        "indexAxis": "y",
                        "responsive": True,
                        "maintainAspectRatio": False,
                        "scales": {"x": {"beginAtZero": True}},
                        "plugins": {"legend": {"position": "bottom"}},
                    }
                ),
            }
        )
        return context


@register_component
class DocumentUploadVolumeChart(BaseComponent):
    def get_context_data(self, **kwargs):
        from apps.documents.models import DocumentVersion

        context = super().get_context_data(**kwargs)
        cf = get_company_filter(self.request)
        version_cf = remap_company_filter(cf, "document__company")
        start = timezone.now() - timedelta(days=30)
        qs = (
            DocumentVersion.objects.filter(created_at__gte=start, **version_cf)
            .annotate(day=TruncDate("created_at"))
            .values("day")
            .annotate(count=Count("id"))
            .order_by("day")
        )
        daily = {row["day"]: row["count"] for row in qs}
        days = [(start + timedelta(days=i)).date() for i in range(31)]
        context.update(
            {
                "height": 280,
                "data": json.dumps(
                    {
                        "labels": [d.strftime("%d %b") for d in days],
                        "datasets": [
                            {
                                "label": _("Uploads"),
                                "data": [daily.get(d, 0) for d in days],
                                "borderColor": "var(--color-primary-500)",
                                "backgroundColor": "var(--color-primary-500 / 0.1)",
                                "fill": True,
                                "borderWidth": 2,
                                "pointRadius": 2,
                                "tension": 0.3,
                            }
                        ],
                        "displayYAxis": True,
                        "maxTicksXLimit": 10,
                    }
                ),
                "options": json.dumps(
                    {
                        "responsive": True,
                        "maintainAspectRatio": False,
                        "scales": {"y": {"beginAtZero": True}},
                        "plugins": {"legend": {"position": "bottom"}},
                    }
                ),
            }
        )
        return context


@register_component
class ChunkEmbeddingByProjectChart(BaseComponent):
    def get_context_data(self, **kwargs):
        from apps.documents.models import DocumentChunk
        from apps.projects.models import Project

        context = super().get_context_data(**kwargs)
        cf = get_company_filter(self.request)
        top_projects = (
            DocumentChunk.objects.filter(state="active", **cf)
            .values("project_id")
            .annotate(total=Count("id"))
            .order_by("-total")[:10]
        )
        project_ids = [row["project_id"] for row in top_projects if row["project_id"]]
        projects = {project.id: project.name for project in Project.objects.filter(id__in=project_ids)}
        qs = (
            DocumentChunk.objects.filter(state="active", project_id__in=project_ids, **cf)
            .values("project_id", "embedding_status")
            .annotate(count=Count("id"))
        )

        statuses = ["completed", "pending", "processing", "failed"]
        status_colors = {
            "completed": "var(--color-primary-600)",
            "pending": "var(--color-base-300)",
            "processing": "oklch(70% 0.18 60)",
            "failed": "oklch(57.7% 0.245 27.325)",
        }
        data_map = defaultdict(lambda: defaultdict(int))
        for row in qs:
            data_map[row["project_id"]][row["embedding_status"]] += row["count"]
        labels = [projects.get(project_id, str(project_id)[:8]) for project_id in project_ids]
        if not labels:
            labels = [_("No projects")]
            project_ids = [None]
        status_labels = {
            "completed": _("Completed"),
            "pending": _("Pending"),
            "processing": _("Processing"),
            "failed": _("Failed"),
        }
        datasets = [
            {"label": status_labels[status], "data": [data_map[project_id][status] if project_id else 0 for project_id in project_ids], "backgroundColor": status_colors[status]}
            for status in statuses
        ]

        context.update(
            {
                "height": 320,
                "data": json.dumps({"labels": labels, "datasets": datasets, "displayYAxis": True}),
                "options": json.dumps({"scales": {"x": {"stacked": True}, "y": {"stacked": True}}}),
                
            }
        )
        return context
