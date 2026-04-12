import uuid
from datetime import timedelta

from django.conf import settings
from django.db import models, transaction
from django.db.models import Q
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.documents.models import Document, DocumentChunk, DocumentVersion
from apps.ingestion.enums import IngestionState, StepStatus
from apps.ingestion.events import emit_event
from apps.ingestion.exceptions import (
    CompanySuspendedError,
    IllegalStateTransitionError,
    IngestionJobAlreadyExistsError,
    IngestionJobAlreadyTerminalError,
    IngestionJobNotRetryableError,
    InvalidDocumentVersionStateError,
    MaxRetriesExceededError,
    ProjectArchivedError,
)
from apps.ingestion.managers import IngestionJobManager
from apps.ingestion.source_schema import validate_omit_filters, validate_source_config


class BaseEntity(models.Model):
    id = models.UUIDField(_("ID"), primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(_("Created At"), auto_now_add=True)
    updated_at = models.DateTimeField(_("Updated At"), auto_now=True)

    class Meta:
        abstract = True


class IngestionJob(BaseEntity):
    class SourceType(models.TextChoices):
        DOCUMENT = "document", _("Document")
        WHATSAPP = "whatsapp", _("WhatsApp")
        EMAIL = "email", _("Email")
        ODOO = "odoo", _("Odoo")

    company = models.ForeignKey(
        "companies.Company",
        verbose_name=_("Company"),
        on_delete=models.PROTECT,
        related_name="ingestion_jobs",
        editable=False,
    )
    project = models.ForeignKey(
        "projects.Project",
        verbose_name=_("Project"),
        on_delete=models.PROTECT,
        related_name="ingestion_jobs",
        null=True,
        blank=True,
    )
    document = models.ForeignKey(
        Document,
        verbose_name=_("Document"),
        on_delete=models.PROTECT,
        related_name="ingestion_jobs",
        editable=False,
    )
    document_version = models.ForeignKey(
        DocumentVersion,
        verbose_name=_("Document Version"),
        on_delete=models.PROTECT,
        related_name="ingestion_jobs",
    )
    triggered_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="triggered_ingestion_jobs"
    )

    state = models.CharField(verbose_name=_("State"), max_length=20, choices=IngestionState.choices, default=IngestionState.CREATED)
    failed_step = models.CharField(max_length=20, null=True, blank=True)
    current_step_started_at = models.DateTimeField(null=True, blank=True)

    progress_percent = models.PositiveSmallIntegerField(verbose_name=_("Progress Percent"), default=0)
    total_chunks = models.PositiveIntegerField(null=True, blank=True)
    embedded_chunks = models.PositiveIntegerField(default=0)
    pushed_chunks = models.PositiveIntegerField(default=0)

    retry_count = models.PositiveSmallIntegerField(verbose_name=_("Retry Count"), default=0)
    max_retries = models.PositiveSmallIntegerField(default=3)
    last_error_code = models.CharField(max_length=80, null=True, blank=True)
    last_error_message = models.TextField(null=True, blank=True)
    last_failed_at = models.DateTimeField(null=True, blank=True)
    next_retry_at = models.DateTimeField(null=True, blank=True)
    is_dead_letter = models.BooleanField(verbose_name=_("Is Dead Letter"), default=False)
    source_type = models.CharField(verbose_name=_("Source Type"), max_length=20, choices=SourceType.choices, default=SourceType.DOCUMENT)
    source_item = models.ForeignKey(
        "ingestion.SourceItem",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="ingestion_jobs",
    )
    category = models.ForeignKey("documents.Category", on_delete=models.SET_NULL, null=True, blank=True, related_name="ingestion_jobs")
    vector_namespace = models.CharField(max_length=120, blank=True, default="")

    idempotency_key = models.CharField(max_length=255, unique=True)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    objects = IngestionJobManager()

    class Meta:
        verbose_name = _("Ingestion Job")
        verbose_name_plural = _("Ingestion Jobs")
        constraints = [
            models.UniqueConstraint(fields=["idempotency_key"], name="uq_ingestion_idempotency"),
            models.UniqueConstraint(
                fields=["document_version"],
                condition=Q(
                    state__in=[
                        IngestionState.CREATED,
                        IngestionState.VALIDATING,
                        IngestionState.SCANNING,
                        IngestionState.OCR,
                        IngestionState.CHUNKING,
                        IngestionState.EMBEDDING,
                        IngestionState.VECTOR_PUSH,
                        IngestionState.RETRYING,
                    ]
                ),
                name="uq_one_active_job_per_version",
            ),
        ]
        indexes = [
            models.Index(fields=["company", "state"]),
            models.Index(fields=["company", "project", "state"]),
            models.Index(fields=["state", "next_retry_at"]),
            models.Index(fields=["document_version"]),
            models.Index(fields=["is_dead_letter", "company"]),
            models.Index(fields=["created_at"]),
        ]

    @staticmethod
    def _state_progress_map():
        return {
            IngestionState.CREATED: 0,
            IngestionState.VALIDATING: 5,
            IngestionState.SCANNING: 15,
            IngestionState.OCR: 30,
            IngestionState.CHUNKING: 50,
            IngestionState.EMBEDDING: 70,
            IngestionState.VECTOR_PUSH: 90,
            IngestionState.VERIFIED: 100,
        }

    @classmethod
    @transaction.atomic
    def create_for_version(cls, document_version, triggered_by=None, key_suffix=None):
        document = document_version.document
        if document.state not in [Document.State.ACTIVE]:
            raise InvalidDocumentVersionStateError("Document must be active for ingestion.")
        if document_version.company.state != document_version.company.State.ACTIVE:
            raise CompanySuspendedError("Company is not active.")
        if document_version.project and document_version.project.state == document_version.project.State.ARCHIVED:
            raise ProjectArchivedError("Project is archived.")

        active_exists = cls.objects.filter(
            document_version=document_version,
            state__in=[
                IngestionState.CREATED,
                IngestionState.VALIDATING,
                IngestionState.SCANNING,
                IngestionState.OCR,
                IngestionState.CHUNKING,
                IngestionState.EMBEDDING,
                IngestionState.VECTOR_PUSH,
                IngestionState.RETRYING,
            ],
        ).exists()
        if active_exists:
            raise IngestionJobAlreadyExistsError("An active ingestion job already exists for this version.")

        idempotency_key = f"{document_version.id}:{document_version.version_number}:{document_version.file_hash}"
        if key_suffix:
            idempotency_key = f"{idempotency_key}:{key_suffix}"
        job = cls.objects.create(
            company=document_version.company,
            project=document_version.project,
            document=document,
            document_version=document_version,
            triggered_by=triggered_by,
            idempotency_key=idempotency_key,
            state=IngestionState.CREATED,
            progress_percent=0,
            source_type=cls.SourceType.DOCUMENT,
            vector_namespace=f"documents:{document_version.company.code.lower()}",
        )
        emit_event(
            "ingestion.job.created",
            {
                "job_id": str(job.id),
                "company_id": str(job.company_id),
                "document_version_id": str(document_version.id),
                "triggered_by": str(triggered_by.id) if triggered_by else None,
            },
        )
        return job

    def _check_not_terminal(self):
        if self.state in [IngestionState.VERIFIED, IngestionState.CANCELLED]:
            raise IngestionJobAlreadyTerminalError("Job is terminal.")
        if self.state == IngestionState.FAILED and self.is_dead_letter:
            raise IngestionJobAlreadyTerminalError("Dead-letter job is terminal.")

    def _allowed_transitions(self):
        return {
            IngestionState.CREATED: [IngestionState.VALIDATING, IngestionState.CANCELLED],
            IngestionState.VALIDATING: [IngestionState.SCANNING, IngestionState.FAILED, IngestionState.CANCELLED],
            IngestionState.SCANNING: [IngestionState.OCR, IngestionState.FAILED, IngestionState.CANCELLED],
            IngestionState.OCR: [IngestionState.CHUNKING, IngestionState.FAILED, IngestionState.CANCELLED],
            IngestionState.CHUNKING: [IngestionState.EMBEDDING, IngestionState.FAILED, IngestionState.CANCELLED],
            IngestionState.EMBEDDING: [IngestionState.VECTOR_PUSH, IngestionState.FAILED, IngestionState.CANCELLED],
            IngestionState.VECTOR_PUSH: [IngestionState.VERIFIED, IngestionState.FAILED, IngestionState.CANCELLED],
            IngestionState.FAILED: [IngestionState.RETRYING],
            IngestionState.RETRYING: [
                IngestionState.VALIDATING,
                IngestionState.SCANNING,
                IngestionState.OCR,
                IngestionState.CHUNKING,
                IngestionState.EMBEDDING,
                IngestionState.VECTOR_PUSH,
            ],
        }

    @transaction.atomic
    def advance_to(self, next_state, actor=None):
        self._check_not_terminal()
        allowed = self._allowed_transitions().get(self.state, [])
        if next_state not in allowed:
            raise IllegalStateTransitionError(self.state, next_state)

        from_state = self.state
        now = timezone.now()
        if self.started_at is None:
            self.started_at = now
        self.state = next_state
        self.current_step_started_at = now
        self.progress_percent = self._state_progress_map().get(next_state, self.progress_percent)
        if next_state == IngestionState.VERIFIED:
            self.completed_at = now
            self.progress_percent = 100
            emit_event(
                "ingestion.job.verified",
                {"job_id": str(self.id), "total_chunks": self.total_chunks, "duration_total_ms": None},
            )
        self.save(update_fields=["state", "current_step_started_at", "progress_percent", "started_at", "completed_at", "updated_at"])
        emit_event(
            "ingestion.job.step_changed",
            {"job_id": str(self.id), "from_state": from_state, "to_state": next_state},
        )

    @transaction.atomic
    def mark_step_completed(self, step, metrics=None, actor=None):
        metrics = metrics or {}
        step_log = IngestionStepLog.objects.create(
            job=self,
            step=step,
            status=StepStatus.COMPLETED,
            completed_at=timezone.now(),
            metadata=metrics,
            actor=actor,
        )
        next_map = {
            IngestionState.VALIDATING: IngestionState.SCANNING,
            IngestionState.SCANNING: IngestionState.OCR,
            IngestionState.OCR: IngestionState.CHUNKING,
            IngestionState.CHUNKING: IngestionState.EMBEDDING,
            IngestionState.EMBEDDING: IngestionState.VECTOR_PUSH,
            IngestionState.VECTOR_PUSH: IngestionState.VERIFIED,
        }
        if step == self.state and step in next_map:
            self.advance_to(next_map[step], actor=actor)
        emit_event(
            "ingestion.job.step_completed",
            {"job_id": str(self.id), "step": step, "duration_ms": step_log.duration_ms, "metadata": metrics},
        )

    @transaction.atomic
    def mark_failed(self, error_code, error_message, failed_step=None, actor=None):
        self._check_not_terminal()
        failed_step = failed_step or self.state
        self.state = IngestionState.FAILED
        self.failed_step = failed_step
        self.last_error_code = error_code
        self.last_error_message = error_message
        self.last_failed_at = timezone.now()
        if self.retry_count >= self.max_retries:
            self.is_dead_letter = True
            self.completed_at = timezone.now()
        else:
            backoff_seconds = 60 * (2 ** self.retry_count)
            self.next_retry_at = timezone.now() + timedelta(seconds=backoff_seconds)
        self.save()

        IngestionStepLog.objects.create(
            job=self,
            step=failed_step,
            status=StepStatus.FAILED,
            completed_at=timezone.now(),
            error_code=error_code,
            error_message=error_message,
            actor=actor,
        )
        emit_event(
            "ingestion.job.failed",
            {
                "job_id": str(self.id),
                "step": failed_step,
                "error_code": error_code,
                "error_message": error_message,
                "retry_count": self.retry_count,
            },
        )
        if self.is_dead_letter:
            emit_event(
                "ingestion.job.dead_letter",
                {"job_id": str(self.id), "step": failed_step, "error_code": error_code, "total_retries": self.retry_count},
            )

    @transaction.atomic
    def retry(self, actor=None):
        if self.state != IngestionState.FAILED:
            raise IngestionJobNotRetryableError("Only failed jobs are retryable.")
        if self.is_dead_letter:
            raise IngestionJobNotRetryableError("Dead-letter jobs are not retryable.")
        if self.retry_count >= self.max_retries:
            raise MaxRetriesExceededError("Maximum retry count reached.")

        self.retry_count += 1
        target_step = self.failed_step or IngestionState.VALIDATING
        self.last_error_code = None
        self.last_error_message = None
        self.next_retry_at = None
        self.state = IngestionState.RETRYING
        self.save()
        IngestionStepLog.objects.create(job=self, step=target_step, status=StepStatus.RETRYING, actor=actor)
        emit_event(
            "ingestion.job.retrying",
            {"job_id": str(self.id), "failed_step": target_step, "retry_count": self.retry_count},
        )
        self.advance_to(target_step, actor=actor)

    @transaction.atomic
    def cancel(self, reason, actor=None):
        self._check_not_terminal()
        self.state = IngestionState.CANCELLED
        self.completed_at = timezone.now()
        self.last_error_message = reason
        self.save()
        IngestionStepLog.objects.create(
            job=self,
            step=self.failed_step or self.state,
            status=StepStatus.CANCELLED,
            error_message=reason,
            actor=actor,
        )
        emit_event(
            "ingestion.job.cancelled",
            {"job_id": str(self.id), "reason": reason, "actor_id": str(actor.id) if actor else None},
        )

    @transaction.atomic
    def force_reindex(self, actor=None):
        if self.state not in [IngestionState.VERIFIED, IngestionState.CANCELLED, IngestionState.FAILED]:
            raise IngestionJobAlreadyTerminalError("Force reindex requires terminal state.")
        for chunk in DocumentChunk.objects.filter(document_version=self.document_version, state=DocumentChunk.ChunkState.ACTIVE):
            chunk.soft_delete(actor=actor)
        new_job = IngestionJob.create_for_version(
            self.document_version,
            triggered_by=actor,
            key_suffix=f"reindex-{timezone.now().timestamp()}",
        )
        emit_event(
            "ingestion.job.reindex_triggered",
            {"old_job_id": str(self.id), "new_job_id": str(new_job.id), "actor_id": str(actor.id) if actor else None},
        )
        return new_job


