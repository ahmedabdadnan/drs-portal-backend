from django.test import override_settings
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from apps.ai_config.encryption import decrypt_value, encrypt_value
from apps.ai_config.models import AgentDefinition, ModelProvider, ModelRegistration, OrchestratorConfig, OrchestratorRequestLog
from apps.ai_config.services.sync import OrchestratorSyncService
from apps.companies.models import Company
from apps.users.models import User


class AIConfigTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="ai_cfg", email="ai_cfg@test.com", password="pass1234")
        self.company = Company.objects.create(
            name="AI Config Co",
            code="AICFG",
            primary_contact_name="Contact",
            primary_contact_email="contact@ai.test",
            billing_email="billing@ai.test",
        )
        self.provider = ModelProvider.objects.create(
            company=self.company,
            slug="ollama-local",
            name="Ollama Local",
            provider_type="ollama",
            base_url="http://ollama.default.svc:11434",
            is_available=True,
            last_health_status="unknown",
        )
        self.chat_model = ModelRegistration.objects.create(
            company=self.company,
            provider=self.provider,
            model_id="qwen2.5:7b",
            display_name="Qwen 2.5 7B",
            model_type="chat",
            context_window=8192,
            max_output_tokens=4096,
        )
        self.embed_model = ModelRegistration.objects.create(
            company=self.company,
            provider=self.provider,
            model_id="nomic-embed-text",
            display_name="Nomic Embed Text",
            model_type="embedding",
            context_window=8192,
        )
        self.config = OrchestratorConfig.objects.create(
            company=self.company,
            classifier_model=self.chat_model,
            default_embedding_model=self.embed_model,
            synthesizer_model=self.chat_model,
        )
        self.agent = AgentDefinition.objects.create(
            company=self.company,
            slug="finance",
            name="Finance Agent",
            domain="finance",
            system_prompt="You are a finance assistant.",
            chat_model=self.chat_model,
            embedding_model=self.embed_model,
            vector_collection="aicfg-finance",
            sync_status="pending",
            state="active",
        )
        self.company_b = Company.objects.create(
            name="Other Co",
            code="OTHERCO",
            primary_contact_name="Contact",
            primary_contact_email="contact@other.test",
            billing_email="billing@other.test",
        )
        self.provider_b = ModelProvider.objects.create(
            company=self.company_b,
            slug="ollama-b",
            name="Ollama B",
            provider_type="ollama",
            base_url="http://ollama.default.svc:11434",
            is_available=True,
            last_health_status="unknown",
        )
        self.chat_model_b = ModelRegistration.objects.create(
            company=self.company_b,
            provider=self.provider_b,
            model_id="qwen2.5:7b",
            display_name="Qwen 2.5 7B",
            model_type="chat",
            context_window=8192,
            max_output_tokens=4096,
        )
        self.embed_model_b = ModelRegistration.objects.create(
            company=self.company_b,
            provider=self.provider_b,
            model_id="nomic-embed-text",
            display_name="Nomic Embed Text",
            model_type="embedding",
            context_window=8192,
        )
        self.config_b = OrchestratorConfig.objects.create(
            company=self.company_b,
            classifier_model=self.chat_model_b,
            default_embedding_model=self.embed_model_b,
            synthesizer_model=self.chat_model_b,
        )

    def test_encryption_roundtrip(self):
        ciphertext = encrypt_value("secret-key")
        self.assertNotEqual(ciphertext, "secret-key")
        self.assertEqual(decrypt_value(ciphertext), "secret-key")

    def test_bundle_build_contains_required_keys(self):
        bundle = OrchestratorSyncService.build_bundle(self.company)
        self.assertEqual(str(bundle["company_id"]), str(self.company.id))
        self.assertIn("providers", bundle)
        self.assertIn("models", bundle)
        self.assertIn("orchestrator_config", bundle)
        self.assertIn("agents", bundle)

    def test_bundle_includes_agents_shared_to_company(self):
        all_companies_agent = AgentDefinition.objects.create(
            company=self.company,
            slug="global-agent",
            name="Global Agent",
            domain="general",
            system_prompt="You are a global assistant.",
            chat_model=self.chat_model,
            embedding_model=self.embed_model,
            vector_collection="global",
            sync_status="pending",
            state="active",
            availability="all_companies",
        )
        selected_agent = AgentDefinition.objects.create(
            company=self.company,
            slug="selected-agent",
            name="Selected Agent",
            domain="general",
            system_prompt="You are a selected assistant.",
            chat_model=self.chat_model,
            embedding_model=self.embed_model,
            vector_collection="selected",
            sync_status="pending",
            state="active",
            availability="selected_companies",
        )
        selected_agent.available_companies.add(self.company_b)
        bundle = OrchestratorSyncService.build_bundle(self.company_b)
        slugs = {item["slug"] for item in bundle["agents"]}
        self.assertIn(all_companies_agent.slug, slugs)
        self.assertIn(selected_agent.slug, slugs)

    def test_agent_set_default(self):
        self.agent.set_as_default(actor=self.user)
        self.agent.refresh_from_db()
        self.assertTrue(self.agent.is_default)
        self.assertEqual(self.agent.sync_status, "pending")

    def test_internal_api_telemetry_and_token_version(self):
        headers = {"HTTP_AUTHORIZATION": "Bearer dev-internal-token"}
        payload = {
            "id": "6e5fd427-0249-4f4a-8f0c-76c6082b16fe",
            "company": str(self.company.id),
            "user": str(self.user.id),
            "timestamp": timezone.now().isoformat(),
            "classified_intent": "question",
        }
        telemetry = self.client.post("/api/v1/ai-config/telemetry/", payload, format="json", **headers)
        self.assertEqual(telemetry.status_code, status.HTTP_201_CREATED)
        self.assertEqual(OrchestratorRequestLog.objects.count(), 1)
        token_resp = self.client.get(f"/api/v1/ai-config/token-version/{self.user.id}/", **headers)
        self.assertEqual(token_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(token_resp.data["token_version"], self.user.token_version)


class InternalServiceAuthHardeningTests(APITestCase):
    """Phase 5: internal bearer auth failure paths and consistent protection on all ai_config internal routes."""

    def setUp(self):
        self.user = User.objects.create_user(username="int_auth", email="int@test.com", password="pass1234")
        self.company = Company.objects.create(
            name="Auth Co",
            code="AUTHCO",
            primary_contact_name="Contact",
            primary_contact_email="contact@auth.test",
            billing_email="billing@auth.test",
        )

    def test_internal_routes_reject_without_bearer(self):
        bundle = self.client.get(f"/api/v1/ai-config/orchestrator-bundle/{self.company.id}/")
        self.assertEqual(bundle.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertIn("Bearer", bundle.headers.get("WWW-Authenticate", ""))
        telem = self.client.post("/api/v1/ai-config/telemetry/", {}, format="json")
        self.assertEqual(telem.status_code, status.HTTP_401_UNAUTHORIZED)
        batch = self.client.post("/api/v1/ai-config/telemetry/batch/", [], format="json")
        self.assertEqual(batch.status_code, status.HTTP_401_UNAUTHORIZED)
        ver = self.client.get(f"/api/v1/ai-config/token-version/{self.user.id}/")
        self.assertEqual(ver.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_internal_routes_reject_wrong_token(self):
        headers = {"HTTP_AUTHORIZATION": "Bearer not-the-configured-secret"}
        r = self.client.get(f"/api/v1/ai-config/orchestrator-bundle/{self.company.id}/", **headers)
        self.assertEqual(r.status_code, status.HTTP_401_UNAUTHORIZED)

    @override_settings(ORCHESTRATOR_INTERNAL_TOKEN_MIN_LENGTH=20)
    def test_internal_rejects_short_token_when_min_length_enforced(self):
        headers = {"HTTP_AUTHORIZATION": "Bearer short"}
        r = self.client.get(f"/api/v1/ai-config/orchestrator-bundle/{self.company.id}/", **headers)
        self.assertEqual(r.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_auth_failure_emits_warning_log(self):
        with self.assertLogs("apps.ai_config.api.authentication", level="WARNING") as captured:
            self.client.get(f"/api/v1/ai-config/orchestrator-bundle/{self.company.id}/")
        self.assertTrue(any("internal_service_auth_failed" in r.getMessage() for r in captured.records))
        self.assertTrue(any(getattr(r, "reason", None) == "missing_bearer" for r in captured.records))
