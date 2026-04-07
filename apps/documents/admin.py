from django.contrib import admin
from unfold.admin import TabularInline
from unfold.decorators import action

from config.admin_mixins import CompanyScopedAdminMixin
from config.admin_utils import BaseProjectAdmin
from apps.documents.models import Category, Document, DocumentChunk, DocumentVersion, Tag


@admin.register(Category)
class CategoryAdmin(BaseProjectAdmin):
    list_display = ("name", "is_active")
    search_fields = ("name",)


@admin.register(Tag)
class TagAdmin(BaseProjectAdmin):
    list_display = ("name",)
    search_fields = ("name",)


class DocumentVersionInline(TabularInline):
    model = DocumentVersion
    extra = 0
    fields = ("version_number", "original_file_name", "ocr_status", "chunk_status", "embedding_status", "created_at")
    readonly_fields = ("version_number", "original_file_name", "ocr_status", "chunk_status", "embedding_status", "created_at")


@admin.register(Document)
class DocumentAdmin(CompanyScopedAdminMixin, BaseProjectAdmin):
    list_display = ("title", "project", "company", "state", "updated_at")
    list_filter = ("state", "project", "company")
    search_fields = ("title",)
    list_select_related = ("project", "company")
    inlines = (DocumentVersionInline,)
    actions_detail = ("activate_document_action", "archive_document_action", "deprecate_document_action")

    @action(description="Activate document")
    def activate_document_action(self, request, object_id):
        document = self.get_object(request, object_id)
        document.activate()
        self.message_user(request, "Document activated.")

    @action(description="Archive document")
    def archive_document_action(self, request, object_id):
        document = self.get_object(request, object_id)
        document.archive()
        self.message_user(request, "Document archived.")

    @action(description="Deprecate document")
    def deprecate_document_action(self, request, object_id):
        document = self.get_object(request, object_id)
        document.deprecate()
        self.message_user(request, "Document deprecated.")


@admin.register(DocumentVersion)
class DocumentVersionAdmin(CompanyScopedAdminMixin, BaseProjectAdmin):
    list_display = ("document", "version_number", "file_hash", "uploaded_at", "ocr_status", "chunk_status", "embedding_status")
    list_filter = ("ocr_status", "chunk_status", "embedding_status")
    list_select_related = ("document", "company")
    readonly_fields = tuple(field.name for field in DocumentVersion._meta.fields)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(DocumentChunk)
class DocumentChunkAdmin(CompanyScopedAdminMixin, BaseProjectAdmin):
    list_display = ("document", "document_version", "chunk_index", "state", "embedding_status", "is_current")
    list_filter = ("state", "embedding_status", "is_current")
    list_select_related = ("document", "document_version", "company", "project")
    readonly_fields = tuple(field.name for field in DocumentChunk._meta.fields)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