class IngestionStepLog(BaseEntity):
    job = models.ForeignKey(IngestionJob, on_delete=models.CASCADE, related_name="step_logs")
    step = models.CharField(max_length=20, choices=IngestionState.choices)
    status = models.CharField(max_length=20, choices=StepStatus.choices)
    started_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    duration_ms = models.PositiveIntegerField(null=True, blank=True)
    error_code = models.CharField(max_length=80, null=True, blank=True)
    error_message = models.TextField(null=True, blank=True)
    metadata = models.JSONField(null=True, blank=True)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)

    class Meta:
        indexes = [
            models.Index(fields=["job", "step"]),
            models.Index(fields=["job", "started_at"]),
            models.Index(fields=["step", "status"]),
        ]

    def save(self, *args, **kwargs):
        if self.completed_at and self.started_at and not self.duration_ms:
            self.duration_ms = int((self.completed_at - self.started_at).total_seconds() * 1000)
        super().save(*args, **kwargs)


class IngestionPipelineConfig(BaseEntity):
    company = models.OneToOneField(
        "companies.Company",
        verbose_name=_("Company"),
        on_delete=models.CASCADE,
        related_name="ingestion_pipeline_config",
    )
    ocr_engine = models.CharField(verbose_name=_("OCR Engine"), max_length=50, default="tesseract")
    ocr_languages = models.JSONField(default=list)
    max_file_size_mb = models.PositiveIntegerField(default=100)
    allowed_mime_types = models.JSONField(default=list)
    chunk_strategy = models.CharField(verbose_name=_("Chunk Strategy"), max_length=30, default="recursive_text")
    chunk_size_tokens = models.PositiveIntegerField(default=512)
    chunk_overlap_tokens = models.PositiveIntegerField(default=50)
    embedding_model = models.CharField(verbose_name=_("Embedding Model"), max_length=80, default="text-embedding-3-small")
    embedding_dimensions = models.PositiveIntegerField(default=1536)
    target_vector_store = models.CharField(max_length=50, default="azure_ai_search")
    target_vector_index = models.CharField(max_length=120, default="default-index")
    max_retries = models.PositiveSmallIntegerField(verbose_name=_("Max Retries"), default=3)
    retry_backoff_base_seconds = models.PositiveIntegerField(default=60)
    security_scan_enabled = models.BooleanField(default=True)
    auto_ingest_on_upload = models.BooleanField(verbose_name=_("Auto Ingest On Upload"), default=True)

    class Meta:
        verbose_name = _("Ingestion Pipeline Config")
        verbose_name_plural = _("Ingestion Pipeline Configs")

    @classmethod
    def get_or_create_default(cls, company):
        return cls.objects.get_or_create(
            company=company,
            defaults={
                "ocr_languages": ["ar", "en"],
                "allowed_mime_types": ["application/pdf", "text/plain", "application/vnd.openxmlformats-officedocument.wordprocessingml.document"],
                "target_vector_index": f"{company.code.lower()}-default",
            },
        )[0]

    def update_config(self, actor=None, **kwargs):
        changed = []
        for key, value in kwargs.items():
            if hasattr(self, key):
                setattr(self, key, value)
                changed.append(key)
        self.save()
        emit_event(
            "ingestion.pipeline.config_updated",
            {"company_id": str(self.company_id), "changed_fields": changed, "actor_id": str(actor.id) if actor else None},
        )


