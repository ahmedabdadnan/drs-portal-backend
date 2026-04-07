from rest_framework import status
from rest_framework.test import APITestCase

from apps.companies.models import Company, CompanyMembership
from apps.documents.models import Document, DocumentVersion
from apps.ingestion.models import IngestionPipelineConfig
from apps.ingestion.services import IngestionService
from apps.projects.models import ProjectMembership
from apps.users.models import Permission, Role, RoleAssignment, RolePermission, User


class IngestionApiTests(APITestCase):
    def setUp(self):
        user = User.objects.create_user(username="ing_user", email="ing@test.com", password="pass1234")
        self.user = user
        self.company = Company.objects.create(
            name="Ingestion Co",
            code="INGCO",
            primary_contact_name="Contact",
            primary_contact_email="contact@ing.test",
            billing_email="billing@ing.test",
        )
        CompanyMembership.objects.create(company=self.company, user=self.user, role=CompanyMembership.Role.OWNER)
        self.project = self.company.projects.create(name="PRJ", code="PRJ", description="d", created_by=self.user, website_url="")
        ProjectMembership.objects.create(project=self.project, user=self.user, role=ProjectMembership.ProjectRole.PROJECT_ADMIN)
        self.document = Document.objects.create(project=self.project, title="Doc", created_by=self.user, state=Document.State.ACTIVE)
        self.version = DocumentVersion.objects.create(
            document=self.document,
            version_number=1,
            original_file_name="doc.txt",
            file_path="docs/doc.txt",
            file_size=120,
            file_hash="a" * 64,
            mime_type="text/plain",
            uploaded_by=self.user,
            language="en",
        )

        role = Role.objects.create(name="Ingestion Admin", level=1, permissions={})
        codes = [
            "ingestion.status.read",
            "ingestion.job.view",
            "ingestion.job.retry",
            "ingestion.job.cancel",
            "ingestion.job.force_reindex",
            "ingestion.metrics.view",
            "ingestion.vector.sync_status",
            "ingestion.pipeline.configure",
        ]
        for code in codes:
            perm = Permission.objects.create(code=code, module="ingestion")
            RolePermission.objects.create(role=role, permission=perm)
        RoleAssignment.objects.create(user=user, role=role, scope=RoleAssignment.Scope.SYSTEM)
        self.client.force_authenticate(user)

    def test_ingestion_status_authenticated(self):
        response = self.client.get("/api/v1/ingestion/status/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_ingestion_jobs_endpoints(self):
        job = IngestionService.start_ingestion(self.version, triggered_by=self.user)
        response = self.client.get("/api/v1/ingestion/jobs/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        detail = self.client.get(f"/api/v1/ingestion/jobs/{job.id}/")
        self.assertEqual(detail.status_code, status.HTTP_200_OK)

    def test_ingestion_metrics_and_vector_status(self):
        IngestionService.start_ingestion(self.version, triggered_by=self.user)
        metrics = self.client.get("/api/v1/ingestion/metrics/")
        self.assertEqual(metrics.status_code, status.HTTP_200_OK)
        vector_status = self.client.get("/api/v1/ingestion/vector-status/")
        self.assertEqual(vector_status.status_code, status.HTTP_200_OK)

    def test_pipeline_config_endpoint(self):
        IngestionPipelineConfig.get_or_create_default(self.company)
        response = self.client.get("/api/v1/ingestion/pipeline-config/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
