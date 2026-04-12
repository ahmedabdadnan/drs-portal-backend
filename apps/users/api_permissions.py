from rest_framework.permissions import BasePermission

from apps.users.permission_service import PermissionService, extract_context_ids


class HasCodePermission(BasePermission):
    permission_code = ""

    @staticmethod
    def _extract_request_context(request):
        payload = request.data if isinstance(getattr(request, "data", None), dict) else {}
        query = request.query_params
        company_id = payload.get("company") or payload.get("company_id") or query.get("company") or query.get("company_id")
        project_id = payload.get("project") or payload.get("project_id") or query.get("project") or query.get("project_id")
        department_id = (
            payload.get("department")
            or payload.get("department_id")
            or query.get("department")
            or query.get("department_id")
        )
        return company_id, project_id, department_id

    def has_permission(self, request, view):
        code = getattr(view, "permission_code", self.permission_code)
        if not code:
            return False
        company_id, project_id, department_id = self._extract_request_context(request)
        return PermissionService.has_perm(
            request.user,
            code,
            company_id=company_id,
            project_id=project_id,
            department_id=department_id,
        )

    def has_object_permission(self, request, view, obj):
        code = getattr(view, "permission_code", self.permission_code)
        if not code:
            return False
        company_id, project_id, department_id = extract_context_ids(obj)
        return PermissionService.has_perm(
            request.user,
            code,
            company_id=company_id,
            project_id=project_id,
            department_id=department_id,
        )
