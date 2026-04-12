import httpx
from django.conf import settings
from django.db.models import Q

from apps.ai_config.enums import SyncStatus
from apps.ai_config.models import AgentDefinition, ModelProvider, ModelRegistration, OrchestratorConfig
from apps.ai_config.api.serializers import AgentDefinitionSerializer, OrchestratorBundleSerializer


class OrchestratorSyncService:
    @staticmethod
    def build_bundle(company) -> dict:
        providers = ModelProvider.objects.filter(company=company, is_available=True)
        models = ModelRegistration.objects.filter(company=company, is_available=True)
        config = OrchestratorConfig.objects.get(company=company)
        agents = AgentDefinition.objects.filter(
            state="active",
        ).filter(
            Q(company=company)
            | Q(availability="all_companies")
            | Q(availability="selected_companies", available_companies=company)
        ).distinct()
        return OrchestratorBundleSerializer(
            {
                "company": company,
                "providers": providers,
                "models": models,
                "orchestrator_config": config,
                "agents": agents,
            }
        ).data

    @staticmethod
    def push_full_bundle(company) -> None:
        bundle = OrchestratorSyncService.build_bundle(company)
        resp = httpx.post(
            f"{settings.ORCHESTRATOR_URL}/internal/config/sync",
            json=bundle,
            headers={"Authorization": f"Bearer {settings.ORCHESTRATOR_INTERNAL_TOKEN}"},
            timeout=10.0,
        )
        resp.raise_for_status()

    @staticmethod
    def push_agent(agent: AgentDefinition) -> None:
        try:
            resp = httpx.post(
                f"{settings.ORCHESTRATOR_URL}/internal/agents/sync",
                json=AgentDefinitionSerializer(agent).data,
                headers={"Authorization": f"Bearer {settings.ORCHESTRATOR_INTERNAL_TOKEN}"},
                timeout=10.0,
            )
            resp.raise_for_status()
            agent.mark_synced()
        except Exception as exc:
            agent.mark_sync_failed(str(exc))
            raise

    @staticmethod
    def sync_all_pending() -> dict:
        pending = AgentDefinition.objects.filter(sync_status=SyncStatus.PENDING, state="active")
        out = {"synced": 0, "failed": 0}
        for agent in pending:
            try:
                OrchestratorSyncService.push_agent(agent)
                out["synced"] += 1
            except Exception:
                out["failed"] += 1
        return out
