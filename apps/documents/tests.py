from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.test import TestCase
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from apps.companies.models import Company
from apps.documents.models import Document, DocumentChunk, DocumentVersion
from apps.projects.models import Project
from apps.users.models import Permission, Role, RoleAssignment, RolePermission


class DocumentChunkModelTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.user = user_model.objects.create_user(
            username="chunk_tester",
            password="pass1234",
            email="chunk_tester@example.com",
        )
        self.company = Company.objects.create(
            name="Acme Corp",
            code="ACME",
            primary_contact_name="Contact",
            primary_contact_email="contact@acme.test",
            billing_email="billing@acme.test",
        )
        self.project = Project.objects.create(
            company=self.company,
            name="Alpha",
            code="ALPHA",
            description="Alpha project",
            created_by=self.user,
        )
        self.document = Document.objects.create(
            project=self.project,
            title="Policy Manual",
            created_by=self.user,
        )
        self.version = DocumentVersion.objects.create(
            document=self.document,
            version_number=1,
            original_file_name="policy.pdf",
            file_path="documents/policy-v1.pdf",
            file_size=2048,
            file_hash="a" * 64,
            mime_type="application/pdf",
            uploaded_by=self.user,
            language="ar",
        )

    def test_chunk_denormalization_and_hash_generation(self):
        chunk = DocumentChunk.objects.create(
            document_version=self.version,
            chunk_index=0,
            text="  Hello   world  ",
            language="",
        )
        self.assertEqual(chunk.company_id, self.version.company_id)
        self.assertEqual(chunk.project_id, self.version.project_id)
        self.assertEqual(chunk.document_id, self.version.document_id)
        self.assertEqual(chunk.language, "ar")
        self.assertEqual(len(chunk.text_hash), 64)
        self.assertEqual(chunk.text_hash, DocumentChunk.compute_text_hash("Hello world"))

    def test_unique_chunk_index_per_version(self):
        DocumentChunk.objects.create(
            document_version=self.version,
            chunk_index=2,
            text="One",
            language="ar",
        )
        with self.assertRaises(IntegrityError):
            DocumentChunk.objects.create(
                document_version=self.version,
                chunk_index=2,
                text="Two",
                language="ar",
            )

    def test_unique_vector_identity(self):
        DocumentChunk.objects.create(
            document_version=self.version,
            chunk_index=10,
            text="One",
            language="ar",
            vector_store="azure_ai_search",
            vector_index="docs_idx",
            vector_id="vec-1",
        )
        with self.assertRaises(IntegrityError):
            DocumentChunk.objects.create(
                document_version=self.version,
                chunk_index=11,
                text="Two",
                language="ar",
                vector_store="azure_ai_search",
                vector_index="docs_idx",
                vector_id="vec-1",
            )

    def test_clean_enforces_lineage(self):
        other_company = Company.objects.create(
            name="Beta Corp",
            code="BETA",
            primary_contact_name="Other",
            primary_contact_email="contact@beta.test",
            billing_email="billing@beta.test",
        )
        other_project = Project.objects.create(
            company=other_company,
            name="Beta",
            code="BETA-P",
            description="Beta project",
            created_by=self.user,
        )
        other_document = Document.objects.create(
            project=other_project,
            title="Other Doc",
            created_by=self.user,
        )

        chunk = DocumentChunk(
            document_version=self.version,
            chunk_index=5,
            text="Mismatch",
            language="ar",
            company=other_company,
            project=other_project,
            document=other_document,
        )
        with self.assertRaises(ValidationError):
            chunk.full_clean()

    def test_embedding_state_transitions(self):
        chunk = DocumentChunk.objects.create(
            document_version=self.version,
            chunk_index=3,
            text="embed me",
            language="ar",
        )
        chunk.embedding_error_code = "E_OLD"
        chunk.embedding_error_message = "old"
        chunk.save(update_fields=["embedding_error_code", "embedding_error_message", "updated_at"])

        chunk.mark_embedding_processing()
        self.assertEqual(chunk.embedding_status, DocumentChunk.EmbeddingStatus.PROCESSING)
        self.assertEqual(chunk.index_attempts, 1)
        self.assertIsNone(chunk.embedding_error_code)
        self.assertIsNone(chunk.embedding_error_message)

        chunk.mark_embedding_completed(vector_id="vec-123", model="text-embedding-3-large", dim=3072)
        self.assertEqual(chunk.embedding_status, DocumentChunk.EmbeddingStatus.COMPLETED)
        self.assertEqual(chunk.vector_id, "vec-123")
        self.assertEqual(chunk.embedding_model, "text-embedding-3-large")
        self.assertEqual(chunk.embedding_dim, 3072)
        self.assertIsNotNone(chunk.last_indexed_at)

        with self.assertRaises(ValueError):
            chunk.mark_embedding_completed(vector_id="vec-456", model="m", dim=1)

    def test_embedding_failed_sets_retry(self):
        chunk = DocumentChunk.objects.create(
            document_version=self.version,
            chunk_index=4,
            text="retry me",
            language="ar",
        )
        retry_at = timezone.now()
        chunk.mark_embedding_failed(
            error_code="E_TIMEOUT",
            error_message="timed out",
            retry_at=retry_at,
        )
        self.assertEqual(chunk.embedding_status, DocumentChunk.EmbeddingStatus.FAILED)
        self.assertEqual(chunk.embedding_error_code, "E_TIMEOUT")
        self.assertEqual(chunk.embedding_error_message, "timed out")
        self.assertEqual(chunk.next_retry_at, retry_at)

    def test_soft_delete_and_archive(self):
        chunk = DocumentChunk.objects.create(
            document_version=self.version,
            chunk_index=6,
            text="life cycle",
            language="ar",
        )
        chunk.archive()
        self.assertEqual(chunk.state, DocumentChunk.ChunkState.ARCHIVED)
        self.assertFalse(chunk.is_current)

        with self.assertRaises(ValueError):
            chunk.soft_delete(actor=self.user)

        active_chunk = DocumentChunk.objects.create(
            document_version=self.version,
            chunk_index=7,
            text="delete me",
            language="ar",
        )
        active_chunk.soft_delete(actor=self.user)
        self.assertEqual(active_chunk.state, DocumentChunk.ChunkState.DELETED)
        self.assertFalse(active_chunk.is_current)
        self.assertEqual(active_chunk.deleted_by_id, self.user.id)
        self.assertIsNotNone(active_chunk.deleted_at)

    def test_build_from_version_creates_chunks_and_completes_status(self):
        payloads = [
            {"text": "First chunk", "char_start": 0, "char_end": 11},
            {"text": "Second chunk", "char_start": 12, "char_end": 24, "token_count": 5},
        ]
        created = DocumentChunk.build_from_version(self.version, payloads, actor=self.user)
        self.assertEqual(len(created), 2)

        db_chunks = list(
            DocumentChunk.objects.filter(document_version=self.version).order_by("chunk_index")
        )
        self.assertEqual(len(db_chunks), 2)
        self.assertEqual(db_chunks[0].chunk_index, 0)
        self.assertEqual(db_chunks[1].chunk_index, 1)
        self.assertEqual(db_chunks[0].text, "First chunk")
        self.assertEqual(db_chunks[1].token_count, 5)

        self.version.refresh_from_db()
        self.assertEqual(self.version.chunk_status, DocumentVersion.ProcessingStatus.COMPLETED)
        self.assertIsNotNone(self.version.chunk_completed_at)


class DocumentVersionModelTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.user = user_model.objects.create_user(
            username="version_tester",
            password="pass1234",
            email="version_tester@example.com",
        )
        self.company = Company.objects.create(
            name="Gamma Corp",
            code="GAMMA",
            primary_contact_name="Contact",
            primary_contact_email="contact@gamma.test",
            billing_email="billing@gamma.test",
        )
        self.project = Project.objects.create(
            company=self.company,
            name="Gamma Project",
            code="GAMMA-P",
            description="Gamma project",
            created_by=self.user,
        )
        self.document = Document.objects.create(
            project=self.project,
            title="Gamma Policy",
            created_by=self.user,
        )

    def test_revert_to_allows_duplicate_hash(self):
        first = self.document.add_version(
            file_data={
                "original_file_name": "policy-v1.pdf",
                "file_path": "documents/policy-v1.pdf",
                "file_size": 1024,
                "file_hash": "b" * 64,
                "mime_type": "application/pdf",
            },
            uploaded_by=self.user,
        )

        reverted = self.document.revert_to(version_id=first.id, requested_by=self.user)
        self.assertEqual(reverted.version_number, 2)
        self.assertEqual(reverted.file_hash, first.file_hash)
        self.assertEqual(reverted.source_type, DocumentVersion.SourceType.REVERT)

    def test_add_version_still_blocks_duplicate_hash_for_normal_add(self):
        self.document.add_version(
            file_data={
                "original_file_name": "policy-v1.pdf",
                "file_path": "documents/policy-v1.pdf",
                "file_size": 1024,
                "file_hash": "c" * 64,
                "mime_type": "application/pdf",
            },
            uploaded_by=self.user,
        )

        with self.assertRaises(ValueError):
            self.document.add_version(
                file_data={
                    "original_file_name": "policy-v2.pdf",
                    "file_path": "documents/policy-v2.pdf",
                    "file_size": 2048,
                    "file_hash": "c" * 64,
                    "mime_type": "application/pdf",
                },
                uploaded_by=self.user,
            )

    def test_processing_timestamps_are_persisted(self):
        version = DocumentVersion.objects.create(
            document=self.document,
            version_number=1,
            original_file_name="policy.pdf",
            file_path="documents/policy.pdf",
            file_size=2048,
            file_hash="d" * 64,
            mime_type="application/pdf",
            uploaded_by=self.user,
            language="ar",
        )

        version.mark_ocr_processing()
        version.refresh_from_db()
        self.assertIsNotNone(version.ocr_started_at)

        version.mark_ocr_completed()
        version.refresh_from_db()
        self.assertIsNotNone(version.ocr_completed_at)

        version.mark_chunk_processing()
        version.refresh_from_db()
        self.assertIsNotNone(version.chunk_started_at)

        version.mark_chunk_completed()
        version.refresh_from_db()
        self.assertIsNotNone(version.chunk_completed_at)

        version.mark_embedding_processing()
        version.refresh_from_db()
        self.assertIsNotNone(version.embedding_started_at)

        version.mark_embedding_completed()
        version.refresh_from_db()
        self.assertIsNotNone(version.embedding_completed_at)


