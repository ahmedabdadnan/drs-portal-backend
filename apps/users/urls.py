from django.urls import include, path
from rest_framework.routers import DefaultRouter

from apps.users.views import (
    DepartmentViewSet,
    DirectPermissionGrantViewSet,
    LoginView,
    LogoutAllView,
    LogoutView,
    MeView,
    PermissionViewSet,
    RefreshView,
    RoleAssignmentViewSet,
    RolePermissionViewSet,
    RoleViewSet,
    UserProjectRoleViewSet,
    UserViewSet,
)

router = DefaultRouter()
router.register("departments", DepartmentViewSet, basename="department")
router.register("users", UserViewSet, basename="user")
router.register("roles", RoleViewSet, basename="role")
router.register("user-project-roles", UserProjectRoleViewSet, basename="user-project-role")
router.register("permissions", PermissionViewSet, basename="permission")
router.register("role-permissions", RolePermissionViewSet, basename="role-permission")
router.register("role-assignments", RoleAssignmentViewSet, basename="role-assignment")
router.register("direct-permission-grants", DirectPermissionGrantViewSet, basename="direct-permission-grant")

urlpatterns = [
    path("auth/login/", LoginView.as_view(), name="api-login"),
    path("auth/refresh/", RefreshView.as_view(), name="api-refresh"),
    path("auth/me/", MeView.as_view(), name="api-me"),
    path("auth/logout/", LogoutView.as_view(), name="api-logout"),
    path("auth/logout-all/", LogoutAllView.as_view(), name="api-logout-all"),
    path("", include(router.urls)),
]
