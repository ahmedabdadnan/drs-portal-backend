from django.db.models import Avg, Count, DurationField, ExpressionWrapper, F
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError

from apps.companies.models import CompanyMembership
from apps.ingestion.models import IngestionJob, IngestionPipelineConfig
from apps.ingestion.exceptions import IngestionDomainError
from apps.ingestion.services import IngestionService
from apps.ingestion.api.serializers import IngestionJobSerializer, IngestionPipelineConfigSerializer
from apps.users.api_permissions import HasCodePermission


def _current_company_id(request):
    if request.user.is_superuser:
        return request.query_params.get("company_id")
    membership = CompanyMembership.objects.filter(user=request.user, state=CompanyMembership.State.ACTIVE).first()
    return str(membership.company_id) if membership else None


class IngestionJobViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = IngestionJobSerializer
    permission_classes = [HasCodePermission]
    permission_code = "ingestion.job.view"

    def get_queryset(self):
        qs = IngestionJob.objects.select_related("company", "project", "document", "document_version").prefetch_related("step_logs")
        company_id = _current_company_id(self.request)
        if company_id:
            qs = qs.filter(company_id=company_id)
        elif not self.request.user.is_superuser:
            qs = qs.none()
        state = self.request.query_params.get("state")
        project_id = self.request.query_params.get("project_id")
        if state:
            qs = qs.filter(state=state)
        if project_id:
            qs = qs.filter(project_id=project_id)
        return qs.order_by("-created_at")

    @action(detail=True, methods=["post"], permission_classes=[HasCodePermission], permission_code="ingestion.job.retry")
    def retry(self, request, pk=None):
        try:
            IngestionService.retry_job(pk, actor=request.user)
        except IngestionDomainError as exc:
            raise ValidationError({"detail": str(exc)})
        return Response(status=status.HTTP_202_ACCEPTED)

    @action(detail=True, methods=["post"], permission_classes=[HasCodePermission], permission_code="ingestion.job.cancel")
    def cancel(self, request, pk=None):
        try:
            IngestionService.cancel_job(pk, reason=request.data.get("reason", "Cancelled by user"), actor=request.user)
        except IngestionDomainError as exc:
            raise ValidationError({"detail": str(exc)})
        return Response(status=status.HTTP_200_OK)

    @action(detail=True, methods=["post"], permission_classes=[HasCodePermission], permission_code="ingestion.job.force_reindex")
    def reindex(self, request, pk=None):
        job = self.get_object()
        try:
            new_job = IngestionService.force_reindex(job.document_version_id, actor=request.user)
        except IngestionDomainError as exc:
            raise ValidationError({"detail": str(exc)})
        return Response({"job_id": str(new_job.id)}, status=status.HTTP_202_ACCEPTED)


class IngestionMetricsViewSet(viewsets.ViewSet):
    permission_classes = [HasCodePermission]
    permission_code = "ingestion.metrics.view"

    def list(self, request):
        company_id = _current_company_id(request)
        qs = IngestionJob.objects.all()
        if company_id:
            qs = qs.filter(company_id=company_id)
        elif not request.user.is_superuser:
            qs = qs.none()

        duration_expr = ExpressionWrapper(F("completed_at") - F("started_at"), output_field=DurationField())
        payload = {
            "by_state": list(qs.values("state").annotate(count=Count("id")).order_by("state")),
            "failure_rate": (qs.filter(state="failed").count() / qs.count()) if qs.exists() else 0,
            "avg_duration": qs.exclude(completed_at__isnull=True).annotate(duration=duration_expr).aggregate(avg=Avg("duration"))["avg"],
        }
        return Response(payload)


class IngestionVectorStatusViewSet(viewsets.ViewSet):
    permission_classes = [HasCodePermission]
    permission_code = "ingestion.vector.sync_status"

    def list(self, request):
        company_id = _current_company_id(request)
        qs = IngestionJob.objects.all()
        if company_id:
            qs = qs.filter(company_id=company_id)
        elif not request.user.is_superuser:
            qs = qs.none()
        return Response(
            {
                "verified_jobs": qs.filter(state="verified").count(),
                "dead_letter_jobs": qs.filter(is_dead_letter=True).count(),
                "failed_jobs": qs.filter(state="failed").count(),
            }
        )


class IngestionPipelineConfigViewSet(viewsets.ModelViewSet):
    serializer_class = IngestionPipelineConfigSerializer
    permission_classes = [HasCodePermission]
    permission_code = "ingestion.pipeline.configure"

    def get_queryset(self):
        company_id = _current_company_id(self.request)
        qs = IngestionPipelineConfig.objects.select_related("company")
        if company_id:
            return qs.filter(company_id=company_id)
        if self.request.user.is_superuser:
            return qs
        return qs.none()
