from __future__ import annotations

from django import forms

from apps.ingestion.models import DataSource, SecretVaultEntry
from apps.ingestion.security.crypto import encrypt_payload
from apps.ingestion.source_schema import validate_omit_filters, validate_source_config


class DataSourceAdminForm(forms.ModelForm):
    # Email GUI fields
    email_host = forms.CharField(required=False)
    email_port = forms.IntegerField(required=False, min_value=1)
    email_protocol = forms.ChoiceField(required=False, choices=[("imap", "IMAP"), ("graph_api", "Graph API")])
    email_ssl_mode = forms.ChoiceField(required=False, choices=[("ssl", "SSL/TLS"), ("starttls", "STARTTLS"), ("none", "None")])
    email_auth_mode = forms.ChoiceField(required=False, choices=[("password", "Username/Password"), ("oauth2", "OAuth2")])
    email_username = forms.CharField(required=False)
    email_folders_csv = forms.CharField(required=False, help_text="Comma-separated folders, e.g. INBOX,Invoices")
    email_lookback_days = forms.IntegerField(required=False, min_value=1, initial=30)
    email_batch_size = forms.IntegerField(required=False, min_value=1, initial=200)
    email_include_attachments = forms.BooleanField(required=False, initial=True)
    email_cursor_strategy = forms.CharField(required=False, initial="timestamp")
    email_realtime_enabled = forms.BooleanField(required=False, initial=False)

    # WhatsApp GUI fields
    whatsapp_workspace_id = forms.CharField(required=False)
    whatsapp_group_ids_csv = forms.CharField(required=False, help_text="Comma-separated group ids")
    whatsapp_include_media = forms.BooleanField(required=False, initial=True)
    whatsapp_batch_size = forms.IntegerField(required=False, min_value=1, initial=200)
    whatsapp_media_ocr = forms.BooleanField(required=False, initial=False)
    whatsapp_cursor_strategy = forms.CharField(required=False, initial="timestamp")
    whatsapp_realtime_enabled = forms.BooleanField(required=False, initial=False)

    # Vault input fields
    vault_username = forms.CharField(required=False)
    vault_password = forms.CharField(required=False, widget=forms.PasswordInput(render_value=False))
    vault_token = forms.CharField(required=False, widget=forms.PasswordInput(render_value=False))

    # Omit filter GUI fields
    omit_sender_domains_csv = forms.CharField(required=False, help_text="Comma-separated email domains to ignore")
    omit_sender_emails_csv = forms.CharField(required=False, help_text="Comma-separated sender emails to ignore")
    omit_subject_contains_csv = forms.CharField(required=False, help_text="Comma-separated subject patterns to ignore")
    omit_group_ids_csv = forms.CharField(required=False, help_text="Comma-separated WhatsApp group IDs to ignore")

    class Meta:
        model = DataSource
        fields = (
            "company",
            "name",
            "source_type",
            "status",
            "sync_mode",
            "credentials_ref",
            "last_synced_at",
        )
        widgets = {"credentials_ref": forms.TextInput(attrs={"readonly": "readonly"})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        instance = self.instance if self.instance and self.instance.pk else None
        if not instance:
            return
        cfg = instance.config or {}
        if instance.source_type == DataSource.Type.EMAIL:
            self.initial.update(
                {
                    "email_host": cfg.get("connection", {}).get("host", ""),
                    "email_port": cfg.get("connection", {}).get("port"),
                    "email_protocol": cfg.get("connection", {}).get("protocol", "imap"),
                    "email_ssl_mode": cfg.get("connection", {}).get("ssl_mode", "ssl"),
                    "email_auth_mode": cfg.get("auth", {}).get("mode", "password"),
                    "email_username": cfg.get("auth", {}).get("username_ref", ""),
                    "email_folders_csv": ",".join(cfg.get("scope", {}).get("folders", [])),
                    "email_lookback_days": cfg.get("scope", {}).get("lookback_days", 30),
                    "email_batch_size": cfg.get("ingestion", {}).get("batch_size", 200),
                    "email_include_attachments": cfg.get("ingestion", {}).get("include_attachments", True),
                    "email_cursor_strategy": cfg.get("sync", {}).get("cursor_strategy", "timestamp"),
                    "email_realtime_enabled": cfg.get("sync", {}).get("realtime_enabled", False),
                }
            )
        elif instance.source_type == DataSource.Type.WHATSAPP:
            self.initial.update(
                {
                    "whatsapp_workspace_id": cfg.get("tenant", {}).get("workspace_id", ""),
                    "whatsapp_group_ids_csv": ",".join(cfg.get("scope", {}).get("group_ids", [])),
                    "whatsapp_include_media": cfg.get("scope", {}).get("include_media", True),
                    "whatsapp_batch_size": cfg.get("ingestion", {}).get("batch_size", 200),
                    "whatsapp_media_ocr": cfg.get("ingestion", {}).get("media_ocr", False),
                    "whatsapp_cursor_strategy": cfg.get("sync", {}).get("cursor_strategy", "timestamp"),
                    "whatsapp_realtime_enabled": cfg.get("sync", {}).get("realtime_enabled", False),
                }
            )

    def clean(self):
        cleaned = super().clean()
        source_type = cleaned.get("source_type")
        config = {}
        if source_type == DataSource.Type.EMAIL:
            config = {
                "connection": {
                    "host": cleaned.get("email_host"),
                    "port": cleaned.get("email_port"),
                    "protocol": cleaned.get("email_protocol"),
                    "ssl_mode": cleaned.get("email_ssl_mode"),
                },
                "auth": {
                    "mode": cleaned.get("email_auth_mode"),
                    "username_ref": cleaned.get("email_username"),
                },
                "scope": {
                    "folders": [x.strip() for x in (cleaned.get("email_folders_csv") or "").split(",") if x.strip()],
                    "lookback_days": cleaned.get("email_lookback_days") or 30,
                },
                "ingestion": {
                    "batch_size": cleaned.get("email_batch_size") or 200,
                    "include_attachments": bool(cleaned.get("email_include_attachments")),
                },
                "sync": {
                    "cursor_strategy": cleaned.get("email_cursor_strategy") or "timestamp",
                    "realtime_enabled": bool(cleaned.get("email_realtime_enabled")),
                },
            }
        elif source_type == DataSource.Type.WHATSAPP:
            config = {
                "tenant": {"workspace_id": cleaned.get("whatsapp_workspace_id")},
                "scope": {
                    "group_ids": [x.strip() for x in (cleaned.get("whatsapp_group_ids_csv") or "").split(",") if x.strip()],
                    "include_media": bool(cleaned.get("whatsapp_include_media")),
                },
                "ingestion": {"batch_size": cleaned.get("whatsapp_batch_size") or 200, "media_ocr": bool(cleaned.get("whatsapp_media_ocr"))},
                "sync": {
                    "cursor_strategy": cleaned.get("whatsapp_cursor_strategy") or "timestamp",
                    "realtime_enabled": bool(cleaned.get("whatsapp_realtime_enabled")),
                },
            }

        omit_filters = []
        for value in [x.strip().lower() for x in (cleaned.get("omit_sender_domains_csv") or "").split(",") if x.strip()]:
            omit_filters.append({"kind": "sender_domain", "operator": "equals", "value": value, "enabled": True, "reason": "admin_rule"})
        for value in [x.strip().lower() for x in (cleaned.get("omit_sender_emails_csv") or "").split(",") if x.strip()]:
            omit_filters.append({"kind": "sender_email", "operator": "equals", "value": value, "enabled": True, "reason": "admin_rule"})
        for value in [x.strip() for x in (cleaned.get("omit_subject_contains_csv") or "").split(",") if x.strip()]:
            omit_filters.append({"kind": "subject_contains", "operator": "contains", "value": value, "enabled": True, "reason": "admin_rule"})
        for value in [x.strip() for x in (cleaned.get("omit_group_ids_csv") or "").split(",") if x.strip()]:
            omit_filters.append({"kind": "group_id", "operator": "equals", "value": value, "enabled": True, "reason": "admin_rule"})

        cleaned["config"] = validate_source_config(source_type, config or {})
        cleaned["omit_filters"] = validate_omit_filters(omit_filters)
        cleaned["vault_credentials_payload"] = {
            "username": cleaned.get("vault_username"),
            "password": cleaned.get("vault_password"),
            "token": cleaned.get("vault_token"),
        }
        return cleaned


class SecretVaultEntryAdminForm(forms.ModelForm):
    credential_username = forms.CharField(required=False)
    credential_password = forms.CharField(required=False, widget=forms.PasswordInput(render_value=False))
    credential_token = forms.CharField(required=False, widget=forms.PasswordInput(render_value=False))

    class Meta:
        model = SecretVaultEntry
        fields = ("company", "secret_type", "metadata")

    def clean(self):
        cleaned = super().clean()
        payload = {}
        for key, field_name in (
            ("username", "credential_username"),
            ("password", "credential_password"),
            ("token", "credential_token"),
        ):
            value = cleaned.get(field_name)
            if value:
                payload[key] = value
        if not payload and not self.instance.pk:
            raise forms.ValidationError("Provide at least one credential field (username, password, or token).")
        cleaned["credential_payload"] = payload
        return cleaned

    def save(self, commit=True):
        obj = super().save(commit=False)
        payload = self.cleaned_data.get("credential_payload") or {}
        if payload:
            nonce, ciphertext = encrypt_payload(payload)
            obj.provider = "internal"
            obj.key_version = obj.key_version or 1
            obj.nonce = nonce
            obj.ciphertext = ciphertext
        if commit:
            obj.save()
        return obj
