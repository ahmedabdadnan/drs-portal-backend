from django.contrib import admin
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
class UserAdmin(admin.ModelAdmin):
    list_display = ("username", "email", "is_active", 'token_version')
    search_fields = ("username", "email")

@admin.register(Role)
class RoleAdmin(admin.ModelAdmin):
    list_display = ("name", "level")

@admin.register(UserProjectRole)
class UserProjectRoleAdmin(admin.ModelAdmin):
    list_display = ("user", "project", "role", "is_active")


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ("name", "created_at")


@admin.register(Permission)
class PermissionAdmin(admin.ModelAdmin):
    list_display = ("code", "module", "scope", "is_active")
    search_fields = ("code", "module")


@admin.register(RolePermission)
class RolePermissionAdmin(admin.ModelAdmin):
    list_display = ("role", "permission", "created_at")


@admin.register(RoleAssignment)
class RoleAssignmentAdmin(admin.ModelAdmin):
    list_display = ("user", "role", "scope", "company", "project", "is_active")


@admin.register(DirectPermissionGrant)
class DirectPermissionGrantAdmin(admin.ModelAdmin):
    list_display = ("user", "permission", "scope", "company", "project", "is_grant", "is_active")
