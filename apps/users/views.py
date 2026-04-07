from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from apps.departments.models import Department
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


class UserViewSet(viewsets.ModelViewSet):
    queryset = User.objects.all()
    serializer_class = UserSerializer
    permission_classes = [HasCodePermission]
    permission_code = "users.manage"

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


class DirectPermissionGrantViewSet(viewsets.ModelViewSet):
    queryset = DirectPermissionGrant.objects.select_related("user", "permission", "company", "project", "department")
    serializer_class = DirectPermissionGrantSerializer
    permission_classes = [HasCodePermission]
    permission_code = "users.permission.grant"

# Create your views here.