class DataSource(BaseEntity):
    class Type(models.TextChoices):
        DOCUMENT = "document", _("Document")
        WHATSAPP = "whatsapp", _("WhatsApp")
        EMAIL = "email", _("Email")
        ODOO = "odoo", _("Odoo")

    class Status(models.TextChoices):
        ACTIVE = "active", _("Active")
        PAUSED = "paused", _("Paused")
        ERROR = "error", _("Error")

    class SyncMode(models.TextChoices):
        BATCH = "batch", _("Batch")
        REALTIME = "realtime", _("Near Realtime")
        HYBRID = "hybrid", _("Hybrid")

    company = models.ForeignKey("companies.Company", on_delete=models.CASCADE, related_name="data_sources")
    name = models.CharField(max_length=120)
    source_type = models.CharField(max_length=20, choices=Type.choices)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ACTIVE)
    sync_mode = models.CharField(max_length=20, choices=SyncMode.choices, default=SyncMode.HYBRID)
    credentials_ref = models.CharField(max_length=255, blank=True, default="")
    config = models.JSONField(default=dict, blank=True)
    omit_filters = models.JSONField(default=list, blank=True)
    last_synced_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = _("Data Source")
        verbose_name_plural = _("Data Sources")
        unique_together = ("company", "name", "source_type")
        indexes = [models.Index(fields=["company", "source_type", "status"])]

    def clean(self):
        self.config = validate_source_config(self.source_type, self.config)
        self.omit_filters = validate_omit_filters(self.omit_filters)
        super().clean()


