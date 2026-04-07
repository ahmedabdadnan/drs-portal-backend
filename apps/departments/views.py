from rest_framework import viewsets

from apps.departments.models import Department
from apps.departments.serializers import DepartmentSerializer
from apps.users.api_permissions import HasCodePermission


class DepartmentViewSet(viewsets.ModelViewSet):
    queryset = Department.objects.all()
    serializer_class = DepartmentSerializer
    permission_classes = [HasCodePermission]
    permission_code = "users.department.manage"
