from django.db import models
from django.utils.translation import gettext_lazy as _


class ProviderType(models.TextChoices):
    OLLAMA = "ollama", _("Ollama")
    AZURE_OPENAI = "azure_openai", _("Azure OpenAI")
    OPENAI_COMPATIBLE = "openai_compatible", _("OpenAI Compatible")
    CUSTOM = "custom", _("Custom")


class HealthStatus(models.TextChoices):
    HEALTHY = "healthy", _("Healthy")
    UNHEALTHY = "unhealthy", _("Unhealthy")
    UNKNOWN = "unknown", _("Unknown")


class ModelType(models.TextChoices):
    CHAT = "chat", _("Chat")
    EMBEDDING = "embedding", _("Embedding")


class AgentState(models.TextChoices):
    ACTIVE = "active", _("Active")
    DISABLED = "disabled", _("Disabled")
    ARCHIVED = "archived", _("Archived")


class SyncStatus(models.TextChoices):
    PENDING = "pending", _("Pending")
    SYNCED = "synced", _("Synced")
    FAILED = "failed", _("Failed")


class AgentAvailability(models.TextChoices):
    COMPANY_ONLY = "company_only", _("Company Only")
    SELECTED_COMPANIES = "selected_companies", _("Selected Companies")
    ALL_COMPANIES = "all_companies", _("All Companies")
