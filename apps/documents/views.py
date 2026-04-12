from rest_framework import viewsets
from rest_framework.exceptions import PermissionDenied

from apps.companies.models import CompanyMembership
from apps.documents.models import Category, Document, DocumentChunk, DocumentVersion, Tag
from apps.documents.serializers import (
    CategorySerializer,
    DocumentChunkSerializer,
    DocumentSerializer,
    DocumentVersionSerializer,
    TagSerializer,
)
from apps.users.api_permissions import HasCodePermission


def _allowed_company_ids(user):
    if user.is_superuser:
        return None
    return CompanyMembership.objects.filter(user=user, state=CompanyMembership.State.ACTIVE).values_list("company_id", flat=True)


class CategoryViewSet(viewsets.ModelViewSet):
    queryset = Category.objects.all()
    serializer_class = CategorySerializer
    permission_classes = [HasCodePermission]
    permission_code = "documents.category.manage"

    def perform_create(self, serializer):
        if not self.request.user.is_superuser:
            raise PermissionDenied("Only superusers can create categories.")
        serializer.save()


class TagViewSet(viewsets.ModelViewSet):
    queryset = Tag.objects.all()
    serializer_class = TagSerializer
    permission_classes = [HasCodePermission]
    permission_code = "documents.tag.manage"

    def perform_create(self, serializer):
        if not self.request.user.is_superuser:
            raise PermissionDenied("Only superusers can create tags.")
        serializer.save()


class DocumentViewSet(viewsets.ModelViewSet):
    queryset = Document.objects.select_related("company", "project", "created_by")
    serializer_class = DocumentSerializer
    permission_classes = [HasCodePermission]
    permission_code = "documents.manage"

    def get_queryset(self):
        qs = super().get_queryset()
        allowed_company_ids = _allowed_company_ids(self.request.user)
        if allowed_company_ids is None:
            return qs
        return qs.filter(company_id__in=allowed_company_ids)

    def perform_create(self, serializer):
        allowed_company_ids = _allowed_company_ids(self.request.user)
        project = serializer.validated_data.get("project")
        if allowed_company_ids is not None and project and project.company_id not in set(allowed_company_ids):
            raise PermissionDenied("Cannot create document outside your companies.")
        serializer.save(created_by=self.request.user)


class DocumentVersionViewSet(viewsets.ModelViewSet):
    queryset = DocumentVersion.objects.select_related("document", "company", "project", "uploaded_by")
    serializer_class = DocumentVersionSerializer
    permission_classes = [HasCodePermission]
    permission_code = "documents.version.manage"

    def get_queryset(self):
        qs = super().get_queryset()
        allowed_company_ids = _allowed_company_ids(self.request.user)
        if allowed_company_ids is None:
            return qs
        return qs.filter(company_id__in=allowed_company_ids)


class DocumentChunkViewSet(viewsets.ModelViewSet):
    queryset = DocumentChunk.objects.select_related("document_version", "document", "company", "project")
    serializer_class = DocumentChunkSerializer
    permission_classes = [HasCodePermission]
    permission_code = "documents.chunk.manage"

    def get_queryset(self):
        qs = super().get_queryset()
        allowed_company_ids = _allowed_company_ids(self.request.user)
        if allowed_company_ids is None:
            return qs
        return qs.filter(company_id__in=allowed_company_ids)

# Create your views here.
