import json

from django.db.models import Count
from django.utils.translation import gettext as _
from unfold.components import BaseComponent, register_component


@register_component
class DocumentsPerCompanyChart(BaseComponent):
    def get_context_data(self, **kwargs):
        from apps.documents.models import Document

        context = super().get_context_data(**kwargs)
        if not self.request.user.is_superuser:
            context.update({"height": 0, "data": json.dumps({"labels": [], "datasets": []})})
            return context

        qs = (
            Document.objects.filter(state="active")
            .values("company__name")
            .annotate(count=Count("id"))
            .order_by("-count")[:10]
        )
        labels = [row["company__name"] or _("Unknown") for row in qs]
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
                        "responsive": True,
                        "maintainAspectRatio": False,
                        "scales": {"y": {"beginAtZero": True}},
                        "plugins": {"legend": {"position": "bottom"}},
                    }
                ),
            }
        )
        return context
