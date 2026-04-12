import uuid
import hashlib
from django.conf import settings
from django.contrib.postgres.indexes import GinIndex
from django.contrib.postgres.search import SearchVectorField
from django.db import models, transaction
from django.db.models import F, Q
from django.db.models import Max
from django.core.exceptions import ValidationError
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
        verbose_name = _("Category")
        verbose_name_plural = _("Categories")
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
        verbose_name = _("Tag")
        verbose_name_plural = _("Tags")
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
        verbose_name=_("Company"),
        editable=False,
        blank=True,
        null=True,
    )
    project = models.ForeignKey(
        "projects.Project",
        on_delete=models.PROTECT,
        related_name="documents",
        verbose_name=_("Project"),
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
        verbose_name = _("Document")
        verbose_name_plural = _("Documents")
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
        if self.project_id and not self.company_id:
            self.company = self.project.company
            if self.company_id != self.project.company_id:
                raise ValueError("company must be the same")
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.title} ({self.project})"

    # -----------------
    # Domain methods
    # -----------------

    @transaction.atomic
    def add_version(self, *, file_data: dict, uploaded_by=None, allow_duplicate_hash: bool = False):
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
        if (
            not allow_duplicate_hash
            and DocumentVersion.objects.filter(
                project_id=doc.project_id,
                file_hash=file_data["file_hash"],
            ).exists()
        ):  # type: ignore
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
        return doc.add_version(
            file_data=file_data,
            uploaded_by=requested_by,
            allow_duplicate_hash=True,
        )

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
        verbose_name=_("Company"),
        editable=False,
        blank=True,
    )
    project = models.ForeignKey(
        "projects.Project",
        on_delete=models.PROTECT,
        related_name="document_versions",
        verbose_name=_("Project"),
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
        verbose_name = _("Document Version")
        verbose_name_plural = _("Document Versions")
        constraints = [
            models.UniqueConstraint(
                fields=["document", "version_number"],
                name="uniq_version_per_document",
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

    # -----------------------
    # Domain Methods
    # -----------------------

    @transaction.atomic
    def mark_ocr_processing(self):
        if self.ocr_status in {
            self.ProcessingStatus.SKIPPED,
            self.ProcessingStatus.NOT_REQUIRED
        }:
            raise ValueError("Document is skipped or chunk not required")
        self.ocr_status = self.ProcessingStatus.PROCESSING
        self.ocr_started_at = timezone.now()
        self.ocr_error_code = self.ocr_error_message = None
        self.save(
            update_fields=["ocr_status", "updated_at",
                           "ocr_error_code", "ocr_error_message",
                           "ocr_started_at"]
        )

    @transaction.atomic
    def mark_ocr_completed(self):
        if self.ocr_status in {
            self.ProcessingStatus.SKIPPED,
            self.ProcessingStatus.NOT_REQUIRED
        }:
            raise ValueError("Document is skipped or chunk not required")
        self.ocr_status = self.ProcessingStatus.COMPLETED
        self.ocr_completed_at = timezone.now()
        self.ocr_error_code = self.ocr_error_message = None
        self.save(
            update_fields=["ocr_status", "updated_at",
                           "ocr_error_code", "ocr_error_message",
                           "ocr_completed_at"]
        )

    @transaction.atomic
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
        if self.chunk_status in {
            self.ProcessingStatus.SKIPPED,
            self.ProcessingStatus.NOT_REQUIRED
        }:
            raise ValueError("Document is skipped or chunk not required")
        self.chunk_status = self.ProcessingStatus.PROCESSING
        self.chunk_started_at = timezone.now()
        self.chunk_error_code = self.chunk_error_message = None
        self.save(
            update_fields=["chunk_status", "updated_at",
                           "chunk_error_code", "chunk_error_message",
                           "chunk_started_at"]
        )

    @transaction.atomic
    def mark_chunk_completed(self):
        if self.chunk_status in {
            self.ProcessingStatus.SKIPPED,
            self.ProcessingStatus.NOT_REQUIRED
        }:
            raise ValueError("Document is skipped or chunk not required")
        self.chunk_status = self.ProcessingStatus.COMPLETED
        self.chunk_error_code = self.chunk_error_message = None
        self.chunk_completed_at = timezone.now()
        self.save(
            update_fields=["chunk_status", "updated_at",
                           "chunk_error_code", "chunk_error_message",
                           "chunk_completed_at"]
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
        if self.embedding_status in {
            self.ProcessingStatus.SKIPPED,
            self.ProcessingStatus.NOT_REQUIRED
        }:
            raise ValueError("Document is skipped or chunk not required")
        self.embedding_status = self.ProcessingStatus.PROCESSING
        self.embedding_started_at = timezone.now()
        self.embedding_error_code = self.embedding_error_message = None
        self.save(
            update_fields=["embedding_status", "updated_at",
                          "embedding_error_code", "embedding_error_message",
                          "embedding_started_at"]
        )

    @transaction.atomic
    def mark_embedding_completed(self):
        if self.embedding_status in {
            self.ProcessingStatus.SKIPPED,
            self.ProcessingStatus.NOT_REQUIRED
        }:
            raise ValueError("Document is skipped or chunk not required")
        self.embedding_status = self.ProcessingStatus.COMPLETED
        self.embedding_completed_at = timezone.now()
        self.embedding_error_code = self.embedding_error_message = None
        self.save(
            update_fields=["embedding_status", "updated_at",
                            "embedding_error_code", "embedding_error_message",
                            "embedding_completed_at"]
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
    """Represents a single addressable retrieval unit derived from a DocumentVersion."""

    # -----------------------
    # Enums
    # -----------------------

    class ChunkState(models.TextChoices):
        ACTIVE = "active", _("Active")
        ARCHIVED = "archived", _("Archived")
        DELETED = "deleted", _("Deleted")

    class EmbeddingStatus(models.TextChoices):
        PENDING = "pending", _("Pending")
        PROCESSING = "processing", _("Processing")
        COMPLETED = "completed", _("Completed")
        FAILED = "failed", _("Failed")
        NOT_REQUIRED = "not_required", _("Not Required")
        SKIPPED = "skipped", _("Skipped")

    # - Identity
    # -----------------------

    company = models.ForeignKey(
        "companies.Company",
        on_delete=models.PROTECT,
        related_name="document_chunks",
        verbose_name=_("Company"),
        editable=False,
        blank=True,
        null=True,
    )
    project = models.ForeignKey(
        "projects.Project",
        on_delete=models.PROTECT,
        related_name="document_chunks",
        verbose_name=_("Project"),
        editable=False,
        blank=True,
        null=True,
    )
    document = models.ForeignKey(
        Document,
        on_delete=models.PROTECT,
        related_name="chunks",
        verbose_name=_("Document"),
        editable=False,
        blank=True,
        null=True,
    )
    document_version = models.ForeignKey(
        DocumentVersion,
        on_delete=models.CASCADE,
        related_name="chunks",
        verbose_name=_("Document Version"),
    )
    chunk_index = models.PositiveIntegerField(
        _("Chunk Index"),
    )
    is_current = models.BooleanField(
        _("Is Current"),
        default=True,
    )

    # - Chunk content & structure
    # ---------------------------

    text = models.TextField(
        _("Text"),
    )
    language = models.CharField(
        _("Language"),
        max_length=10,
    )
    text_hash = models.CharField(
        _("Text Hash"),
        max_length=64,
    )
    token_count = models.PositiveIntegerField(
        _("Token Count"),
        null=True,
        blank=True,
    )
    char_start = models.IntegerField(
        _("Character Start"),
        null=True,
        blank=True,
    )
    char_end = models.IntegerField(
        _("Character End"),
        blank=True,
        null=True,
    )
    page_start = models.IntegerField(
        _("Page Start"),
        null=True,
        blank=True,
    )
    page_end = models.IntegerField(
        _("Page End"),
        blank=True,
        null=True,
    )
    section_path = models.CharField(
        _("Section Path"),
        max_length=255,
        blank=True,
        null=True,
    )
    source_locator = models.JSONField(
        _("Source Locator"),
        null=True,
        blank=True,
    )

    # - Embedding / vector sync
    # ---------------------------

    embedding_status = models.CharField(
        _("Embedding Status"),
        max_length=20,
        choices=EmbeddingStatus.choices,
        default=EmbeddingStatus.PENDING,
    )
    embedding_model = models.CharField(
        _("Embedding Model"),
        max_length=80,
        null=True,
        blank=True,
    )
    embedding_dim = models.PositiveIntegerField(
        _("Embedding Dimension"),
        null=True,
        blank=True,
    )
    vector_store = models.CharField(
        _("Vector Store"),
        max_length=50,
        null=True,
        blank=True,
    )
    vector_index = models.CharField(
        _("Vector Index"),
        max_length=120,
        null=True,
        blank=True,
    )
    vector_id = models.CharField(
        _("Vector ID"),
        max_length=255,
        null=True,
        blank=True,
    )
    last_indexed_at = models.DateTimeField(
        _("Last Indexed At"),
        null=True,
        blank=True,
    )
    index_attempts = models.PositiveIntegerField(
        _("Index Attempts"),
        default=0,
    )
    next_retry_at = models.DateTimeField(
        _("Next Retry At"),
        null=True,
        blank=True,
    )
    embedding_error_code = models.CharField(
        _("Embedding Error Code"),
        max_length=80,
        null=True,
        blank=True,
    )
    embedding_error_message = models.TextField(
        _("Embedding Error Message"),
        null=True,
        blank=True,
    )

    # - Search support
    # -----------------

    search_vector_ar = SearchVectorField(
        null=True,
        blank=True,
    )
    search_vector_en = SearchVectorField(
        null=True,
        blank=True,
    )

    # - Governance / lifecycle
    # -------------------------

    state = models.CharField(
        _("State"),
        max_length=20,
        choices=ChunkState.choices,
        default=ChunkState.ACTIVE,
    )
    deleted_at = models.DateTimeField(
        _("Deleted At"),
        null=True,
        blank=True,
    )
    deleted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="deleted_document_chunks",
        null=True,
        blank=True,
    )

    class Meta:
        verbose_name = _("Document Chunk")
        verbose_name_plural = _("Document Chunks")
        constraints = [
            models.UniqueConstraint(
                fields=["document_version", "chunk_index"],
                name="uniq_chunk_index_per_version",
            ),
            models.UniqueConstraint(
                fields=["vector_store", "vector_index", "vector_id"],
                name="uniq_chunk_vector_identity",
            ),
            models.CheckConstraint(
                condition=(
                    Q(char_start__isnull=True)
                    | Q(char_end__isnull=True)
                    | Q(char_end__gte=F("char_start"))
                ),
                name="chk_chunk_char_range",
            ),
            models.CheckConstraint(
                condition=(
                    Q(page_start__isnull=True)
                    | Q(page_end__isnull=True)
                    | Q(page_end__gte=F("page_start"))
                ),
                name="chk_chunk_page_range",
            ),
        ]
        indexes = [
            models.Index(fields=["company"]),
            models.Index(fields=["project"]),
            models.Index(fields=["document"]),
            models.Index(fields=["document_version"]),
            models.Index(fields=["embedding_status"]),
            models.Index(fields=["last_indexed_at"]),
            models.Index(fields=["next_retry_at"]),
            models.Index(fields=["text_hash"]),
            GinIndex(fields=["search_vector_ar"], name="dc_search_ar_gin"),
            GinIndex(fields=["search_vector_en"], name="dc_search_en_gin"),
        ]

    def __str__(self) -> str:
        return f"Chunk {self.chunk_index} of {self.document_version_id}"

    @staticmethod
    def normalize_text(text: str) -> str:
        return " ".join((text or "").split())

    @classmethod
    def compute_text_hash(cls, text: str) -> str:
        normalized = cls.normalize_text(text)
        return hashlib.sha256(normalized.encode("utf-8")).hexdigest()

    def clean(self):
        super().clean()
        if not self.document_version_id:
            return
        dv = self.document_version
        if self.company_id and self.company_id != dv.company_id:
            raise ValidationError("Chunk company must match document_version.company")
        if self.project_id and self.project_id != dv.project_id:
            raise ValidationError("Chunk project must match document_version.project")
        if self.document_id and self.document_id != dv.document_id:
            raise ValidationError("Chunk document must match document_version.document")

    def save(self, *args, **kwargs):
        if self.document_version_id:
            dv = self.document_version
            if not self.company_id:
                self.company = dv.company
            if not self.project_id:
                self.project = dv.project
            if not self.document_id:
                self.document = dv.document
            if not self.language:
                self.language = dv.language

        if self.text:
            self.text_hash = self.compute_text_hash(self.text)

        self.clean()
        super().save(*args, **kwargs)

    # -----------------------
    # Domain methods
    # -----------------------

    @classmethod
    @transaction.atomic
    def build_from_version(cls, document_version, chunk_payloads, actor=None):
        locked_version = (
            DocumentVersion.objects.select_for_update()
            .select_related("document")
            .get(pk=document_version.pk)
        )

        if locked_version.chunk_status not in {
            DocumentVersion.ProcessingStatus.PENDING,
            DocumentVersion.ProcessingStatus.PROCESSING,
        }:
            raise ValueError("Version chunk status must be pending or processing")

        if locked_version.document.state in {
            Document.State.ARCHIVED,
            Document.State.DEPRECATED,
        }:
            raise ValueError("Cannot build chunks for archived/deprecated document")

        cls.objects.filter(document_version=locked_version).delete()

        chunks_to_create = []
        for i, payload in enumerate(chunk_payloads):
            text = payload.get("text")
            if not text:
                raise ValueError("Chunk payload text is required")
            chunks_to_create.append(
                cls(
                    company=locked_version.company,
                    project=locked_version.project,
                    document=locked_version.document,
                    document_version=locked_version,
                    chunk_index=i,
                    is_current=payload.get("is_current", True),
                    text=text,
                    language=payload.get("language", locked_version.language),
                    text_hash=cls.compute_text_hash(text),
                    token_count=payload.get("token_count"),
                    char_start=payload.get("char_start"),
                    char_end=payload.get("char_end"),
                    page_start=payload.get("page_start"),
                    page_end=payload.get("page_end"),
                    section_path=payload.get("section_path"),
                    source_locator=payload.get("source_locator"),
                )
            )

        created = cls.objects.bulk_create(chunks_to_create)
        locked_version.chunk_status = DocumentVersion.ProcessingStatus.COMPLETED
        locked_version.chunk_completed_at = timezone.now()
        locked_version.chunk_error_code = None
        locked_version.chunk_error_message = None
        locked_version.save(
            update_fields=[
                "chunk_status",
                "chunk_completed_at",
                "chunk_error_code",
                "chunk_error_message",
                "updated_at",
            ]
        )
        return created

    @transaction.atomic
    def mark_embedding_processing(self, actor=None):
        if self.embedding_status not in {
            self.EmbeddingStatus.PENDING,
            self.EmbeddingStatus.FAILED,
            self.EmbeddingStatus.SKIPPED,
        }:
            raise ValueError("Embedding can only move to processing from pending/failed/skipped")
        self.embedding_status = self.EmbeddingStatus.PROCESSING
        self.embedding_error_code = None
        self.embedding_error_message = None
        self.index_attempts += 1
        self.save(
            update_fields=[
                "embedding_status",
                "embedding_error_code",
                "embedding_error_message",
                "index_attempts",
                "updated_at",
            ]
        )

    @transaction.atomic
    def mark_embedding_completed(self, vector_id, model, dim, indexed_at=None, actor=None):
        if self.embedding_status != self.EmbeddingStatus.PROCESSING:
            raise ValueError("Embedding completion requires processing status")
        self.embedding_status = self.EmbeddingStatus.COMPLETED
        self.vector_id = vector_id
        self.embedding_model = model
        self.embedding_dim = dim
        self.last_indexed_at = indexed_at or timezone.now()
        self.embedding_error_code = None
        self.embedding_error_message = None
        self.next_retry_at = None
        self.save(
            update_fields=[
                "embedding_status",
                "vector_id",
                "embedding_model",
                "embedding_dim",
                "last_indexed_at",
                "embedding_error_code",
                "embedding_error_message",
                "next_retry_at",
                "updated_at",
            ]
        )

    @transaction.atomic
    def mark_embedding_failed(self, error_code, error_message, retry_at=None, actor=None):
        if self.embedding_status not in {
            self.EmbeddingStatus.PROCESSING,
            self.EmbeddingStatus.PENDING,
        }:
            raise ValueError("Embedding can fail only from processing or pending")
        self.embedding_status = self.EmbeddingStatus.FAILED
        self.embedding_error_code = error_code
        self.embedding_error_message = error_message
        self.next_retry_at = retry_at
        self.save(
            update_fields=[
                "embedding_status",
                "embedding_error_code",
                "embedding_error_message",
                "next_retry_at",
                "updated_at",
            ]
        )

    @transaction.atomic
    def soft_delete(self, actor=None, reason=None):
        if self.state != self.ChunkState.ACTIVE:
            raise ValueError("Only active chunks can be deleted")
        self.state = self.ChunkState.DELETED
        self.deleted_at = timezone.now()
        self.deleted_by = actor
        self.is_current = False
        self.save(
            update_fields=["state", "deleted_at",
                           "deleted_by", "is_current",
                           "updated_at"]
        )

    @transaction.atomic
    def archive(self, actor=None):
        if self.state != self.ChunkState.ACTIVE:
            raise ValueError("Only active chunks can be archived")
        self.state = self.ChunkState.ARCHIVED
        self.is_current = False
        self.save(
            update_fields=["state", "is_current",
                                 "updated_at"]
        )
