from __future__ import annotations

from abc import ABC, abstractmethod

from django.utils import timezone

from apps.ingestion.events import emit_event
from apps.ingestion.models import SecretVaultEntry
from apps.ingestion.security.crypto import decrypt_payload, encrypt_payload


class SecretProvider(ABC):
    @abstractmethod
    def put(self, company, payload: dict, actor=None, metadata: dict | None = None) -> str:
        raise NotImplementedError

    @abstractmethod
    def get(self, ref: str) -> dict:
        raise NotImplementedError

    @abstractmethod
    def rotate(self, ref: str, payload: dict, actor=None) -> str:
        raise NotImplementedError


class InternalDbSecretProvider(SecretProvider):
    scheme = "vault://internal"

    def put(self, company, payload: dict, actor=None, metadata: dict | None = None) -> str:
        nonce, ciphertext = encrypt_payload(payload)
        entry = SecretVaultEntry.objects.create(
            company=company,
            nonce=nonce,
            ciphertext=ciphertext,
            key_version=1,
            metadata=metadata or {},
            created_by=actor,
        )
        ref = f"{self.scheme}/{entry.id}#v{entry.key_version}"
        emit_event("ingestion.vault.created", {"vault_id": str(entry.id), "company_id": str(company.id), "ref": ref})
        return ref

    def get(self, ref: str) -> dict:
        entry = self._resolve_entry(ref)
        payload = decrypt_payload(entry.nonce, entry.ciphertext)
        emit_event("ingestion.vault.resolved", {"vault_id": str(entry.id), "company_id": str(entry.company_id)})
        return payload

    def rotate(self, ref: str, payload: dict, actor=None) -> str:
        entry = self._resolve_entry(ref)
        nonce, ciphertext = encrypt_payload(payload)
        entry.key_version += 1
        entry.nonce = nonce
        entry.ciphertext = ciphertext
        entry.rotated_at = timezone.now()
        entry.save(update_fields=["key_version", "nonce", "ciphertext", "rotated_at", "updated_at"])
        rotated_ref = f"{self.scheme}/{entry.id}#v{entry.key_version}"
        emit_event(
            "ingestion.vault.rotated",
            {"vault_id": str(entry.id), "company_id": str(entry.company_id), "ref": rotated_ref, "actor": str(actor.id) if actor else None},
        )
        return rotated_ref

    def _resolve_entry(self, ref: str) -> SecretVaultEntry:
        prefix = f"{self.scheme}/"
        if not ref.startswith(prefix):
            raise ValueError("Unsupported internal vault ref.")
        raw = ref[len(prefix):]
        secret_id = raw.split("#", 1)[0]
        return SecretVaultEntry.objects.get(pk=secret_id)


class ExternalSecretProvider(SecretProvider):
    def put(self, company, payload: dict, actor=None, metadata: dict | None = None) -> str:
        raise NotImplementedError("External secret provider is not enabled yet.")

    def get(self, ref: str) -> dict:
        raise NotImplementedError("External secret provider is not enabled yet.")

    def rotate(self, ref: str, payload: dict, actor=None) -> str:
        raise NotImplementedError("External secret provider is not enabled yet.")
