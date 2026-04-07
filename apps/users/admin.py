from django.contrib import admin
from django.utils.translation import gettext_lazy as _
from unfold.decorators import action, display

from config.admin_utils import BaseProjectAdmin
from apps.users.models import (
    Department,
    DirectPermissionGrant,
    Permission,
    Role,
    RoleAssignment,
    RolePermission,
    User,
    UserProjectRole,
)


@admin.register(User)
class UserAdmin(BaseProjectAdmin):
    list_display = ("email", "username", "display_is_active", "is_staff", "date_joined", "last_login", "token_version")
    search_fields = ("username", "email", "first_name", "last_name")
    list_filter = ("is_active", "is_staff", "is_superuser")
    ordering = ("-date_joined",)
    readonly_fields = ("id", "date_joined", "last_login")
    actions_detail = ("rotate_token_version_action",)

    @display(description=_("Active"), label={"True": "success", "False": "danger"})
    def display_is_active(self, obj):
        return str(bool(obj.is_active))

    @action(description=_("Rotate token version"))
    def rotate_token_version_action(self, request, object_id):
        user = self.get_object(request, object_id)
        user.rotate_token()
        self.message_user(request, _("Token version rotated."))

@admin.register(Role)
class RoleAdmin(BaseProjectAdmin):
    list_display = ("name", "level")
    search_fields = ("name",)

@admin.register(UserProjectRole)
class UserProjectRoleAdmin(BaseProjectAdmin):
    list_display = ("user", "project", "role", "is_active")
    list_filter = ("is_active", "role")
    list_select_related = ("user", "project", "role")


@admin.register(Department)
class DepartmentAdmin(BaseProjectAdmin):
    list_display = ("name", "created_at")
    search_fields = ("name",)


@admin.register(Permission)
class PermissionAdmin(BaseProjectAdmin):
    list_display = ("code", "module", "scope", "is_active")
    search_fields = ("code", "module", "description")
    readonly_fields = ("id", "created_at", "updated_at")


@admin.register(RolePermission)
class RolePermissionAdmin(BaseProjectAdmin):
    list_display = ("role", "permission", "created_at")
    list_select_related = ("role", "permission")


@admin.register(RoleAssignment)
class RoleAssignmentAdmin(BaseProjectAdmin):
    list_display = ("user", "role", "scope", "company", "project", "is_active")
    list_filter = ("scope", "is_active", "company")
    list_select_related = ("user", "role", "company", "project")


@admin.register(DirectPermissionGrant)
class DirectPermissionGrantAdmin(BaseProjectAdmin):
    list_display = ("user", "permission", "scope", "company", "project", "is_grant", "is_active")
    list_filter = ("scope", "is_grant", "is_active", "company")
    list_select_related = ("user", "permission", "company", "project")
