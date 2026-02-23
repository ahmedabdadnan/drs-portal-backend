import uuid
from django.conf import settings
from django.contrib.postgres.indexes import GinIndex
from django.contrib.postgres.search import SearchVectorField
from django.db import models, transaction
from django.db.models import Max
from django.utils.translation import gettext_lazy as _
from django.utils import timezone
from apps.documents.utils import ProcessingError



# =========================================================
# Base Entity
# =========================================================

class BaseEntity(models.Model):
    """Base entity with UUID PK and timestamps."""

    id = models.UUIDField(
        _("ID"),
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
        unique=True,
    )
    created_at = models.DateTimeField(
        _("Created At"),
        auto_now_add=True
    )
    updated_at = models.DateTimeField(
        _("Updated At"),
        auto_now=True
    )

    class Meta:
        abstract = True


# =========================================================
# Category
# =========================================================

class Category(BaseEntity):
    """Global taxonomy category (deletable)."""

    name = models.CharField(
        _("Category Name"),
        max_length=150,
        unique=True
    )
    description = models.TextField(
        _("Description"),
        max_length=255,
        blank=True
    )
    is_active = models.BooleanField(
        _("Is Active"),
        default=True
    )

    class Meta:
        ordering = ["name"]
        indexes = [models.Index(fields=["name"]), models.Index(fields=["is_active"]) ]

    def __str__(self) -> str:
        return self.name


# =========================================================
# Tag Entity
# =========================================================
class Tag(BaseEntity):
    """Free-form tagging separate from Category."""

    name = models.CharField(
        _("Tag"),
        max_length=100,
        unique=True
    )

    class Meta:
        ordering = ["name"]
        indexes = [models.Index(fields=["name"]) ]

    def __str__(self) -> str:
        return self.name


# =========================================================
# Document Entity
# =========================================================

