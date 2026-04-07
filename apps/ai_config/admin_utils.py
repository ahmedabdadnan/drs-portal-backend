from apps.ai_config.models import AgentDefinition
from apps.ai_config.enums import SyncStatus


def get_pending_sync_badge(request):
    qs = AgentDefinition.objects.filter(sync_status=SyncStatus.PENDING)
    if not request.user.is_superuser:
        membership = request.user.company_memberships.filter(state="active").first()
        if not membership:
            return 0
        qs = qs.filter(company_id=membership.company_id)
    return qs.count()
