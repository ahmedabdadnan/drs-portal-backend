from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.projects.models import Project, ProjectCompanyAccess, ProjectMembership
from apps.projects.serializers import (
    ProjectCompanyAccessSerializer,
    ProjectMembershipSerializer,
    ProjectSerializer,
)
from apps.users.api_permissions import HasCodePermission


class ProjectViewSet(viewsets.ModelViewSet):
    queryset = Project.objects.select_related("company", "created_by")
    serializer_class = ProjectSerializer
    permission_classes = [HasCodePermission]
    permission_code = "projects.manage"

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


class ProjectCompanyAccessViewSet(viewsets.ModelViewSet):
    queryset = ProjectCompanyAccess.objects.select_related("project", "company")
    serializer_class = ProjectCompanyAccessSerializer
    permission_classes = [HasCodePermission]
    permission_code = "projects.access.manage"

# Create your views here.
