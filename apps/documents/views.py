from rest_framework import viewsets

from apps.documents.models import Category, Document, DocumentChunk, DocumentVersion, Tag
from apps.documents.serializers import (
    CategorySerializer,
    DocumentChunkSerializer,
    DocumentSerializer,
    DocumentVersionSerializer,
    TagSerializer,
)
from apps.users.api_permissions import HasCodePermission


class CategoryViewSet(viewsets.ModelViewSet):
    queryset = Category.objects.all()
    serializer_class = CategorySerializer
    permission_classes = [HasCodePermission]
    permission_code = "documents.category.manage"


class TagViewSet(viewsets.ModelViewSet):
    queryset = Tag.objects.all()
    serializer_class = TagSerializer
    permission_classes = [HasCodePermission]
    permission_code = "documents.tag.manage"


class DocumentViewSet(viewsets.ModelViewSet):
    queryset = Document.objects.select_related("company", "project", "created_by")
    serializer_class = DocumentSerializer
    permission_classes = [HasCodePermission]
    permission_code = "documents.manage"


class DocumentVersionViewSet(viewsets.ModelViewSet):
    queryset = DocumentVersion.objects.select_related("document", "company", "project", "uploaded_by")
    serializer_class = DocumentVersionSerializer
    permission_classes = [HasCodePermission]
    permission_code = "documents.version.manage"


class DocumentChunkViewSet(viewsets.ModelViewSet):
    queryset = DocumentChunk.objects.select_related("document_version", "document", "company", "project")
    serializer_class = DocumentChunkSerializer
    permission_classes = [HasCodePermission]
    permission_code = "documents.chunk.manage"

# Create your views here.
