import uuid
from django.conf import settings
from django.contrib.postgres.indexes import GinIndex
from django.contrib.postgres.search import SearchVectorField
from django.db import models, transaction
from django.db.models import Max
from django.utils.translation import gettext_lazy as _


class BaseEntity(models.Model):
    """Base entity with UUID PK and timestamps."""

    id = models.UUIDField(
        _("ID"),
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
        unique=True,
    )
    created_at = models.DateTimeField(_("Created At"), auto_now_add=True)
    updated_at = models.DateTimeField(_("Updated At"), auto_now=True)

    class Meta:
        abstract = True


class Category(BaseEntity):
    """Global taxonomy category (deletable)."""

    name = models.CharField(_("Category Name"), max_length=150, unique=True)
    description = models.TextField(_("Description"), max_length=255, blank=True)
    is_active = models.BooleanField(_("Is Active"), default=True)

    class Meta:
        ordering = ["name"]
        indexes = [models.Index(fields=["name"]), models.Index(fields=["is_active"]) ]

    def __str__(self) -> str:
        return self.name


class Tag(BaseEntity):
    """Free-form tagging separate from Category."""

    name = models.CharField(_("Tag"), max_length=100, unique=True)

    class Meta:
        ordering = ["name"]
        indexes = [models.Index(fields=["name"]) ]

    def __str__(self) -> str:
        return self.name


class Document(BaseEntity):
    """Aggregate root representing a logical knowledge asset."""

    class State(models.TextChoices):
        DRAFT = "draft", _("Draft")
        ACTIVE = "active", _("Active")
        ARCHIVED = "archived", _("Archived")
        DEPRECATED = "deprecated", _("Deprecated")

    # Multi-company boundary. NOTE: This assumes you will create apps/companies with a Company model.
    # If your Project model already has a `company` FK, we denormalize here for fast filtering.
    company = models.ForeignKey(
        "companies.Company",
        on_delete=models.PROTECT,
        related_name="documents",
        editable=False,
    )

    project = models.ForeignKey(
        "projects.Project",
        on_delete=models.PROTECT,
        related_name="documents",
    )

    title = models.CharField(_("Document Title"), max_length=255)

    categories = models.ManyToManyField(Category, blank=True, related_name="documents")
    tags = models.ManyToManyField(Tag, blank=True, related_name="documents")

    current_version = models.ForeignKey(
        "documents.DocumentVersion",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )

    state = models.CharField(
        _("State"),
        max_length=20,
        choices=State.choices,
        default=State.DRAFT,
    )

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_documents",
    )

    class Meta:
        constraints = [
            # You confirmed: unique per project
            models.UniqueConstraint(
                fields=["project", "title"],
                name="uniq_document_title_per_project",
            ),
        ]
        indexes = [
            models.Index(fields=["company"]),
            models.Index(fields=["project"]),
            models.Index(fields=["state"]),
            models.Index(fields=["created_at"]),
            models.Index(fields=["updated_at"]),
        ]

    def save(self, *args, **kwargs):
        # Enforce denormalized company from project
        if self.project_id and not self.company_id:
            self.company = self.project.company
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.title} ({self.project})"

    # -----------------
    # Domain methods
    # -----------------

    @transaction.atomic
    def add_version(self, *, file_data: dict, uploaded_by=None):
        """Create a new immutable version and advance current_version.

        file_data keys expected:
          - original_file_name
          - file_path (MinIO object key)
          - file_size
          - file_hash (sha256 hex)
          - mime_type
          - source_type (optional)
          - source_ref (optional)
        """
        # Lock the document row for sequential versioning under concurrency
        doc = Document.objects.select_for_update().get(pk=self.pk)

        # Duplicate detection: per project (DB-level constraint on DocumentVersion will also protect)
        if DocumentVersion.objects.filter(project_id=doc.project_id, file_hash=file_data["file_hash"]).exists():
            raise ValueError("Duplicate document content detected for this project (file_hash already exists).")

        last_version = (
            doc.versions.aggregate(m=Max("version_number")).get("m")
            or 0
        )
        new_version_number = last_version + 1

        version = DocumentVersion.objects.create(
            document=doc,
            company=doc.company,
            project=doc.project,
            version_number=new_version_number,
            original_file_name=file_data["original_file_name"],
            file_path=file_data["file_path"],
            file_size=file_data["file_size"],
            file_hash=file_data["file_hash"],
            mime_type=file_data["mime_type"],
            source_type=file_data.get("source_type", DocumentVersion.SourceType.MANUAL_UPLOAD),
            source_ref=file_data.get("source_ref", ""),
            uploaded_by=uploaded_by,
        )

        doc.current_version = version
        # When a first version is added, document should be ACTIVE unless you prefer DRAFT workflow.
        if doc.state == Document.State.DRAFT:
            doc.state = Document.State.ACTIVE
        doc.save(update_fields=["current_version", "state", "updated_at"])
        return version

    @transaction.atomic
    def revert_to(self, *, version_id: uuid.UUID, requested_by=None):
        """Revert by cloning a historical version into a NEW version."""
        doc = Document.objects.select_for_update().get(pk=self.pk)
        target = doc.versions.get(pk=version_id)
        file_data = {
            "original_file_name": target.original_file_name,
            "file_path": target.file_path,
            "file_size": target.file_size,
            "file_hash": target.file_hash,
            "mime_type": target.mime_type,
            "source_type": DocumentVersion.SourceType.REVERT,
            "source_ref": str(target.pk),
        }
        return doc.add_version(file_data=file_data, uploaded_by=requested_by)

    def archive(self):
        if self.state == Document.State.ARCHIVED:
            return
        self.state = Document.State.ARCHIVED
        self.save(update_fields=["state", "updated_at"])

    def activate(self):
        if self.state == Document.State.ACTIVE:
            return
        self.state = Document.State.ACTIVE
        self.save(update_fields=["state", "updated_at"])

    def deprecate(self):
        if self.state == Document.State.DEPRECATED:
            return
        self.state = Document.State.DEPRECATED
        self.save(update_fields=["state", "updated_at"])


