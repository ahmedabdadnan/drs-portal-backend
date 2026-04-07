from django.contrib import admin
from django.db import transaction
from unfold.admin import TabularInline
from unfold.decorators import action

from config.admin_mixins import CompanyScopedAdminMixin
from config.admin_utils import BaseProjectAdmin
from apps.ingestion.exceptions import IngestionDomainError
from apps.ingestion.forms import DataSourceAdminForm, SecretVaultEntryAdminForm
from apps.ingestion.models import DataSource, IngestionJob, IngestionPipelineConfig, IngestionStepLog, SecretVaultEntry, SourceItem, SourceSyncJob
from apps.ingestion.security.providers import InternalDbSecretProvider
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
        "source_type",
        "is_dead_letter",
        "created_at",
        "updated_at",
    )
    list_filter = ("state", "source_type", "is_dead_letter", "company", "project")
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


@admin.register(DataSource)
class DataSourceAdmin(CompanyScopedAdminMixin, BaseProjectAdmin):
    form = DataSourceAdminForm
    list_display = ("name", "company", "source_type", "sync_mode", "status", "last_synced_at")
    list_filter = ("source_type", "sync_mode", "status", "company")
    search_fields = ("name", "credentials_ref")
    list_select_related = ("company",)
    readonly_fields = ("id", "created_at", "updated_at")
    fieldsets = (
        ("Identity", {"fields": ("company", "name", "source_type", "status", "sync_mode")}),
        (
            "Email Source Config",
            {
                "fields": (
                    "email_host",
                    "email_port",
                    "email_protocol",
                    "email_ssl_mode",
                    "email_auth_mode",
                    "email_username",
                    "email_folders_csv",
                    "email_lookback_days",
                    "email_batch_size",
                    "email_include_attachments",
                    "email_cursor_strategy",
                    "email_realtime_enabled",
                )
            },
        ),
        (
            "WhatsApp Source Config",
            {
                "fields": (
                    "whatsapp_workspace_id",
                    "whatsapp_group_ids_csv",
                    "whatsapp_include_media",
                    "whatsapp_batch_size",
                    "whatsapp_media_ocr",
                    "whatsapp_cursor_strategy",
                    "whatsapp_realtime_enabled",
                )
            },
        ),
        ("Secure Vault Credentials", {"fields": ("vault_username", "vault_password", "vault_token", "credentials_ref")}),
        (
            "Omit Filter Rules",
            {"fields": ("omit_sender_domains_csv", "omit_sender_emails_csv", "omit_subject_contains_csv", "omit_group_ids_csv")},
        ),
        ("Metadata", {"fields": ("id", "created_at", "updated_at", "last_synced_at")}),
    )

    def has_view_permission(self, request, obj=None):
        return bool(request.user and request.user.is_active and request.user.is_staff)

    def has_add_permission(self, request):
        return bool(request.user and request.user.is_active and request.user.is_staff)

    def has_change_permission(self, request, obj=None):
        return bool(request.user and request.user.is_active and request.user.is_staff)

    def save_model(self, request, obj, form, change):
        obj.config = form.cleaned_data.get("config", {})
        obj.omit_filters = form.cleaned_data.get("omit_filters", [])
        super().save_model(request, obj, form, change)
        payload = form.cleaned_data.get("vault_credentials_payload", {})
        payload = {k: v for k, v in payload.items() if v}
        if payload:
            provider = InternalDbSecretProvider()
            if obj.credentials_ref:
                obj.credentials_ref = provider.rotate(obj.credentials_ref, payload, actor=request.user)
            else:
                obj.credentials_ref = provider.put(obj.company, payload, actor=request.user, metadata={"source_id": str(obj.id)})
            obj.save(update_fields=["credentials_ref", "updated_at"])


@admin.register(SourceSyncJob)
class SourceSyncJobAdmin(CompanyScopedAdminMixin, BaseProjectAdmin):
    company_field_name = "source__company"
    list_display = ("source", "status", "sync_cursor", "ingested_count", "failed_count", "started_at", "completed_at")
    list_filter = ("status", "source__source_type")
    search_fields = ("source__name", "sync_cursor")
    list_select_related = ("source",)
    readonly_fields = tuple(field.name for field in SourceSyncJob._meta.fields)


@admin.register(SourceItem)
class SourceItemAdmin(CompanyScopedAdminMixin, BaseProjectAdmin):
    list_display = ("source", "external_id", "company", "project", "category", "content_type", "is_latest", "ingested_at")
    list_filter = ("source__source_type", "is_latest", "company")
    search_fields = ("external_id", "version_key", "checksum")
    list_select_related = ("source", "company", "project", "category")
    readonly_fields = tuple(field.name for field in SourceItem._meta.fields)


@admin.register(SecretVaultEntry)
class SecretVaultEntryAdmin(CompanyScopedAdminMixin, BaseProjectAdmin):
    form = SecretVaultEntryAdminForm
    list_display = ("id", "company", "provider", "secret_type", "key_version", "rotated_at", "created_at")
    list_filter = ("provider", "secret_type", "company")
    search_fields = ("id",)
    readonly_fields = ("id", "provider", "key_version", "nonce", "ciphertext", "created_by", "rotated_at", "created_at", "updated_at")
    fieldsets = (
        ("Identity", {"fields": ("company", "secret_type", "metadata")}),
        ("Credentials", {"fields": ("credential_username", "credential_password", "credential_token")}),
        ("System", {"fields": ("id", "provider", "key_version", "created_by", "nonce", "ciphertext", "rotated_at", "created_at", "updated_at")}),
    )

    def save_model(self, request, obj, form, change):
        if not obj.created_by_id:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)

    def has_delete_permission(self, request, obj=None):
        return False
