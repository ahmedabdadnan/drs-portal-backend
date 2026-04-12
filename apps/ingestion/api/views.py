from django.db.models import Avg, Count, DurationField, ExpressionWrapper, F
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError

from apps.companies.models import CompanyMembership
from apps.ingestion.models import DataSource, IngestionJob, IngestionPipelineConfig, SourceItem, SourceSyncJob
from apps.ingestion.exceptions import IngestionDomainError
from apps.ingestion.source_schema import validate_omit_filters
from apps.ingestion.security.providers import InternalDbSecretProvider
from apps.ingestion.services import IngestionService
from apps.ingestion.api.serializers import (
    DataSourceSerializer,
    IngestionJobSerializer,
    IngestionPipelineConfigSerializer,
    SourceItemSerializer,
    SourceSyncJobSerializer,
)
from apps.users.api_permissions import HasCodePermission


def _allowed_company_ids(request):
    if request.user.is_superuser:
        company_id = request.query_params.get("company_id")
        return [company_id] if company_id else None
    return list(
        CompanyMembership.objects.filter(user=request.user, state=CompanyMembership.State.ACTIVE).values_list("company_id", flat=True)
    )


class IngestionJobViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = IngestionJobSerializer
    permission_classes = [HasCodePermission]
    permission_code = "ingestion.job.view"

    def get_queryset(self):
        qs = IngestionJob.objects.select_related("company", "project", "document", "document_version").prefetch_related("step_logs")
        company_ids = _allowed_company_ids(self.request)
        if company_ids:
            qs = qs.filter(company_id__in=company_ids)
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
        company_ids = _allowed_company_ids(request)
        qs = IngestionJob.objects.all()
        if company_ids:
            qs = qs.filter(company_id__in=company_ids)
        elif not request.user.is_superuser:
            qs = qs.none()

        duration_expr = ExpressionWrapper(F("completed_at") - F("started_at"), output_field=DurationField())
        payload = {
            "by_state": list(qs.values("state").annotate(count=Count("id")).order_by("state")),
            "by_source_type": list(qs.values("source_type").annotate(count=Count("id")).order_by("source_type")),
            "by_source_instance": list(
                qs.exclude(source_item__source_id__isnull=True)
                .values("source_item__source_id", "source_item__source__name")
                .annotate(count=Count("id"))
                .order_by("-count")
            ),
            "failure_rate": (qs.filter(state="failed").count() / qs.count()) if qs.exists() else 0,
            "avg_duration": qs.exclude(completed_at__isnull=True).annotate(duration=duration_expr).aggregate(avg=Avg("duration"))["avg"],
        }
        return Response(payload)


class IngestionVectorStatusViewSet(viewsets.ViewSet):
    permission_classes = [HasCodePermission]
    permission_code = "ingestion.vector.sync_status"

    def list(self, request):
        company_ids = _allowed_company_ids(request)
        qs = IngestionJob.objects.all()
        if company_ids:
            qs = qs.filter(company_id__in=company_ids)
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
        company_ids = _allowed_company_ids(self.request)
        qs = IngestionPipelineConfig.objects.select_related("company")
        if company_ids:
            return qs.filter(company_id__in=company_ids)
        if self.request.user.is_superuser:
            return qs
        return qs.none()


