from rest_framework import authentication, exceptions
from django.conf import settings


class InternalServiceTokenAuthentication(authentication.BaseAuthentication):
    keyword = "Bearer"

    def authenticate(self, request):
        auth = request.META.get("HTTP_AUTHORIZATION", "")
        prefix = f"{self.keyword} "
        if not auth.startswith(prefix):
            raise exceptions.AuthenticationFailed("Missing internal bearer token.")
        token = auth[len(prefix):].strip()
        expected = getattr(settings, "ORCHESTRATOR_INTERNAL_TOKEN", None)
        if not expected or token != expected:
            raise exceptions.AuthenticationFailed("Invalid internal bearer token.")
        return (None, None)
