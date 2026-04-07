import json
from collections import defaultdict
from datetime import timedelta

from django.db.models import Avg, Count
from django.db.models.functions import TruncDate
from django.utils import timezone
from django.utils.translation import gettext as _
from unfold.components import BaseComponent, register_component

from core.components.scoping import get_company_filter, remap_company_filter


@register_component
class IngestionVolumeChart(BaseComponent):
    def get_context_data(self, **kwargs):
        from apps.ingestion.models import IngestionJob

        context = super().get_context_data(**kwargs)
        cf = get_company_filter(self.request)
        start = timezone.now() - timedelta(days=30)

        qs = (
            IngestionJob.objects.filter(created_at__gte=start, state__in=["verified", "failed", "cancelled"], **cf)
            .annotate(day=TruncDate("created_at"))
            .values("day", "state")
            .annotate(count=Count("id"))
            .order_by("day")
        )

        days = [(start + timedelta(days=i)).date() for i in range(31)]
        verified = defaultdict(int)
        failed = defaultdict(int)
        for row in qs:
            if row["state"] == "verified":
                verified[row["day"]] += row["count"]
            else:
                failed[row["day"]] += row["count"]

        labels = [d.strftime("%d %b") for d in days]
        verified_data = [verified[d] for d in days]
        failed_data = [failed[d] for d in days]
        cumulative = []
        total = 0
        for value in verified_data:
            total += value
            cumulative.append(total)

        context.update(
            {
                "height": 320,
                "data": json.dumps(
                    {
                        "labels": labels,
                        "datasets": [
                            {"label": _("Verified"), "data": verified_data, "backgroundColor": "var(--color-primary-600)", "order": 2},
                            {"label": _("Failed"), "data": failed_data, "backgroundColor": "oklch(57.7% 0.245 27.325)", "order": 2},
                            {
                                "label": _("Cumulative Verified"),
                                "data": cumulative,
                                "borderColor": "var(--color-primary-400)",
                                "backgroundColor": "transparent",
                                "type": "line",
                                "borderWidth": 2,
                                "pointRadius": 0,
                                "order": 1,
                                "yAxisID": "y1",
                            },
                        ],
                        "displayYAxis": True,
                        "maxTicksXLimit": 15,
                    }
                ),
                "options": json.dumps(
                    {
                        "responsive": True,
                        "maintainAspectRatio": False,
                        "scales": {"y": {"beginAtZero": True}, "y1": {"beginAtZero": True, "position": "right", "grid": {"drawOnChartArea": False}}},
                        "plugins": {"legend": {"position": "bottom"}},
                    }
                ),
            }
        )
        return context


@register_component
class IngestionStateDistributionChart(BaseComponent):
    def get_context_data(self, **kwargs):
        from apps.ingestion.models import IngestionJob

        context = super().get_context_data(**kwargs)
        cf = get_company_filter(self.request)
        active_states = ["created", "validating", "scanning", "ocr", "chunking", "embedding", "vector_push", "retrying"]
        qs = IngestionJob.objects.filter(state__in=active_states, **cf).values("state").annotate(count=Count("id")).order_by("state")
        state_map = {row["state"]: row["count"] for row in qs}

        labels, data, colors = [], [], []
        color_map = {
            "created": "var(--color-base-300)",
            "validating": "oklch(70% 0.1 220)",
            "scanning": "oklch(65% 0.12 220)",
            "ocr": "oklch(60% 0.14 260)",
            "chunking": "oklch(65% 0.15 280)",
            "embedding": "var(--color-primary-500)",
            "vector_push": "var(--color-primary-700)",
            "retrying": "oklch(70% 0.18 60)",
        }
        for state in active_states:
            count = state_map.get(state, 0)
            if count > 0:
                labels.append(state.replace("_", " ").title())
                data.append(count)
                colors.append(color_map.get(state, "var(--color-base-400)"))
        if not data:
                labels, data, colors = [_("No active jobs")], [1], ["var(--color-base-200)"]

        context.update(
            {
                "height": 280,
                "data": json.dumps(
                    {
                        "labels": labels,
                        "datasets": [{"data": data, "backgroundColor": colors, "borderWidth": 0}],
                    }
                ),
            }
        )
        return context