class DataSourceViewSet(viewsets.ModelViewSet):
    serializer_class = DataSourceSerializer
    permission_classes = [HasCodePermission]
    permission_code = "ingestion.source.manage"

    def get_queryset(self):
        company_ids = _allowed_company_ids(self.request)
        qs = DataSource.objects.select_related("company")
        if company_ids:
            return qs.filter(company_id__in=company_ids)
        if self.request.user.is_superuser:
            return qs
        return qs.none()

    def perform_create(self, serializer):
        credentials = serializer.validated_data.pop("credentials", None)
        vault = InternalDbSecretProvider()
        if self.request.user.is_superuser:
            source = serializer.save()
            if credentials:
                source.credentials_ref = vault.put(source.company, credentials, actor=self.request.user, metadata={"source_id": str(source.id)})
                source.save(update_fields=["credentials_ref", "updated_at"])
            return
        company_ids = _allowed_company_ids(self.request) or []
        if len(company_ids) != 1:
            raise ValidationError({"detail": "Specify company explicitly for users with multiple active memberships."})
        source = serializer.save(company_id=company_ids[0])
        if credentials:
            source.credentials_ref = vault.put(source.company, credentials, actor=self.request.user, metadata={"source_id": str(source.id)})
            source.save(update_fields=["credentials_ref", "updated_at"])

    @action(detail=True, methods=["post"], permission_classes=[HasCodePermission], permission_code="ingestion.source.sync")
    def sync(self, request, pk=None):
        source = self.get_object()
        sync_job = SourceSyncJob.objects.create(source=source, sync_cursor=request.data.get("cursor", ""))
        return Response({"sync_job_id": str(sync_job.id)}, status=status.HTTP_202_ACCEPTED)

    @action(detail=True, methods=["post"], permission_classes=[HasCodePermission], permission_code="ingestion.source.manage")
    def health(self, request, pk=None):
        source = self.get_object()
        return Response({"source_id": str(source.id), "status": source.status, "ok": source.status != DataSource.Status.ERROR})

    @action(detail=True, methods=["post"], permission_classes=[HasCodePermission], permission_code="ingestion.source.owner_controls")
    def update_omit_filters(self, request, pk=None):
        source = self.get_object()
        if not CompanyMembership.objects.filter(
            company=source.company,
            user=request.user,
            role=CompanyMembership.Role.OWNER,
            state=CompanyMembership.State.ACTIVE,
        ).exists() and not request.user.is_superuser:
            raise ValidationError({"detail": "Only company owners can update omit filters."})
        source.omit_filters = request.data.get("omit_filters", [])
        source.omit_filters = validate_omit_filters(source.omit_filters)
        source.save(update_fields=["omit_filters", "updated_at"])
        return Response({"status": "updated"})

    @action(
        detail=True,
        methods=["post"],
        permission_classes=[HasCodePermission],
        permission_code="ingestion.source.credentials.rotate",
        url_path="credentials/rotate",
    )
    def credentials_rotate(self, request, pk=None):
        source = self.get_object()
        if not source.credentials_ref:
            raise ValidationError({"detail": "No credentials ref configured for this source."})
        if not CompanyMembership.objects.filter(
            company=source.company,
            user=request.user,
            role=CompanyMembership.Role.OWNER,
            state=CompanyMembership.State.ACTIVE,
        ).exists() and not request.user.is_superuser:
            raise ValidationError({"detail": "Only company owners can rotate credentials."})
        payload = request.data.get("credentials") or {}
        if not isinstance(payload, dict) or not payload:
            raise ValidationError({"credentials": "A non-empty credentials object is required."})
        provider = InternalDbSecretProvider()
        source.credentials_ref = provider.rotate(source.credentials_ref, payload=payload, actor=request.user)
        source.save(update_fields=["credentials_ref", "updated_at"])
        return Response({"status": "rotated", "credentials_ref": source.credentials_ref})

    @action(
        detail=True,
        methods=["post"],
        permission_classes=[HasCodePermission],
        permission_code="ingestion.source.credentials.test",
        url_path="credentials/test",
    )
    def credentials_test(self, request, pk=None):
        source = self.get_object()
        if not source.credentials_ref:
            raise ValidationError({"detail": "No credentials configured."})
        provider = InternalDbSecretProvider()
        payload = provider.get(source.credentials_ref)
        return Response({"ok": True, "has_payload": bool(payload), "keys": sorted(list(payload.keys()))})

    @action(detail=True, methods=["get", "post"], permission_classes=[HasCodePermission], permission_code="ingestion.source.owner_controls", url_path="omit-filters")
    def omit_filters_endpoint(self, request, pk=None):
        source = self.get_object()
        if not CompanyMembership.objects.filter(
            company=source.company,
            user=request.user,
            role=CompanyMembership.Role.OWNER,
            state=CompanyMembership.State.ACTIVE,
        ).exists() and not request.user.is_superuser:
            raise ValidationError({"detail": "Only company owners can manage omit filters."})
        if request.method == "GET":
            return Response({"omit_filters": source.omit_filters})
        source.omit_filters = validate_omit_filters(request.data.get("omit_filters", []))
        source.save(update_fields=["omit_filters", "updated_at"])
        return Response({"omit_filters": source.omit_filters})


class SourceSyncJobViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = SourceSyncJobSerializer
    permission_classes = [HasCodePermission]
    permission_code = "ingestion.source.view"

    def get_queryset(self):
        company_ids = _allowed_company_ids(self.request)
        qs = SourceSyncJob.objects.select_related("source", "source__company")
        if company_ids:
            return qs.filter(source__company_id__in=company_ids)
        if self.request.user.is_superuser:
            return qs
        return qs.none()


class SourceItemViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = SourceItemSerializer
    permission_classes = [HasCodePermission]
    permission_code = "ingestion.source.view"

    def get_queryset(self):
        company_ids = _allowed_company_ids(self.request)
        qs = SourceItem.objects.select_related("source", "company", "project", "category")
        if company_ids:
            return qs.filter(company_id__in=company_ids)
        if self.request.user.is_superuser:
            return qs
        return qs.none()
