from rest_framework.permissions import BasePermission

from apps.users.permission_service import PermissionService, extract_context_ids


class HasCodePermission(BasePermission):
    permission_code = ""

    def has_permission(self, request, view):
        code = getattr(view, "permission_code", self.permission_code)
        if not code:
            return bool(request.user and request.user.is_authenticated)
        return PermissionService.has_perm(request.user, code)

    def has_object_permission(self, request, view, obj):
        code = getattr(view, "permission_code", self.permission_code)
        if not code:
            return bool(request.user and request.user.is_authenticated)
        company_id, project_id, department_id = extract_context_ids(obj)
        return PermissionService.has_perm(
            request.user,
            code,
            company_id=company_id,
            project_id=project_id,
            department_id=department_id,
        )
