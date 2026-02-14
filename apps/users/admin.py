from django.contrib import admin
from apps.users.models import User, Role, UserProjectRole


@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = ("username", "email", "is_active", 'token_version')

@admin.register(Role)
class RoleAdmin(admin.ModelAdmin):
    list_display = ("name", "level")

@admin.register(UserProjectRole)
class UserProjectRoleAdmin(admin.ModelAdmin):
    list_display = ("user", "project", "role", "is_active")
