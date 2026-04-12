from rest_framework import viewsets
from rest_framework.exceptions import PermissionDenied

from apps.departments.models import Department
from apps.departments.serializers import DepartmentSerializer
from apps.users.api_permissions import HasCodePermission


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
