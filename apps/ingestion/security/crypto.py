from __future__ import annotations

import base64
import hashlib
import json
import os

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

try:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
except Exception as exc:  # pragma: no cover
    AESGCM = None
    IMPORT_ERROR = exc


def _master_key() -> bytes:
    key = getattr(settings, "INGESTION_VAULT_MASTER_KEY", None) or os.environ.get("INGESTION_VAULT_MASTER_KEY")
    if not key:
        raise ImproperlyConfigured("INGESTION_VAULT_MASTER_KEY must be configured.")
    return hashlib.sha256(key.encode("utf-8")).digest()


def encrypt_payload(payload: dict) -> tuple[str, str]:
    if AESGCM is None:  # pragma: no cover
        raise ImproperlyConfigured(f"cryptography package required for vault encryption: {IMPORT_ERROR}")
    plaintext = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    nonce = os.urandom(12)
    aes = AESGCM(_master_key())
    ciphertext = aes.encrypt(nonce, plaintext, None)
    return base64.b64encode(nonce).decode("utf-8"), base64.b64encode(ciphertext).decode("utf-8")


def decrypt_payload(nonce_b64: str, ciphertext_b64: str) -> dict:
    if AESGCM is None:  # pragma: no cover
        raise ImproperlyConfigured(f"cryptography package required for vault encryption: {IMPORT_ERROR}")
    nonce = base64.b64decode(nonce_b64.encode("utf-8"))
    ciphertext = base64.b64decode(ciphertext_b64.encode("utf-8"))
    aes = AESGCM(_master_key())
    plaintext = aes.decrypt(nonce, ciphertext, None)
    return json.loads(plaintext.decode("utf-8"))
