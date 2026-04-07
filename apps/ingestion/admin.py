from django.contrib import admin
from django.db import transaction
from unfold.admin import TabularInline
from unfold.decorators import action

from config.admin_mixins import CompanyScopedAdminMixin
from config.admin_utils import BaseProjectAdmin
from apps.ingestion.exceptions import IngestionDomainError
from apps.ingestion.models import IngestionJob, IngestionPipelineConfig, IngestionStepLog
from apps.ingestion.services import IngestionService


class IngestionStepLogInline(TabularInline):
    model = IngestionStepLog
    extra = 0
    can_delete = False
    readonly_fields = (
        "step",
        "status",
        "started_at",
        "completed_at",
        "duration_ms",
        "error_code",
        "error_message",
        "metadata",
        "actor",
    )


@admin.register(IngestionJob)
class IngestionJobAdmin(CompanyScopedAdminMixin, BaseProjectAdmin):
    list_display = (
        "id",
        "document_version",
        "company",
        "project",
        "state",
        "progress_percent",
        "retry_count",
        "is_dead_letter",
        "created_at",
        "updated_at",
    )
    list_filter = ("state", "is_dead_letter", "company", "project")
    search_fields = ("idempotency_key", "document__title", "document_version__original_file_name")
    list_select_related = ("company", "project", "document", "document_version", "triggered_by")
    inlines = (IngestionStepLogInline,)
    readonly_fields = tuple(field.name for field in IngestionJob._meta.fields)

    actions = ("retry_selected_jobs", "cancel_selected_jobs")
    actions_detail = ("retry_single_job", "cancel_single_job", "force_reindex_action")

    @admin.action(description="Retry selected ingestion jobs")
    def retry_selected_jobs(self, request, queryset):
        for job in queryset:
            try:
                with transaction.atomic():
                    IngestionService.retry_job(job.id, actor=request.user)
            except IngestionDomainError as exc:
                self.message_user(request, f"{job.id}: {exc}", level="ERROR")

    @admin.action(description="Cancel selected ingestion jobs")
    def cancel_selected_jobs(self, request, queryset):
        for job in queryset:
            try:
                with transaction.atomic():
                    IngestionService.cancel_job(job.id, reason="Cancelled from admin", actor=request.user)
            except IngestionDomainError as exc:
                self.message_user(request, f"{job.id}: {exc}", level="ERROR")

    @action(description="Retry this job")
    def retry_single_job(self, request, object_id):
        try:
            IngestionService.retry_job(object_id, actor=request.user)
            self.message_user(request, "Job retry dispatched.")
        except IngestionDomainError as exc:
            self.message_user(request, str(exc), level="error")

    @action(description="Cancel this job")
    def cancel_single_job(self, request, object_id):
        try:
            IngestionService.cancel_job(object_id, reason="Cancelled from admin", actor=request.user)
            self.message_user(request, "Job cancelled.")
        except IngestionDomainError as exc:
            self.message_user(request, str(exc), level="error")

    @action(description="Force re-index")
    def force_reindex_action(self, request, object_id):
        try:
            job = self.get_object(request, object_id)
            new_job = IngestionService.force_reindex(job.document_version_id, actor=request.user)
            self.message_user(request, f"Re-index job created: {str(new_job.id)[:8]}")
        except IngestionDomainError as exc:
            self.message_user(request, str(exc), level="error")


@admin.register(IngestionStepLog)
class IngestionStepLogAdmin(CompanyScopedAdminMixin, BaseProjectAdmin):
    company_field_name = "job__company"
    list_display = ("job", "step", "status", "started_at", "completed_at", "duration_ms")
    readonly_fields = tuple(field.name for field in IngestionStepLog._meta.fields)
    search_fields = ("job__idempotency_key", "error_code", "error_message")
    list_filter = ("step", "status")

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(IngestionPipelineConfig)
class IngestionPipelineConfigAdmin(CompanyScopedAdminMixin, BaseProjectAdmin):
    list_display = (
        "company",
        "ocr_engine",
        "chunk_strategy",
        "embedding_model",
        "max_retries",
        "auto_ingest_on_upload",
    )
    list_select_related = ("company",)
    readonly_fields = ("id", "created_at", "updated_at")

    def save_model(self, request, obj, form, change):
        if change:
            obj.update_config(actor=request.user, **form.cleaned_data)
            return
        super().save_model(request, obj, form, change)
