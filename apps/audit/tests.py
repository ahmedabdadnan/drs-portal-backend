from rest_framework import status
from rest_framework.test import APITestCase

from apps.users.models import Permission, Role, RoleAssignment, RolePermission, User


class AuditApiTests(APITestCase):
    def test_audit_status_requires_auth(self):
        response = self.client.get("/api/v1/audit/status/")
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_audit_status_authenticated(self):
        user = User.objects.create_user(username="audit_user", email="audit@test.com", password="pass1234")
        role = Role.objects.create(name="Audit Reader", level=1, permissions={})
        permission = Permission.objects.get(code="audit.status.read")
        RolePermission.objects.get_or_create(role=role, permission=permission)
        RoleAssignment.objects.create(user=user, role=role, scope=RoleAssignment.Scope.SYSTEM)
        self.client.force_authenticate(user)
        response = self.client.get("/api/v1/audit/status/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data.get("scope"), "platform")
        self.assertEqual(response.data.get("component"), "audit")
        self.assertTrue(response.data.get("ok"))