class DocumentVersion(BaseEntity):
    """Immutable file snapshot + processing/search metadata. Versions are searchable."""

    class ProcessingStatus(models.TextChoices):
        PENDING = "pending", _("Pending")
        PROCESSING = "processing", _("Processing")
        COMPLETED = "completed", _("Completed")
        FAILED = "failed", _("Failed")

    class SourceType(models.TextChoices):
        MANUAL_UPLOAD = "manual_upload", _("Manual upload")
        EMAIL = "email", _("Email")
        WHATSAPP = "whatsapp", _("WhatsApp")
        ODOO = "odoo", _("Odoo")
        EXTERNAL = "external", _("External")
        REVERT = "revert", _("Revert")

    company = models.ForeignKey(
        "companies.Company",
        on_delete=models.PROTECT,
        related_name="document_versions",
        editable=False,
    )

    project = models.ForeignKey(
        "projects.Project",
        on_delete=models.PROTECT,
        related_name="document_versions",
        editable=False,
    )

    document = models.ForeignKey(
        Document,
        on_delete=models.CASCADE,
        related_name="versions",
    )

    version_number = models.PositiveBigIntegerField(_("Version Number"))

    original_file_name = models.CharField(_("Original File Name"), max_length=500)
    file_path = models.CharField(_("Object Key"), max_length=1000)
    file_size = models.BigIntegerField(_("File Size"))
    file_hash = models.CharField(_("SHA256"), max_length=64)
    mime_type = models.CharField(_("MIME Type"), max_length=100)

    # Provenance
    source_type = models.CharField(
        _("Source Type"),
        max_length=30,
        choices=SourceType.choices,
        default=SourceType.MANUAL_UPLOAD,
    )
    source_ref = models.CharField(_("Source Reference"), max_length=255, blank=True)

    # Processing statuses (ingestion app will update these)
    ocr_status = models.CharField(
        _("OCR Status"),
        max_length=20,
        choices=ProcessingStatus.choices,
        default=ProcessingStatus.PENDING,
    )
    chunk_status = models.CharField(
        _("Chunking Status"),
        max_length=20,
        choices=ProcessingStatus.choices,
        default=ProcessingStatus.PENDING,
    )
    embedding_status = models.CharField(
        _("Embedding Status"),
        max_length=20,
        choices=ProcessingStatus.choices,
        default=ProcessingStatus.PENDING,
    )

    # Search/indexing (Arabic prioritized, multilingual supported)
    language = models.CharField(_("Language"), max_length=10, default="ar")
    extracted_text = models.TextField(_("Extracted Text"), blank=True)

    search_vector_ar = SearchVectorField(null=True)
    search_vector_en = SearchVectorField(null=True)

    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="uploaded_versions",
    )
    uploaded_at = models.DateTimeField(_("Uploaded At"), auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["document", "version_number"],
                name="uniq_version_per_document",
            ),
            # You confirmed: duplicate detection per project
            models.UniqueConstraint(
                fields=["project", "file_hash"],
                name="uniq_file_hash_per_project",
            ),
        ]
        indexes = [
            models.Index(fields=["company"]),
            models.Index(fields=["project"]),
            models.Index(fields=["uploaded_at"]),
            models.Index(fields=["file_hash"]),
            models.Index(fields=["ocr_status"]),
            models.Index(fields=["chunk_status"]),
            models.Index(fields=["embedding_status"]),
            GinIndex(fields=["search_vector_ar"], name="dv_search_ar_gin"),
            GinIndex(fields=["search_vector_en"], name="dv_search_en_gin"),
        ]

    def __str__(self) -> str:
        return f"{self.document.title} - v{self.version_number}"

    def save(self, *args, **kwargs):
        # Enforce denormalized company/project from document
        if self.document_id:
            if not self.project_id:
                self.project = self.document.project
            if not self.company_id:
                self.company = self.document.company
        super().save(*args, **kwargs)

    # Status helpers (enterprise-style, explicit)
    def mark_ocr_processing(self):
        self.ocr_status = self.ProcessingStatus.PROCESSING
        self.save(update_fields=["ocr_status", "updated_at"])

    def mark_ocr_completed(self):
        self.ocr_status = self.ProcessingStatus.COMPLETED
        self.save(update_fields=["ocr_status", "updated_at"])

    def mark_ocr_failed(self):
        self.ocr_status = self.ProcessingStatus.FAILED
        self.save(update_fields=["ocr_status", "updated_at"])

    def mark_chunk_processing(self):
        self.chunk_status = self.ProcessingStatus.PROCESSING
        self.save(update_fields=["chunk_status", "updated_at"])

    def mark_chunk_completed(self):
        self.chunk_status = self.ProcessingStatus.COMPLETED
        self.save(update_fields=["chunk_status", "updated_at"])

    def mark_chunk_failed(self):
        self.chunk_status = self.ProcessingStatus.FAILED
        self.save(update_fields=["chunk_status", "updated_at"])

    def mark_embedding_processing(self):
        self.embedding_status = self.ProcessingStatus.PROCESSING
        self.save(update_fields=["embedding_status", "updated_at"])

    def mark_embedding_completed(self):
        self.embedding_status = self.ProcessingStatus.COMPLETED
        self.save(update_fields=["embedding_status", "updated_at"])

    def mark_embedding_failed(self):
        self.embedding_status = self.ProcessingStatus.FAILED
        self.save(update_fields=["embedding_status", "updated_at"])
