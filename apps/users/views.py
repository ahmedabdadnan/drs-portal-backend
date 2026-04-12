from django.db.models import Q
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from apps.companies.models import CompanyMembership
from apps.departments.models import Department
from apps.projects.models import ProjectMembership
from apps.users.api_permissions import HasCodePermission
from apps.users.models import (
    DirectPermissionGrant,
    Permission,
    Role,
    RoleAssignment,
    RolePermission,
    User,
    UserProjectRole,
)
from apps.users.serializers import (
    DepartmentSerializer,
    DirectPermissionGrantSerializer,
    PermissionSerializer,
    PortalTokenObtainPairSerializer,
    RoleAssignmentSerializer,
    RolePermissionSerializer,
    RoleSerializer,
    UserProjectRoleSerializer,
    UserSerializer,
)


def _allowed_company_ids(user):
    if user.is_superuser:
        return None
    return CompanyMembership.objects.filter(user=user, state=CompanyMembership.State.ACTIVE).values_list("company_id", flat=True)


class LoginView(TokenObtainPairView):
    serializer_class = PortalTokenObtainPairSerializer
    permission_classes = [permissions.AllowAny]


class RefreshView(TokenRefreshView):
    permission_classes = [permissions.AllowAny]


class MeView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        return Response(UserSerializer(request.user).data)


class LogoutView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        return Response(status=status.HTTP_204_NO_CONTENT)


class LogoutAllView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        user = request.user
        user.rotate_token()
        return Response({"token_version": user.token_version}, status=status.HTTP_200_OK)


class DepartmentViewSet(viewsets.ModelViewSet):
    queryset = Department.objects.all()
    serializer_class = DepartmentSerializer
    permission_classes = [HasCodePermission]
    permission_code = "users.department.manage"

    def _enforce_mutation_policy(self):
        if self.request.method not in ("GET", "HEAD", "OPTIONS") and not self.request.user.is_superuser:
            raise PermissionDenied("Only superusers can modify departments.")

    def create(self, request, *args, **kwargs):
        self._enforce_mutation_policy()
        return super().create(request, *args, **kwargs)

    def update(self, request, *args, **kwargs):
        self._enforce_mutation_policy()
        return super().update(request, *args, **kwargs)

    def partial_update(self, request, *args, **kwargs):
        self._enforce_mutation_policy()
        return super().partial_update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        self._enforce_mutation_policy()
        return super().destroy(request, *args, **kwargs)


class UserViewSet(viewsets.ModelViewSet):
    queryset = User.objects.all()
    serializer_class = UserSerializer
    permission_classes = [HasCodePermission]
    permission_code = "users.manage"

    def get_queryset(self):
        qs = super().get_queryset()
        allowed_company_ids = _allowed_company_ids(self.request.user)
        if allowed_company_ids is None:
            return qs
        return qs.filter(company_memberships__company_id__in=allowed_company_ids).distinct()

    def perform_create(self, serializer):
        if not self.request.user.is_superuser:
            raise PermissionDenied("Only superusers can create users.")
        serializer.save()

    @action(detail=True, methods=["post"])
    def rotate_token(self, request, pk=None):
        user = self.get_object()
        user.rotate_token()
        return Response({"token_version": user.token_version})


class RoleViewSet(viewsets.ModelViewSet):
    queryset = Role.objects.all()
    serializer_class = RoleSerializer
    permission_classes = [HasCodePermission]
    permission_code = "users.role.manage"


class UserProjectRoleViewSet(viewsets.ModelViewSet):
    queryset = UserProjectRole.objects.all()
    serializer_class = UserProjectRoleSerializer
    permission_classes = [HasCodePermission]
    permission_code = "users.project_role.manage"


class PermissionViewSet(viewsets.ModelViewSet):
    queryset = Permission.objects.all()
    serializer_class = PermissionSerializer
    permission_classes = [HasCodePermission]
    permission_code = "users.permission.manage"


class RolePermissionViewSet(viewsets.ModelViewSet):
    queryset = RolePermission.objects.all()
    serializer_class = RolePermissionSerializer
    permission_classes = [HasCodePermission]
    permission_code = "users.permission.manage"


class RoleAssignmentViewSet(viewsets.ModelViewSet):
    queryset = RoleAssignment.objects.select_related("user", "role", "company", "project", "department")
    serializer_class = RoleAssignmentSerializer
    permission_classes = [HasCodePermission]
    permission_code = "users.role.assign"

    def get_queryset(self):
        qs = super().get_queryset()
        allowed_company_ids = _allowed_company_ids(self.request.user)
        if allowed_company_ids is None:
            return qs
        allowed_project_ids = ProjectMembership.objects.filter(
            user=self.request.user,
            state=ProjectMembership.State.ACTIVE,
        ).values_list("project_id", flat=True)
        return qs.filter(
            Q(scope=RoleAssignment.Scope.SYSTEM, user=self.request.user)
            | Q(scope=RoleAssignment.Scope.COMPANY, company_id__in=allowed_company_ids)
            | Q(scope=RoleAssignment.Scope.PROJECT, project_id__in=allowed_project_ids)
            | Q(scope=RoleAssignment.Scope.DEPARTMENT, user=self.request.user)
        ).distinct()


class DirectPermissionGrantViewSet(viewsets.ModelViewSet):
    queryset = DirectPermissionGrant.objects.select_related("user", "permission", "company", "project", "department")
    serializer_class = DirectPermissionGrantSerializer
    permission_classes = [HasCodePermission]
    permission_code = "users.permission.grant"

    def get_queryset(self):
        qs = super().get_queryset()
        allowed_company_ids = _allowed_company_ids(self.request.user)
        if allowed_company_ids is None:
            return qs
        allowed_project_ids = ProjectMembership.objects.filter(
            user=self.request.user,
            state=ProjectMembership.State.ACTIVE,
        ).values_list("project_id", flat=True)
        return qs.filter(
            Q(user=self.request.user)
            | Q(company_id__in=allowed_company_ids)
            | Q(project_id__in=allowed_project_ids)
        ).distinct()

# Create your views here.
