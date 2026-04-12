from django.conf import settings
from rest_framework.throttling import SimpleRateThrottle


class InternalAiConfigThrottle(SimpleRateThrottle):
    """Rate limit internal ai_config service routes by caller IP (Bearer auth has no user principal)."""

    scope = "internal_ai_config"

    def get_rate(self):
        rate = getattr(settings, "INTERNAL_AI_CONFIG_THROTTLE_RATE", "3000/min")
        if rate is None or str(rate).lower() in ("", "none", "off", "0"):
            return None
        return str(rate)

    def get_cache_key(self, request, view):
        if self.get_rate() is None:
            return None
        return self.cache_format % {"scope": self.scope, "ident": self.get_ident(request)}
