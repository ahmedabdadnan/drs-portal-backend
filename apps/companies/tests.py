from rest_framework import status
from rest_framework.test import APITestCase

from apps.companies.models import Company
from apps.users.models import Permission, Role, RoleAssignment, RolePermission, User


class CompanyApiTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="comp_user", email="comp_user@example.com", password="pass1234")
        self.company = Company.objects.create(
            name="C1",
            code="C1",
            primary_contact_name="Contact",
            primary_contact_email="contact@c1.test",
            billing_email="billing@c1.test",
        )
        role = Role.objects.create(name="Company Admin", level=1, permissions={})
        permission = Permission.objects.create(code="companies.manage", module="companies")
        RolePermission.objects.create(role=role, permission=permission)
        RoleAssignment.objects.create(user=self.user, role=role, scope=RoleAssignment.Scope.SYSTEM)

    def test_companies_list_with_permission(self):
        self.client.force_authenticate(self.user)
        response = self.client.get("/api/v1/companies/companies/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