class DocumentApiScopingTests(APITestCase):
    def setUp(self):
        user_model = get_user_model()
        self.user = user_model.objects.create_user(
            username="docs_scope_user",
            password="pass1234",
            email="docs_scope_user@example.com",
        )
        self.other_user = user_model.objects.create_user(
            username="docs_scope_other",
            password="pass1234",
            email="docs_scope_other@example.com",
        )

        self.company_a = Company.objects.create(
            name="Docs Company A",
            code="DOC-A",
            primary_contact_name="A",
            primary_contact_email="a@docs.test",
            billing_email="a-billing@docs.test",
        )
        self.company_b = Company.objects.create(
            name="Docs Company B",
            code="DOC-B",
            primary_contact_name="B",
            primary_contact_email="b@docs.test",
            billing_email="b-billing@docs.test",
        )
        from apps.companies.models import CompanyMembership
        CompanyMembership.objects.create(company=self.company_a, user=self.user)
        CompanyMembership.objects.create(company=self.company_b, user=self.other_user)

        self.project_a = Project.objects.create(
            company=self.company_a,
            name="Docs A",
            code="DOCA-P",
            description="A",
            created_by=self.user,
        )
        self.project_b = Project.objects.create(
            company=self.company_b,
            name="Docs B",
            code="DOCB-P",
            description="B",
            created_by=self.other_user,
        )
        self.document_a = Document.objects.create(project=self.project_a, title="Doc A", created_by=self.user)
        self.document_b = Document.objects.create(project=self.project_b, title="Doc B", created_by=self.other_user)
        self.version_a = DocumentVersion.objects.create(
            document=self.document_a,
            version_number=1,
            original_file_name="a.pdf",
            file_path="a.pdf",
            file_size=10,
            file_hash="1" * 64,
            mime_type="application/pdf",
            uploaded_by=self.user,
            language="en",
        )
        self.version_b = DocumentVersion.objects.create(
            document=self.document_b,
            version_number=1,
            original_file_name="b.pdf",
            file_path="b.pdf",
            file_size=10,
            file_hash="2" * 64,
            mime_type="application/pdf",
            uploaded_by=self.other_user,
            language="en",
        )
        DocumentChunk.objects.create(document_version=self.version_a, chunk_index=0, text="A", language="en")
        DocumentChunk.objects.create(document_version=self.version_b, chunk_index=0, text="B", language="en")

        role = Role.objects.create(name="Docs Scope Role", level=1, permissions={})
        for code in ("documents.manage", "documents.version.manage", "documents.chunk.manage"):
            perm, _ = Permission.objects.get_or_create(code=code, defaults={"module": "documents", "scope": Permission.Scope.COMPANY})
            RolePermission.objects.get_or_create(role=role, permission=perm)
        RoleAssignment.objects.create(user=self.user, role=role, scope=RoleAssignment.Scope.SYSTEM)
        self.client.force_authenticate(self.user)

    def test_documents_list_is_tenant_scoped(self):
        response = self.client.get("/api/v1/documents/documents/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        titles = {item["title"] for item in response.data}
        self.assertIn("Doc A", titles)
        self.assertNotIn("Doc B", titles)

    def test_document_versions_list_is_tenant_scoped(self):
        response = self.client.get("/api/v1/documents/document-versions/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        doc_ids = {item["document"] for item in response.data}
        self.assertIn(self.document_a.id, doc_ids)
        self.assertNotIn(self.document_b.id, doc_ids)

    def test_document_chunks_list_is_tenant_scoped(self):
        response = self.client.get("/api/v1/documents/document-chunks/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        version_ids = {item["document_version"] for item in response.data}
        self.assertIn(self.version_a.id, version_ids)
        self.assertNotIn(self.version_b.id, version_ids)

    def test_document_create_rejects_outside_tenant_project(self):
        payload = {"project": str(self.project_b.id), "title": "Leak Attempt", "state": "draft"}
        response = self.client.post("/api/v1/documents/documents/", payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