class Document(BaseEntity):
    """Aggregate root representing a logical knowledge asset."""

    # -----------------------
    # Enums
    # -----------------------

    class State(models.TextChoices):
        DRAFT = "draft", _("Draft")
        ACTIVE = "active", _("Active")
        ARCHIVED = "archived", _("Archived")
        DEPRECATED = "deprecated", _("Deprecated")


   # - Identity
   # -----------------------

    company = models.ForeignKey(
        "companies.Company",
        on_delete=models.PROTECT,
        related_name="documents",
        editable=False,
        blank=True,
    )
    project = models.ForeignKey(
        "projects.Project",
        on_delete=models.PROTECT,
        related_name="documents",
    )
    title = models.CharField(
        _("Document Title"),
        max_length=255
    )
    categories = models.ManyToManyField(
        Category,
        blank=True,
        related_name="documents"
    )
    tags = models.ManyToManyField(
        Tag,
        blank=True,
        related_name="documents"
    )
    current_version = models.ForeignKey(
        "documents.DocumentVersion",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )

    # - Life cycle & Security
    # -----------------------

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
        if self.project_id and not self.company_id: # type: ignore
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
        if DocumentVersion.objects.filter(project_id=doc.project_id, file_hash=file_data["file_hash"]).exists(): # type: ignore
            raise ValueError("Duplicate document content detected for this project (file_hash already exists).")

        last_version = (
            doc.versions.aggregate(m=Max("version_number")).get("m") # type: ignore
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
        target = doc.versions.get(pk=version_id) # type: ignore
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

# =========================================================
# Document Version
# =========================================================

class DocumentVersion(BaseEntity):
    """Immutable file snapshot + processing/search metadata. Versions are searchable."""

    # -----------------------
    # Enums
    # -----------------------

    class ProcessingStatus(models.TextChoices):
        PENDING = "pending", _("Pending")
        PROCESSING = "processing", _("Processing")
        COMPLETED = "completed", _("Completed")
        FAILED = "failed", _("Failed")
        NOT_REQUIRED = "not_required", _("Not Required")
        SKIPPED = "skipped", _("Skipped")

    class SourceType(models.TextChoices):
        MANUAL_UPLOAD = "manual_upload", _("Manual upload")
        EMAIL = "email", _("Email")
        WHATSAPP = "whatsapp", _("WhatsApp")
        ODOO = "odoo", _("Odoo")
        EXTERNAL = "external", _("External")
        REVERT = "revert", _("Revert")

    # - Identity
    # -----------------------

    company = models.ForeignKey(
        "companies.Company",
        on_delete=models.PROTECT,
        related_name="document_versions",
        editable=False,
        blank=True,
    )
    project = models.ForeignKey(
        "projects.Project",
        on_delete=models.PROTECT,
        related_name="document_versions",
        editable=False,
        blank=True,
    )
    document = models.ForeignKey(
        Document,
        on_delete=models.CASCADE,
        related_name="versions",
    )
    version_number = models.PositiveBigIntegerField(
        _("Version Number")
    )

    # - Document Metadata
    # -----------------------

    original_file_name = models.CharField(
        _("Original File Name"),
        max_length=500
    )
    file_path = models.CharField(
        _("Object Key"),
        max_length=1000
    )
    file_size = models.BigIntegerField(
        _("File Size")
    )
    file_hash = models.CharField(
        _("SHA256"),
        max_length=64
    )
    mime_type = models.CharField(
        _("MIME Type"),
        max_length=100
    )

    # - Provenance
    # -----------------------

    source_type = models.CharField(
        _("Source Type"),
        max_length=30,
        choices=SourceType.choices,
        default=SourceType.MANUAL_UPLOAD,
    )
    source_ref = models.CharField(
        _("Source Reference"),
        max_length=255,
        blank=True
    )

    # - Processing statuses (ingestion app will update these)
    # --------------------------------------------------------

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

    # - Processing Timestamps
    # -----------------------

    ocr_started_at = models.DateTimeField(
        _("OCR Started At"),
        blank=True,
        null=True,
    )
    ocr_failed_at = models.DateTimeField(
        _("OCR Failed At"),
        blank=True,
        null=True,
    )
    ocr_completed_at = models.DateTimeField(
        _("OCR Completed At"),
        blank=True,
        null=True,
    )
    chunk_started_at = models.DateTimeField(
        _("Chunk Started At"),
        blank=True,
        null=True,
    )
    chunk_failed_at = models.DateTimeField(
        _("Chunk Failed At"),
        blank=True,
        null=True,
    )
    chunk_completed_at = models.DateTimeField(
        _("Chunk Completed At"),
        blank=True,
        null=True,
    )
    embedding_started_at = models.DateTimeField(
        _("Embedding Started At"),
        blank=True,
        null=True,
    )
    embedding_failed_at = models.DateTimeField(
        _("Embedding Failed At"),
        blank=True,
        null=True,
    )
    embedding_completed_at = models.DateTimeField(
        _("Embedding Completed At"),
        blank=True,
        null=True,
    )

    # - Error telemetry (per step)
    # ----------------------------

    ocr_error_code = models.CharField(
        _("OCR Error Code"),
        max_length=80,
        blank=True,
        null=True,
    )
    ocr_error_message = models.TextField(
        _("OCR Error Message"),
        blank=True,
        null=True,
    )
    chunk_error_code = models.CharField(
        _("Chunk Error Code"),
        max_length=80,
        blank=True,
        null=True,
    )
    chunk_error_message = models.TextField(
        _("Chunk Error Message"),
        blank=True,
        null=True,
    )
    embedding_error_code = models.CharField(
        _("Embedding Error Code"),
        max_length=80,
        blank=True,
        null=True,
    )
    embedding_error_message = models.TextField(
        _("Embedding Error Message"),
        blank=True,
        null=True,
    )

    # - Search/indexing (Arabic prioritized, multilingual supported)
    # --------------------------------------------------------------

    language = models.CharField(
        _("Language"),
        max_length=10,
        default="ar"
    )
    extracted_text = models.TextField(
        _("Extracted Text"),
        blank=True
    )
    search_vector_ar = SearchVectorField(null=True)
    search_vector_en = SearchVectorField(null=True)

    # - Security
    # -----------------------

    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="uploaded_versions",
    )
    uploaded_at = models.DateTimeField(
        _("Uploaded At"),
        auto_now_add=True
    )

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
        if self.document_id: # type: ignore
            if not self.project_id: # type: ignore
                self.project = self.document.project
            if not self.company_id: # type: ignore
                self.company = self.document.company
        super().save(*args, **kwargs)

    # -----------------------
    # Domain Methods
    # -----------------------

    @transaction.atomic
    def mark_ocr_processing(self):
        if self.ocr_status == self.ProcessingStatus.SKIPPED \
        or self.ocr_status == self.ProcessingStatus.NOT_REQUIRED:
            raise ValueError("Document is skipped or ocr not required")
        self.ocr_status = self.ProcessingStatus.PROCESSING
        self.ocr_started_at = timezone.now()
        self.ocr_error_code = self.ocr_error_message = None
        self.save(
            update_fields=["ocr_status", "updated_at",
                           "ocr_error_code", "ocr_error_message"]
        )

    @transaction.atomic
    def mark_ocr_completed(self):
        if self.ocr_status == self.ProcessingStatus.SKIPPED \
        or self.ocr_status == self.ProcessingStatus.NOT_REQUIRED:
            raise ValueError("Document is skipped or ocr not required")
        self.ocr_status = self.ProcessingStatus.COMPLETED
        self.ocr_completed_at = timezone.now()
        self.ocr_error_code = self.ocr_error_message = None
        self.save(
            update_fields=["ocr_status", "updated_at",
                           "ocr_error_code", "ocr_error_message"]
        )

    transaction.atomic
    def mark_ocr_failed(self, error: ProcessingError):
        self.ocr_status = self.ProcessingStatus.FAILED
        self.ocr_error_code = error.code
        self.ocr_error_message = error.message
        self.ocr_failed_at = timezone.now()
        self.save(
            update_fields=["ocr_status", "updated_at",
                           "ocr_error_code", "ocr_error_message",
                           "ocr_failed_at"]
        )

    @transaction.atomic
    def mark_chunk_processing(self):
        if self.chunk_status == self.ProcessingStatus.SKIPPED \
        or self.chunk_status == self.ProcessingStatus.NOT_REQUIRED:
            raise ValueError("Document is skipped or chunk not required")
        self.chunk_status = self.ProcessingStatus.PROCESSING
        self.chunk_error_code = self.chunk_error_message = None
        self.save(
            update_fields=["chunk_status", "updated_at",
                           "chunk_error_code", "chunk_error_message"]
        )

    @transaction.atomic
    def mark_chunk_completed(self):
        if self.chunk_status == self.ProcessingStatus.SKIPPED \
        or self.chunk_status == self.ProcessingStatus.NOT_REQUIRED:
            raise ValueError("Document is skipped or chunk not required")
        self.chunk_status = self.ProcessingStatus.COMPLETED
        self.chunk_error_code = self.chunk_error_message = None
        self.chunk_completed_at = timezone.now()
        self.save(
            update_fields=["chunk_status", "updated_at",
                           "chunk_error_code", "chunk_error_message"]
        )

    @transaction.atomic
    def mark_chunk_failed(self, error:ProcessingError):
        self.chunk_status = self.ProcessingStatus.FAILED
        self.chunk_error_code = error.code
        self.chunk_error_message = error.message
        self.chunk_failed_at = timezone.now()
        self.save(
            update_fields=["chunk_status", "updated_at",
                           "chunk_error_code", "chunk_error_message",
                           "chunk_failed_at"]
        )

    @transaction.atomic
    def mark_embedding_processing(self):
        if self.embedding_status == self.ProcessingStatus.SKIPPED \
        or self.embedding_status == self.ProcessingStatus.NOT_REQUIRED:
            raise ValueError("Document is skipped or embedding not required")
        self.embedding_status = self.ProcessingStatus.PROCESSING
        self.embedding_error_code = self.embedding_error_message = None
        self.save(
            update_fields=["embedding_status", "updated_at",
                          "embedding_error_code", "embedding_error_message"]
        )

    @transaction.atomic
    def mark_embedding_completed(self):
        if self.embedding_status == self.ProcessingStatus.SKIPPED \
        or self.embedding_status == self.ProcessingStatus.NOT_REQUIRED:
            raise ValueError("Document is skipped or embedding not required")
        self.embedding_status = self.ProcessingStatus.COMPLETED
        self.embedding_completed_at = timezone.now()
        self.embedding_error_code = self.embedding_error_message = None
        self.save(
            update_fields=["embedding_status", "updated_at",
                            "embedding_error_code", "embedding_error_message"]
        )

    @transaction.atomic
    def mark_embedding_failed(self, error:ProcessingError):
        self.embedding_status = self.ProcessingStatus.FAILED
        self.embedding_failed_at = timezone.now()
        self.embedding_error_code = error.code
        self.embedding_error_message = error.message
        self.save(
            update_fields=["embedding_status", "updated_at",
                           "embedding_error_code", "embedding_error_message",
                           "embedding_failed_at"]
        )


# =========================================================
# DocumentChunk Entity
# =========================================================

class DocumentChunk(BaseEntity):
    """Represents a single addressable retrieval unit derived from a DocumentVersion"""

    
