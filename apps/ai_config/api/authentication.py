import logging

from django.conf import settings
from django.utils.crypto import constant_time_compare
from rest_framework import authentication, exceptions

logger = logging.getLogger(__name__)


def _client_meta(request):
    return {
        "path": request.path,
        "remote_addr": request.META.get("REMOTE_ADDR", ""),
        "forwarded_for": (request.META.get("HTTP_X_FORWARDED_FOR") or "").split(",")[0].strip() or None,
    }


class InternalServiceTokenAuthentication(authentication.BaseAuthentication):
    keyword = "Bearer"

    def authenticate_header(self, request):
        # Required so DRF returns 401 (not 403) on AuthenticationFailed; see BaseAuthentication.authenticate_header.
        return f'{self.keyword} realm="orchestrator-internal"'

    def _expected_tokens(self):
        legacy_single = getattr(settings, "ORCHESTRATOR_INTERNAL_TOKEN", None)
        configured = getattr(settings, "ORCHESTRATOR_INTERNAL_TOKENS", None) or []
        expected_tokens = [t for t in configured if t]
        if legacy_single:
            expected_tokens.append(legacy_single)
        return expected_tokens

    def authenticate(self, request):
        auth = request.META.get("HTTP_AUTHORIZATION", "")
        prefix = f"{self.keyword} "
        meta = _client_meta(request)
        if not auth.startswith(prefix):
            logger.warning("internal_service_auth_failed", extra={**meta, "reason": "missing_bearer"})
            raise exceptions.AuthenticationFailed("Missing internal bearer token.")
        token = auth[len(prefix):].strip()
        if not token:
            logger.warning("internal_service_auth_failed", extra={**meta, "reason": "empty_token"})
            raise exceptions.AuthenticationFailed("Missing internal bearer token.")
        min_len = int(getattr(settings, "ORCHESTRATOR_INTERNAL_TOKEN_MIN_LENGTH", 12) or 0)
        if min_len and len(token) < min_len:
            logger.warning("internal_service_auth_failed", extra={**meta, "reason": "token_too_short"})
            raise exceptions.AuthenticationFailed("Invalid internal bearer token.")
        expected_tokens = self._expected_tokens()
        if not expected_tokens or not any(constant_time_compare(token, expected) for expected in expected_tokens):
            logger.warning("internal_service_auth_failed", extra={**meta, "reason": "invalid_token"})
            raise exceptions.AuthenticationFailed("Invalid internal bearer token.")
        return (None, None)
