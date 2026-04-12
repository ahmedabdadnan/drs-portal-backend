from rest_framework.response import Response
from rest_framework.views import APIView
from apps.users.api_permissions import HasCodePermission


class IngestionStatusView(APIView):
    permission_classes = [HasCodePermission]
    permission_code = "ingestion.status.read"

    def get(self, request):
        # Platform-global health: same payload for every authorized caller (not tenant-filtered).
        return Response(
            {
                "status": "ok",
                "ok": True,
                "component": "ingestion",
                "scope": "platform",
            }
        )
