from rest_framework import status
from rest_framework.test import APITestCase

from apps.companies.models import Company
from apps.projects.models import Project
from apps.users.models import Permission, Role, RoleAssignment, RolePermission, User


class ProjectApiTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="proj_user", email="proj_user@example.com", password="pass1234")
        self.company = Company.objects.create(
            name="Project Company",
            code="PRJCO",
            primary_contact_name="Contact",
            primary_contact_email="contact@prj.test",
            billing_email="billing@prj.test",
        )
        self.project = Project.objects.create(
            company=self.company, name="P1", code="P1", description="desc", created_by=self.user
        )
        role = Role.objects.create(name="Project Admin", level=1, permissions={})
        permission = Permission.objects.create(code="projects.manage", module="projects")
        RolePermission.objects.create(role=role, permission=permission)
        RoleAssignment.objects.create(user=self.user, role=role, scope=RoleAssignment.Scope.SYSTEM)

    def test_projects_list_requires_auth(self):
        response = self.client.get("/api/v1/projects/projects/")
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_projects_list_with_permission(self):
        self.client.force_authenticate(self.user)
        response = self.client.get("/api/v1/projects/projects/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
