from django.contrib import admin
from django.db import transaction

from apps.companies.models import CompanyMembership
from apps.ingestion.exceptions import IngestionDomainError
from apps.ingestion.models import IngestionJob, IngestionPipelineConfig, IngestionStepLog
from apps.ingestion.services import IngestionService


class IngestionStepLogInline(admin.TabularInline):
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
class IngestionJobAdmin(admin.ModelAdmin):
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
    readonly_fields = [f.name for f in IngestionJob._meta.fields]

    actions = ("retry_selected_jobs", "cancel_selected_jobs")

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if request.user.is_superuser:
            return qs
        membership = CompanyMembership.objects.filter(user=request.user, state=CompanyMembership.State.ACTIVE).first()
        if not membership:
            return qs.none()
        return qs.filter(company_id=membership.company_id)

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


@admin.register(IngestionStepLog)
class IngestionStepLogAdmin(admin.ModelAdmin):
    list_display = ("job", "step", "status", "started_at", "completed_at", "duration_ms")
    readonly_fields = [f.name for f in IngestionStepLog._meta.fields]
    search_fields = ("job__idempotency_key", "error_code", "error_message")
    list_filter = ("step", "status")

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(IngestionPipelineConfig)
class IngestionPipelineConfigAdmin(admin.ModelAdmin):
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

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if request.user.is_superuser:
            return qs
        membership = CompanyMembership.objects.filter(user=request.user, state=CompanyMembership.State.ACTIVE).first()
        if not membership:
            return qs.none()
        return qs.filter(company_id=membership.company_id)

    def save_model(self, request, obj, form, change):
        if change:
            obj.update_config(actor=request.user, **form.cleaned_data)
            return
        super().save_model(request, obj, form, change)
