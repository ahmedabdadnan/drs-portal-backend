import httpx
from celery import shared_task
from django.db.models import F

from apps.ai_config.models import ModelProvider, OrchestratorConfig
from apps.ai_config.services.sync import OrchestratorSyncService


@shared_task
def sync_pending_agents():
    return OrchestratorSyncService.sync_all_pending()


@shared_task
def check_provider_health():
    for provider in ModelProvider.objects.filter(is_available=True, health_check_url__isnull=False).exclude(health_check_url=""):
        try:
            resp = httpx.get(provider.health_check_url, timeout=5.0)
            if resp.status_code == 200:
                provider.mark_healthy()
            else:
                provider.mark_unhealthy()
        except Exception:
            provider.mark_unhealthy()


@shared_task
def reset_monthly_token_budgets():
    OrchestratorConfig.objects.all().update(monthly_tokens_used=0)


@shared_task
def increment_token_usage(company_id: str, tokens: int):
    OrchestratorConfig.objects.filter(company_id=company_id).update(monthly_tokens_used=F("monthly_tokens_used") + tokens)