class SourceSyncJob(BaseEntity):
    class Status(models.TextChoices):
        STARTED = "started", _("Started")
        COMPLETED = "completed", _("Completed")
        FAILED = "failed", _("Failed")

    source = models.ForeignKey(DataSource, on_delete=models.CASCADE, related_name="sync_jobs")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.STARTED)
    sync_cursor = models.CharField(max_length=255, blank=True, default="")
    window_start = models.DateTimeField(null=True, blank=True)
    window_end = models.DateTimeField(null=True, blank=True)
    ingested_count = models.PositiveIntegerField(default=0)
    failed_count = models.PositiveIntegerField(default=0)
    last_error = models.TextField(blank=True, default="")
    started_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = _("Source Sync Job")
        verbose_name_plural = _("Source Sync Jobs")
        indexes = [models.Index(fields=["source", "status", "started_at"])]


class SourceItem(BaseEntity):
    source = models.ForeignKey(DataSource, on_delete=models.CASCADE, related_name="items")
    company = models.ForeignKey("companies.Company", on_delete=models.CASCADE, related_name="source_items")
    project = models.ForeignKey("projects.Project", on_delete=models.SET_NULL, null=True, blank=True, related_name="source_items")
    category = models.ForeignKey("documents.Category", on_delete=models.SET_NULL, null=True, blank=True, related_name="source_items")
    external_id = models.CharField(max_length=255)
    content_type = models.CharField(max_length=100, blank=True, default="")
    content_text = models.TextField(blank=True, default="")
    content_metadata = models.JSONField(default=dict, blank=True)
    checksum = models.CharField(max_length=128, blank=True, default="")
    version_key = models.CharField(max_length=255, blank=True, default="")
    ingested_at = models.DateTimeField(default=timezone.now)
    is_latest = models.BooleanField(default=True)

    class Meta:
        verbose_name = _("Source Item")
        verbose_name_plural = _("Source Items")
        unique_together = ("source", "external_id", "version_key")
        indexes = [models.Index(fields=["source", "external_id"]), models.Index(fields=["company", "project"])]


class SecretVaultEntry(BaseEntity):
    provider = models.CharField(max_length=30, default="internal")
    company = models.ForeignKey("companies.Company", on_delete=models.CASCADE, related_name="vault_entries")
    secret_type = models.CharField(max_length=50, default="source_credentials")
    key_version = models.PositiveIntegerField(default=1)
    nonce = models.CharField(max_length=128)
    ciphertext = models.TextField()
    metadata = models.JSONField(default=dict, blank=True)
    rotated_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)

    class Meta:
        verbose_name = _("Secret Vault Entry")
        verbose_name_plural = _("Secret Vault Entries")
        indexes = [models.Index(fields=["company", "provider", "created_at"])]
