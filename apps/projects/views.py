from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response

from apps.companies.models import CompanyMembership
from apps.projects.models import Project, ProjectCompanyAccess, ProjectMembership
from apps.projects.serializers import (
    ProjectCompanyAccessSerializer,
    ProjectMembershipSerializer,
    ProjectSerializer,
)
from apps.users.api_permissions import HasCodePermission


def _allowed_company_ids(user):
    if user.is_superuser:
        return None
    return CompanyMembership.objects.filter(user=user, state=CompanyMembership.State.ACTIVE).values_list("company_id", flat=True)


class ProjectViewSet(viewsets.ModelViewSet):
    queryset = Project.objects.select_related("company", "created_by")
    serializer_class = ProjectSerializer
    permission_classes = [HasCodePermission]
    permission_code = "projects.manage"

    def get_queryset(self):
        qs = super().get_queryset()
        allowed_company_ids = _allowed_company_ids(self.request.user)
        if allowed_company_ids is None:
            return qs
        return qs.filter(company_id__in=allowed_company_ids)

    def perform_create(self, serializer):
        allowed_company_ids = _allowed_company_ids(self.request.user)
        company_id = serializer.validated_data["company"].id
        if allowed_company_ids is not None and company_id not in set(allowed_company_ids):
            raise PermissionDenied("Cannot create project outside your companies.")
        serializer.save(created_by=self.request.user)

    @action(detail=True, methods=["post"])
    def activate(self, request, pk=None):
        obj = self.get_object()
        obj.activate(actor=request.user)
        return Response(ProjectSerializer(obj).data)

    @action(detail=True, methods=["post"])
    def suspend(self, request, pk=None):
        obj = self.get_object()
        obj.suspend(reason=request.data.get("reason", "Suspended via API"), actor=request.user)
        return Response(ProjectSerializer(obj).data)

    @action(detail=True, methods=["post"])
    def archive(self, request, pk=None):
        obj = self.get_object()
        obj.archive(reason=request.data.get("reason", "Archived via API"), actor=request.user)
        return Response(ProjectSerializer(obj).data)


class ProjectMembershipViewSet(viewsets.ModelViewSet):
    queryset = ProjectMembership.objects.select_related("project", "user")
    serializer_class = ProjectMembershipSerializer
    permission_classes = [HasCodePermission]
    permission_code = "projects.membership.manage"

    def get_queryset(self):
        qs = super().get_queryset()
        allowed_company_ids = _allowed_company_ids(self.request.user)
        if allowed_company_ids is None:
            return qs
        return qs.filter(project__company_id__in=allowed_company_ids)

    def perform_create(self, serializer):
        allowed_company_ids = _allowed_company_ids(self.request.user)
        project_company_id = serializer.validated_data["project"].company_id
        if allowed_company_ids is not None and project_company_id not in set(allowed_company_ids):
            raise PermissionDenied("Cannot manage memberships outside your companies.")
        serializer.save()


class ProjectCompanyAccessViewSet(viewsets.ModelViewSet):
    queryset = ProjectCompanyAccess.objects.select_related("project", "company")
    serializer_class = ProjectCompanyAccessSerializer
    permission_classes = [HasCodePermission]
    permission_code = "projects.access.manage"

    def get_queryset(self):
        qs = super().get_queryset()
        allowed_company_ids = _allowed_company_ids(self.request.user)
        if allowed_company_ids is None:
            return qs
        return qs.filter(project__company_id__in=allowed_company_ids)

# Create your views here.