@register_component
class IngestionFailureRateChart(BaseComponent):
    def get_context_data(self, **kwargs):
        from apps.ingestion.models import IngestionJob

        context = super().get_context_data(**kwargs)
        cf = get_company_filter(self.request)
        now = timezone.now()
        start = now - timedelta(days=37)
        qs = (
            IngestionJob.objects.filter(completed_at__gte=start, state__in=["verified", "failed"], **cf)
            .annotate(day=TruncDate("completed_at"))
            .values("day", "state")
            .annotate(count=Count("id"))
            .order_by("day")
        )

        daily_verified = defaultdict(int)
        daily_failed = defaultdict(int)
        for row in qs:
            if row["state"] == "verified":
                daily_verified[row["day"]] += row["count"]
            else:
                daily_failed[row["day"]] += row["count"]

        days = [(now - timedelta(days=30) + timedelta(days=i)).date() for i in range(31)]
        rates = []
        for d in days:
            window_start = d - timedelta(days=6)
            window_days = [window_start + timedelta(days=i) for i in range(7)]
            total_v = sum(daily_verified[wd] for wd in window_days)
            total_f = sum(daily_failed[wd] for wd in window_days)
            total = total_v + total_f
            rates.append(round((total_f / total) * 100, 1) if total > 0 else 0)

        context.update(
            {
                "height": 280,
                "data": json.dumps(
                    {
                        "labels": [d.strftime("%d %b") for d in days],
                        "datasets": [
                            {
                                "label": _("Failure Rate %"),
                                "data": rates,
                                "borderColor": "oklch(57.7% 0.245 27.325)",
                                "backgroundColor": "oklch(57.7% 0.245 27.325 / 0.1)",
                                "fill": True,
                                "borderWidth": 2,
                                "pointRadius": 1,
                                "tension": 0.3,
                            }
                        ],
                        "displayYAxis": True,
                        "suffixYAxis": "%",
                        "maxTicksXLimit": 10,
                    }
                ),
                "options": json.dumps(
                    {
                        "responsive": True,
                        "maintainAspectRatio": False,
                        "scales": {"y": {"beginAtZero": True, "max": 100}},
                        "plugins": {"legend": {"position": "bottom"}},
                    }
                ),
            }
        )
        return context


@register_component
class IngestionStepDurationChart(BaseComponent):
    def get_context_data(self, **kwargs):
        from apps.ingestion.models import IngestionStepLog

        context = super().get_context_data(**kwargs)
        cf = get_company_filter(self.request)
        start = timezone.now() - timedelta(days=30)
        step_cf = remap_company_filter(cf, "job__company")
        qs = (
            IngestionStepLog.objects.filter(status="completed", duration_ms__isnull=False, started_at__gte=start, **step_cf)
            .values("step")
            .annotate(avg_ms=Avg("duration_ms"), total=Count("id"))
            .order_by("step")
        )
        step_order = ["validating", "scanning", "ocr", "chunking", "embedding", "vector_push", "verified"]
        step_data = {row["step"]: row["avg_ms"] for row in qs}
        step_labels = {
            "validating": _("Validating"),
            "scanning": _("Scanning"),
            "ocr": _("OCR"),
            "chunking": _("Chunking"),
            "embedding": _("Embedding"),
            "vector_push": _("Vector Push"),
            "verified": _("Verified"),
        }
        labels = [step_labels[s] for s in step_order]
        data = [round((step_data.get(s, 0) or 0) / 1000, 1) for s in step_order]

        context.update(
            {
                "height": 280,
                "data": json.dumps(
                    {
                        "labels": labels,
                        "datasets": [
                            {
                                "label": _("Avg Duration (s)"),
                                "data": data,
                                "backgroundColor": [
                                    "var(--color-base-300)",
                                    "var(--color-base-400)",
                                    "var(--color-primary-400)",
                                    "var(--color-primary-500)",
                                    "var(--color-primary-600)",
                                    "var(--color-primary-700)",
                                    "var(--color-primary-800)",
                                ],
                            }
                        ],
                        "displayYAxis": True,
                        "suffixYAxis": "s",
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
