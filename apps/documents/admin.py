from django.contrib import admin
from apps.documents.models import Category, Document, DocumentChunk, DocumentVersion, Tag


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "is_active")
    search_fields = ("name",)


@admin.register(Tag)
class TagAdmin(admin.ModelAdmin):
    list_display = ("name",)
    search_fields = ("name",)


@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    list_display = ("title", "project", "company", "state", "updated_at")
    list_filter = ("state", "project", "company")
    search_fields = ("title",)


@admin.register(DocumentVersion)
class DocumentVersionAdmin(admin.ModelAdmin):
    list_display = ("document", "version_number", "file_hash", "uploaded_at", "ocr_status", "chunk_status", "embedding_status")
    list_filter = ("ocr_status", "chunk_status", "embedding_status")


@admin.register(DocumentChunk)
class DocumentChunkAdmin(admin.ModelAdmin):
    list_display = ("document", "document_version", "chunk_index", "state", "embedding_status", "is_current")
    list_filter = ("state", "embedding_status", "is_current")
