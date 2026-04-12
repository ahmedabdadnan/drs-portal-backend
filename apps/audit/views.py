from rest_framework.response import Response
from rest_framework.views import APIView
from apps.users.api_permissions import HasCodePermission


class AuditStatusView(APIView):
    permission_classes = [HasCodePermission]
    permission_code = "audit.status.read"

    def get(self, request):
        # Platform-global health: same payload for every authorized caller (not tenant-filtered).
        return Response(
            {
                "status": "ok",
                "ok": True,
                "component": "audit",
                "scope": "platform",
            }
        )
