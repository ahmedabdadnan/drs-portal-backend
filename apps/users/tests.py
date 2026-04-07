from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from apps.companies.models import Company
from apps.departments.models import Department
from apps.projects.models import Project
from apps.users.models import (
    DirectPermissionGrant,
    Permission,
    Role,
    RoleAssignment,
    RolePermission,
    User,
)
from apps.users.permission_service import PermissionService


class AuthApiTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="api_user",
            email="api_user@example.com",
            password="pass1234",
        )

    def test_login_me_and_logout_all(self):
        login_url = reverse("api-login")
        response = self.client.post(
            login_url,
            {"email": self.user.email, "password": "pass1234"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("access", response.data)
        self.assertIn("refresh", response.data)
        self.assertIn("department_id", response.data)

        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.data['access']}")
        me_response = self.client.get(reverse("api-me"))
        self.assertEqual(me_response.status_code, status.HTTP_200_OK)
        self.assertEqual(me_response.data["email"], self.user.email)

        logout_all = self.client.post(reverse("api-logout-all"))
        self.assertEqual(logout_all.status_code, status.HTTP_200_OK)
        self.user.refresh_from_db()
        self.assertEqual(logout_all.data["token_version"], self.user.token_version)


class PermissionServiceTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="perm_user",
            email="perm_user@example.com",
            password="pass1234",
        )
        self.company = Company.objects.create(
            name="Perm Company",
            code="PERM",
            primary_contact_name="Contact",
            primary_contact_email="contact@perm.test",
            billing_email="billing@perm.test",
        )
        self.project = Project.objects.create(
            company=self.company,
            name="Perm Project",
            code="PERM-P",
            description="project",
            created_by=self.user,
        )
        self.role = Role.objects.create(name="Manager", level=1, permissions={})
        self.permission = Permission.objects.create(code="projects.manage", module="projects")
        RolePermission.objects.create(role=self.role, permission=self.permission)
        self.department = Department.objects.create(name="Legal")
        self.user.department = self.department
        self.user.save(update_fields=["department"])

    def test_role_assignment_grants_permission(self):
        RoleAssignment.objects.create(
            user=self.user,
            role=self.role,
            scope=RoleAssignment.Scope.SYSTEM,
        )
        self.assertTrue(PermissionService.has_perm(self.user, "projects.manage"))

    def test_direct_deny_overrides_role_allow(self):
        RoleAssignment.objects.create(
            user=self.user,
            role=self.role,
            scope=RoleAssignment.Scope.SYSTEM,
        )
        DirectPermissionGrant.objects.create(
            user=self.user,
            permission=self.permission,
            scope=DirectPermissionGrant.Scope.SYSTEM,
            is_grant=False,
        )
        self.assertFalse(PermissionService.has_perm(self.user, "projects.manage"))

    def test_department_scope_grants_permission(self):
        dep_perm = Permission.objects.create(code="documents.department.read", module="documents", scope=Permission.Scope.DEPARTMENT)
        dep_role = Role.objects.create(name="DeptReader", level=1, permissions={})
        RolePermission.objects.create(role=dep_role, permission=dep_perm)
        RoleAssignment.objects.create(
            user=self.user,
            role=dep_role,
            scope=RoleAssignment.Scope.DEPARTMENT,
            department=self.department,
        )
        self.assertTrue(PermissionService.has_perm(self.user, "documents.department.read", department_id=self.department.id))


class ApiDocsAndCoverageTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="api_admin",
            email="api_admin@example.com",
            password="pass1234",
        )
        role = Role.objects.create(name="API Admin", level=1, permissions={})
        codes = [
            "users.department.manage",
            "users.manage",
            "users.role.manage",
            "users.project_role.manage",
            "users.permission.manage",
            "users.role.assign",
            "users.permission.grant",
            "projects.manage",
            "projects.membership.manage",
            "projects.access.manage",
            "companies.manage",
            "companies.membership.manage",
            "companies.certification.manage",
            "documents.category.manage",
            "documents.tag.manage",
            "documents.manage",
            "documents.version.manage",
            "documents.chunk.manage",
            "ingestion.status.read",
            "audit.status.read",
        ]
        for code in codes:
            perm = Permission.objects.create(code=code, module=code.split(".")[0])
            RolePermission.objects.create(role=role, permission=perm)
        RoleAssignment.objects.create(user=self.user, role=role, scope=RoleAssignment.Scope.SYSTEM)
        self.client.force_authenticate(self.user)

    def test_swagger_schema_and_docs_endpoints(self):
        schema = self.client.get("/api/v1/schema/")
        self.assertEqual(schema.status_code, status.HTTP_200_OK)
        docs = self.client.get("/api/v1/docs/")
        self.assertEqual(docs.status_code, status.HTTP_200_OK)

    def test_all_api_groups_list_or_status(self):
        endpoints = [
            "/api/v1/departments/departments/",
            "/api/v1/users/users/",
            "/api/v1/users/roles/",
            "/api/v1/users/user-project-roles/",
            "/api/v1/users/permissions/",
            "/api/v1/users/role-permissions/",
            "/api/v1/users/role-assignments/",
            "/api/v1/users/direct-permission-grants/",
            "/api/v1/projects/projects/",
            "/api/v1/projects/project-memberships/",
            "/api/v1/projects/project-company-access/",
            "/api/v1/companies/companies/",
            "/api/v1/companies/company-memberships/",
            "/api/v1/companies/certification-types/",
            "/api/v1/companies/company-certifications/",
            "/api/v1/documents/categories/",
            "/api/v1/documents/tags/",
            "/api/v1/documents/documents/",
            "/api/v1/documents/document-versions/",
            "/api/v1/documents/document-chunks/",
            "/api/v1/ingestion/status/",
            "/api/v1/audit/status/",
        ]
        for endpoint in endpoints:
            response = self.client.get(endpoint)
            self.assertIn(response.status_code, [status.HTTP_200_OK, status.HTTP_204_NO_CONTENT], endpoint)
