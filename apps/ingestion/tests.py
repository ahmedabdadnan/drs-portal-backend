from rest_framework import status
from rest_framework.test import APITestCase

from apps.companies.models import Company, CompanyMembership
from apps.documents.models import Document, DocumentVersion
from apps.ingestion.models import IngestionPipelineConfig
from apps.ingestion.security.providers import InternalDbSecretProvider
from apps.ingestion.services import IngestionService
from apps.ingestion.services.strategies import ExtractionStrategyRegistry, register_default_strategies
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
            "ingestion.source.manage",
            "ingestion.source.sync",
            "ingestion.source.view",
            "ingestion.source.owner_controls",
            "ingestion.source.credentials.rotate",
            "ingestion.source.credentials.test",
        ]
        for code in codes:
            perm = Permission.objects.get(code=code)
            RolePermission.objects.get_or_create(role=role, permission=perm)
        RoleAssignment.objects.create(user=user, role=role, scope=RoleAssignment.Scope.SYSTEM)
        self.client.force_authenticate(user)

    def test_ingestion_status_authenticated(self):
        response = self.client.get("/api/v1/ingestion/status/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data.get("scope"), "platform")
        self.assertEqual(response.data.get("component"), "ingestion")
        self.assertTrue(response.data.get("ok"))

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

    def test_source_endpoints_and_owner_controls(self):
        payload = {
            "company": str(self.company.id),
            "name": "Primary Inbox",
            "source_type": "email",
            "sync_mode": "hybrid",
            "config": {
                "connection": {"host": "imap.example.com", "port": 993, "protocol": "imap", "ssl_mode": "ssl"},
                "auth": {"mode": "password", "username_ref": "finance@example.com"},
                "scope": {"folders": ["INBOX"], "lookback_days": 30},
                "ingestion": {"batch_size": 200, "include_attachments": True},
                "sync": {"cursor_strategy": "timestamp", "realtime_enabled": False},
            },
            "credentials": {"username": "finance@example.com", "password": "secret"},
        }
        create_resp = self.client.post("/api/v1/ingestion/sources/", payload, format="json")
        self.assertEqual(create_resp.status_code, status.HTTP_201_CREATED)
        source_id = create_resp.data["id"]

        sync_resp = self.client.post(f"/api/v1/ingestion/sources/{source_id}/sync/", {"cursor": "c1"}, format="json")
        self.assertEqual(sync_resp.status_code, status.HTTP_202_ACCEPTED)

        owner_filter_resp = self.client.post(
            f"/api/v1/ingestion/sources/{source_id}/update_omit_filters/",
            {"omit_filters": [{"kind": "sender_email", "operator": "equals", "value": "alerts@example.com", "enabled": True}]},
            format="json",
        )
        self.assertEqual(owner_filter_resp.status_code, status.HTTP_200_OK)

        credentials_test = self.client.post(f"/api/v1/ingestion/sources/{source_id}/credentials/test/", {}, format="json")
        self.assertEqual(credentials_test.status_code, status.HTTP_200_OK)
        self.assertTrue(credentials_test.data["ok"])

    def test_strategy_registry_resolution_for_document_variants(self):
        register_default_strategies()
        self.assertIsNotNone(ExtractionStrategyRegistry.resolve("document", "application/pdf"))
        self.assertIsNotNone(
            ExtractionStrategyRegistry.resolve(
                "document",
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        )
        self.assertIsNotNone(
            ExtractionStrategyRegistry.resolve(
                "document",
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        )

    def test_owner_only_omit_filters_block_non_owner(self):
        source_resp = self.client.post(
            "/api/v1/ingestion/sources/",
            {
                "company": str(self.company.id),
                "name": "Mailbox 2",
                "source_type": "email",
                "sync_mode": "hybrid",
                "config": {
                    "connection": {"host": "imap.example.com", "port": 993, "protocol": "imap", "ssl_mode": "ssl"},
                    "auth": {"mode": "password", "username_ref": "ops@example.com"},
                    "scope": {"folders": ["INBOX"], "lookback_days": 15},
                    "ingestion": {"batch_size": 100, "include_attachments": False},
                    "sync": {"cursor_strategy": "timestamp", "realtime_enabled": False},
                },
                "credentials": {"username": "ops@example.com", "password": "secret2"},
            },
            format="json",
        )
        source_id = source_resp.data["id"]

        non_owner = User.objects.create_user(username="member1", email="m1@test.com", password="pass1234")
        CompanyMembership.objects.create(company=self.company, user=non_owner, role=CompanyMembership.Role.ADMIN)
        RoleAssignment.objects.create(user=non_owner, role=Role.objects.get(name="Ingestion Admin"), scope=RoleAssignment.Scope.SYSTEM)
        self.client.force_authenticate(non_owner)

        resp = self.client.post(
            f"/api/v1/ingestion/sources/{source_id}/update_omit_filters/",
            {"omit_filters": [{"kind": "sender_email", "operator": "equals", "value": "deny@example.com"}]},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_source_schema_validation_rejects_bad_config(self):
        payload = {
            "company": str(self.company.id),
            "name": "Bad Inbox",
            "source_type": "email",
            "sync_mode": "hybrid",
            "config": {"connection": {"host": "imap.example.com"}},
        }
        resp = self.client.post("/api/v1/ingestion/sources/", payload, format="json")
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_credentials_rotation_and_ref_versioning(self):
        create_resp = self.client.post(
            "/api/v1/ingestion/sources/",
            {
                "company": str(self.company.id),
                "name": "Rotate Inbox",
                "source_type": "email",
                "sync_mode": "hybrid",
                "config": {
                    "connection": {"host": "imap.example.com", "port": 993, "protocol": "imap", "ssl_mode": "ssl"},
                    "auth": {"mode": "password", "username_ref": "rotate@example.com"},
                    "scope": {"folders": ["INBOX"], "lookback_days": 30},
                    "ingestion": {"batch_size": 200, "include_attachments": True},
                    "sync": {"cursor_strategy": "timestamp", "realtime_enabled": False},
                },
                "credentials": {"username": "rotate@example.com", "password": "v1"},
            },
            format="json",
        )
        source_id = create_resp.data["id"]
        rotate_resp = self.client.post(
            f"/api/v1/ingestion/sources/{source_id}/credentials/rotate/",
            {"credentials": {"username": "rotate@example.com", "password": "v2"}},
            format="json",
        )
        self.assertEqual(rotate_resp.status_code, status.HTTP_200_OK)
        self.assertIn("#v2", rotate_resp.data["credentials_ref"])

    def test_internal_vault_provider_roundtrip(self):
        provider = InternalDbSecretProvider()
        ref = provider.put(self.company, {"username": "user", "password": "pass"}, actor=self.user, metadata={"k": "v"})
        payload = provider.get(ref)
        self.assertEqual(payload["username"], "user")
        rotated_ref = provider.rotate(ref, {"username": "user2", "password": "pass2"}, actor=self.user)
        self.assertIn("#v2", rotated_ref)
