from django.db import models
from apps.projects.models import Project
from django.utils.translation import gettext_lazy as _
from django.conf.global_settings import AUTH_USER_MODEL
import uuid


class BaseEntity(models.Model):
    id = models.UUIDField(
        _("ID"),
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
        unique=True,
    )
    created_at = models.DateTimeField(
        _("Created At"),
        auto_now_add=True,
        blank=False,
    )
    updated_at = models.DateTimeField(
        _("Updated At"),
        auto_now=True,
        blank=False,
    )


class Category(BaseEntity):
    id = models.UUIDField(
        _("ID"),
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
        unique=True,
    )
    name = models.CharField(
        _("Category Name"),
        max_length=150,
        blank=False,
        unique=True
    )
    description = models.TextField(
        _("Description"),
        max_length=255,
        blank=True,
    )
    is_active = models.BooleanField(
        _("Is Active"),
        default=True,
        blank=False,
    )
    created_at = models.DateTimeField(
        _("Created At"),
        auto_now_add=True,
        blank=False,
    )
    updated_at = models.DateTimeField(
        _("Updated At"),
        auto_now_add=True,
        blank=False,
    )

    class Meta:
        indexes = [models.Index(fields="name")]

    def __str__(self) -> str:
        return self.name


class Document(BaseEntity):
    title = models.CharField(
        _("Document Title"),
        max_length=255,
        blank=False,
        unique=True,
    )
    project = models.ForeignKey(
        Project,
        on_delete=models.PROTECT,
        related_name="documents"
    )
    categories = models.ManyToManyField(
        Category,
        blank=True,
        related_name="documents"
    )
    current_version = models.ForeignKey(
        'documents.DocumentVersion',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    is_active = models.BooleanField(
        _("Is Active"),
        default=True,
        blank=False,
    )
    is_archived = models.BooleanField(
        _("Is Archived"),
        default=False,
        blank=False,
    )

    class Meta:
        indexes = [
            models.Index(fields="project"),
            models.Index(fields="is_active"),
            models.Index(fields="created_at"),
        ]

    def __str__(self) -> str:
        return f"{self.title} ({self.project.name})"


class DocumentVersion(BaseEntity):
    class OCRStatus(models.TextChoices):
        PENDING = "pending"
        PROCESSING = "processing"
        COMPLETED = "completed"
        FAILED = "failed"

    class ChunkStatus(models.TextChoices):
        PENDING = "pending"
        PROCESSING = "processing"
        COMPLETED = "completed"
        FAILED = "failed"

    document = models.ForeignKey(
        Document,
        on_delete=models.CASCADE,
        related_name="versions"
    )
    version_number = models.PositiveBigIntegerField(
        _("Version Number")
    )
    original_file_name = models.CharField(
        _("Original File Name"),
        max_length=500,
        blank=False,
    )
    file_path = models.CharField(
        _("File Path"),
        max_length=1000,
        blank=False,
    )
    file_size = models.BigIntegerField(
        _("File Size")
    )
    file_hash = models.CharField(
        _("File Hash"),
        max_length=64,
    )
    mime_type = models.CharField(
        _("Mime Type"),
        max_length=100,
    )
    chunk_status = models.CharField(
        _("Chunk Status"),
        max_length=20,
        choices=ChunkStatus,
        default=ChunkStatus.PENDING,
    )
    ocr_status = models.CharField(
        max_length=20,
        choices=OCRStatus,
        default=OCRStatus.PENDING,
    )
    uploaded_by = models.ForeignKey(
        AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null = True,
        related_name="uploaded_versions"
    )
    uploaded_at = models.DateTimeField(
        _("Uploaded At "),
        auto_now_add=True
    )

    class Meta:
        unique_together = ("document", "version_number")
        indexes = [
            models.Index(fields="file_hash"),
            models.Index(fields="ocr_status"),
            models.Index(fields="chunk_status"),
            models.Index(fields="uploaded_at"),
        ]
    def __str__(self) -> str:
        return f"{self.document.title} - v{self.version_number}"
