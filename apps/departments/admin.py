from django.contrib import admin

from config.admin_utils import BaseProjectAdmin
from apps.departments.models import Department


@admin.register(Department)
class DepartmentAdmin(BaseProjectAdmin):
    list_display = ("name", "created_at")
    search_fields = ("name",)
