import uuid

from django.conf import settings
from django.contrib.postgres.fields import ArrayField
from django.core.exceptions import ValidationError
from django.db import models, transaction
from django.db.models import F, Q
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.ai_config.enums import AgentAvailability, AgentState, HealthStatus, ModelType, ProviderType, SyncStatus
from apps.ai_config.exceptions import AgentAlreadyDefaultError, BudgetExceededError, ModelTypeMismatchError
from apps.ingestion.events import emit_event


class BaseEntity(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class ModelProvider(BaseEntity):
    company = models.ForeignKey("companies.Company", on_delete=models.PROTECT, related_name="ai_model_providers")
    slug = models.SlugField(max_length=50)
    name = models.CharField(max_length=150)
    provider_type = models.CharField(max_length=30, choices=ProviderType.choices)
    base_url = models.CharField(max_length=500)
    api_key_encrypted = models.TextField(null=True, blank=True)
    api_version = models.CharField(max_length=30, null=True, blank=True)
    extra_headers = models.JSONField(default=dict, blank=True)
    is_available = models.BooleanField(default=True)
    health_check_url = models.CharField(max_length=500, null=True, blank=True)
    last_health_check_at = models.DateTimeField(null=True, blank=True)
    last_health_status = models.CharField(max_length=20, choices=HealthStatus.choices, null=True, blank=True)
    notes = models.TextField(null=True, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)

    class Meta:
        verbose_name = _("Model Provider")
        verbose_name_plural = _("Model Providers")
        constraints = [models.UniqueConstraint(fields=["company", "slug"], name="uq_ai_provider_company_slug")]
        indexes = [
            models.Index(fields=["company", "provider_type"]),
            models.Index(fields=["company", "is_available"]),
        ]

    def mark_healthy(self, checked_at=None):
        self.last_health_status = HealthStatus.HEALTHY
        self.last_health_check_at = checked_at or timezone.now()
        self.save(update_fields=["last_health_status", "last_health_check_at", "updated_at"])

    def mark_unhealthy(self, checked_at=None):
        self.last_health_status = HealthStatus.UNHEALTHY
        self.last_health_check_at = checked_at or timezone.now()
        self.save(update_fields=["last_health_status", "last_health_check_at", "updated_at"])

    def disable(self, actor=None, reason=None):
        self.is_available = False
        self.save(update_fields=["is_available", "updated_at"])
        emit_event("ai_config.provider.disabled", {"provider_id": str(self.id), "actor_id": str(actor.id) if actor else None, "reason": reason})

    def enable(self, actor=None):
        self.is_available = True
        self.save(update_fields=["is_available", "updated_at"])
        emit_event("ai_config.provider.enabled", {"provider_id": str(self.id), "actor_id": str(actor.id) if actor else None})


class ModelRegistration(BaseEntity):
    company = models.ForeignKey("companies.Company", on_delete=models.PROTECT, related_name="ai_model_registrations")
    provider = models.ForeignKey(ModelProvider, on_delete=models.PROTECT, related_name="models")
    model_id = models.CharField(max_length=120)
    display_name = models.CharField(max_length=150)
    model_type = models.CharField(max_length=20, choices=ModelType.choices)
    context_window = models.PositiveIntegerField(null=True, blank=True)
    max_output_tokens = models.PositiveIntegerField(null=True, blank=True)
    supports_streaming = models.BooleanField(default=True)
    supports_function_calling = models.BooleanField(default=False)
    cost_per_1k_input_tokens = models.DecimalField(max_digits=10, decimal_places=6, null=True, blank=True)
    cost_per_1k_output_tokens = models.DecimalField(max_digits=10, decimal_places=6, null=True, blank=True)
    is_available = models.BooleanField(default=True)
    capabilities_tags = ArrayField(models.CharField(max_length=100), default=list, blank=True)
    notes = models.TextField(null=True, blank=True)

    class Meta:
        verbose_name = _("Model Registration")
        verbose_name_plural = _("Model Registrations")
        constraints = [models.UniqueConstraint(fields=["provider", "model_id"], name="uq_ai_model_provider_modelid")]
        indexes = [
            models.Index(fields=["company", "model_type", "is_available"]),
            models.Index(fields=["provider", "model_type"]),
        ]


class OrchestratorConfig(BaseEntity):
    company = models.OneToOneField("companies.Company", on_delete=models.CASCADE, related_name="orchestrator_config")

    classifier_model = models.ForeignKey(ModelRegistration, on_delete=models.PROTECT, related_name="classifier_configs")
    classifier_prompt_override = models.TextField(null=True, blank=True)
    classifier_temperature = models.FloatField(default=0.1)
    classifier_max_tokens = models.PositiveIntegerField(default=200)

    default_embedding_model = models.ForeignKey(ModelRegistration, on_delete=models.PROTECT, related_name="default_embedding_configs")
    synthesizer_model = models.ForeignKey(ModelRegistration, on_delete=models.PROTECT, related_name="synthesizer_configs")
    synthesizer_temperature = models.FloatField(default=0.2)

    max_tokens_per_request = models.PositiveIntegerField(default=4096)
    max_agents_per_request = models.PositiveSmallIntegerField(default=3)
    rate_limit_per_user_per_min = models.PositiveIntegerField(default=30)
    rate_limit_per_company_per_min = models.PositiveIntegerField(default=200)
    monthly_token_budget = models.PositiveIntegerField(null=True, blank=True)
    monthly_tokens_used = models.PositiveIntegerField(default=0)
    budget_alert_threshold_pct = models.PositiveSmallIntegerField(default=80)

    default_retrieval_top_k = models.PositiveSmallIntegerField(default=5)
    default_score_threshold = models.FloatField(default=0.7)
    graph_enrichment_enabled = models.BooleanField(default=True)

    streaming_enabled = models.BooleanField(default=True)
    telemetry_enabled = models.BooleanField(default=True)
    fallback_response = models.TextField(
        default="I don't have enough information to answer that question based on the available documents."
    )
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)

    class Meta:
        verbose_name = _("Orchestrator Config")
        verbose_name_plural = _("Orchestrator Configs")

    @classmethod
    def get_or_create_default(cls, company):
        return cls.objects.get_or_create(
            company=company,
            defaults={
                "classifier_model": ModelRegistration.objects.filter(company=company, model_type=ModelType.CHAT, is_available=True).first(),
                "default_embedding_model": ModelRegistration.objects.filter(
                    company=company, model_type=ModelType.EMBEDDING, is_available=True
                ).first(),
                "synthesizer_model": ModelRegistration.objects.filter(company=company, model_type=ModelType.CHAT, is_available=True).first(),
            },
        )[0]

    def clean(self):
        if self.classifier_model and self.classifier_model.model_type != ModelType.CHAT:
            raise ModelTypeMismatchError("classifier_model must be a chat model.")
        if self.default_embedding_model and self.default_embedding_model.model_type != ModelType.EMBEDDING:
            raise ModelTypeMismatchError("default_embedding_model must be an embedding model.")
        if self.synthesizer_model and self.synthesizer_model.model_type != ModelType.CHAT:
            raise ModelTypeMismatchError("synthesizer_model must be a chat model.")
        super().clean()

    def update_config(self, actor, **kwargs):
        for k, v in kwargs.items():
            setattr(self, k, v)
        self.updated_by = actor
        self.full_clean()
        self.save()
        emit_event("ai_config.orchestrator.config_updated", {"company_id": str(self.company_id), "actor_id": str(actor.id) if actor else None})

    def reset_monthly_usage(self):
        self.monthly_tokens_used = 0
        self.save(update_fields=["monthly_tokens_used", "updated_at"])

    @transaction.atomic
    def increment_token_usage(self, tokens: int):
        self.monthly_tokens_used = F("monthly_tokens_used") + int(tokens)
        self.save(update_fields=["monthly_tokens_used", "updated_at"])
        self.refresh_from_db(fields=["monthly_tokens_used", "monthly_token_budget"])
        if self.monthly_token_budget and self.monthly_tokens_used > self.monthly_token_budget:
            raise BudgetExceededError("Monthly token budget exceeded.")

    def check_budget(self):
        if not self.monthly_token_budget:
            return "ok"
        pct = (self.monthly_tokens_used / self.monthly_token_budget) * 100 if self.monthly_token_budget else 0
        if pct >= 100:
            return "exceeded"
        if pct >= self.budget_alert_threshold_pct:
            return "warning"
        return "ok"


class AgentDefinition(BaseEntity):
    company = models.ForeignKey("companies.Company", on_delete=models.PROTECT, related_name="agent_definitions")
    slug = models.SlugField(max_length=80)
    name = models.CharField(max_length=150)
    name_ar = models.CharField(max_length=150, null=True, blank=True)
    description = models.TextField(null=True, blank=True)

    domain = models.CharField(max_length=50)
    domain_keywords = ArrayField(models.CharField(max_length=100), default=list, blank=True)
    domain_description = models.TextField(null=True, blank=True)

    system_prompt = models.TextField()
    prompt_version = models.PositiveIntegerField(default=1)

    chat_model = models.ForeignKey(ModelRegistration, on_delete=models.PROTECT, related_name="agent_chat_models")
    embedding_model = models.ForeignKey(
        ModelRegistration, on_delete=models.PROTECT, null=True, blank=True, related_name="agent_embedding_models"
    )
    temperature = models.FloatField(default=0.3)
    max_tokens = models.PositiveIntegerField(default=2048)

    vector_collection = models.CharField(max_length=120)
    graph_query_template = models.TextField(null=True, blank=True)
    retrieval_top_k = models.PositiveSmallIntegerField(default=5)
    retrieval_score_threshold = models.FloatField(default=0.7)

    state = models.CharField(max_length=20, choices=AgentState.choices, default=AgentState.ACTIVE)
    availability = models.CharField(
        max_length=30,
        choices=AgentAvailability.choices,
        default=AgentAvailability.COMPANY_ONLY,
    )
    available_companies = models.ManyToManyField(
        "companies.Company",
        related_name="shared_agent_definitions",
        blank=True,
    )
    is_default = models.BooleanField(default=False)
    priority = models.PositiveSmallIntegerField(default=100)
    last_synced_at = models.DateTimeField(null=True, blank=True)
    sync_status = models.CharField(max_length=20, choices=SyncStatus.choices, default=SyncStatus.PENDING)
    sync_error = models.TextField(null=True, blank=True)

    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")

    class Meta:
        verbose_name = _("Agent Definition")
        verbose_name_plural = _("Agent Definitions")
        constraints = [models.UniqueConstraint(fields=["company", "slug"], name="uq_agent_company_slug")]
        indexes = [
            models.Index(fields=["company", "state"]),
            models.Index(fields=["company", "domain"]),
            models.Index(fields=["company", "is_default"]),
            models.Index(fields=["sync_status"]),
        ]

    def clean(self):
        if self.chat_model and self.chat_model.model_type != ModelType.CHAT:
            raise ModelTypeMismatchError("chat_model must be a chat model.")
        if self.embedding_model and self.embedding_model.model_type != ModelType.EMBEDDING:
            raise ModelTypeMismatchError("embedding_model must be an embedding model.")
        if self.availability == AgentAvailability.SELECTED_COMPANIES and self.pk:
            if not self.available_companies.exists():
                raise ValidationError({"available_companies": "Select at least one company for selected_companies availability."})
        super().clean()

    def _mark_pending_sync(self):
        self.sync_status = SyncStatus.PENDING
        self.sync_error = None

    def activate(self, actor=None):
        self.state = AgentState.ACTIVE
        self._mark_pending_sync()
        self.updated_by = actor
        self.save(update_fields=["state", "sync_status", "sync_error", "updated_by", "updated_at"])
        emit_event("ai_config.agent.activated", {"agent_id": str(self.id), "actor_id": str(actor.id) if actor else None})

    def disable(self, actor=None, reason=None):
        self.state = AgentState.DISABLED
        self._mark_pending_sync()
        self.updated_by = actor
        self.save(update_fields=["state", "sync_status", "sync_error", "updated_by", "updated_at"])
        emit_event(
            "ai_config.agent.disabled",
            {"agent_id": str(self.id), "actor_id": str(actor.id) if actor else None, "reason": reason},
        )

    def archive(self, actor=None):
        self.state = AgentState.ARCHIVED
        self.updated_by = actor
        self.save(update_fields=["state", "updated_by", "updated_at"])
        emit_event("ai_config.agent.archived", {"agent_id": str(self.id), "actor_id": str(actor.id) if actor else None})

    def update_prompt(self, actor, new_prompt):
        self.system_prompt = new_prompt
        self.prompt_version += 1
        self.updated_by = actor
        self._mark_pending_sync()
        self.save(update_fields=["system_prompt", "prompt_version", "updated_by", "sync_status", "sync_error", "updated_at"])

    def update_model(self, actor, chat_model, temperature=None, max_tokens=None):
        if chat_model.model_type != ModelType.CHAT:
            raise ModelTypeMismatchError("chat_model must be chat type.")
        self.chat_model = chat_model
        if temperature is not None:
            self.temperature = temperature
        if max_tokens is not None:
            self.max_tokens = max_tokens
        self.updated_by = actor
        self._mark_pending_sync()
        self.save(
            update_fields=[
                "chat_model",
                "temperature",
                "max_tokens",
                "updated_by",
                "sync_status",
                "sync_error",
                "updated_at",
            ]
        )

    def update_retrieval(self, actor, **kwargs):
        for key in ["vector_collection", "graph_query_template", "retrieval_top_k", "retrieval_score_threshold"]:
            if key in kwargs:
                setattr(self, key, kwargs[key])
        self.updated_by = actor
        self._mark_pending_sync()
        self.save()

    def mark_synced(self, synced_at=None):
        self.sync_status = SyncStatus.SYNCED
        self.sync_error = None
        self.last_synced_at = synced_at or timezone.now()
        self.save(update_fields=["sync_status", "sync_error", "last_synced_at", "updated_at"])

    def mark_sync_failed(self, error):
        self.sync_status = SyncStatus.FAILED
        self.sync_error = str(error)
        self.save(update_fields=["sync_status", "sync_error", "updated_at"])

    @transaction.atomic
    def set_as_default(self, actor=None):
        if self.is_default and not AgentDefinition.objects.filter(company=self.company, is_default=True).exclude(id=self.id).exists():
            raise AgentAlreadyDefaultError("Agent is already default.")
        AgentDefinition.objects.filter(company=self.company, is_default=True).exclude(id=self.id).update(is_default=False)
        self.is_default = True
        self.updated_by = actor
        self._mark_pending_sync()
        self.save(update_fields=["is_default", "updated_by", "sync_status", "sync_error", "updated_at"])

    def is_available_for_company(self, company_id):
        if str(self.company_id) == str(company_id):
            return True
        if self.availability == AgentAvailability.ALL_COMPANIES:
            return True
        if self.availability == AgentAvailability.SELECTED_COMPANIES:
            return self.available_companies.filter(id=company_id).exists()
        return False


class OrchestratorRequestLog(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    company = models.ForeignKey("companies.Company", on_delete=models.PROTECT, related_name="orchestrator_request_logs")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    timestamp = models.DateTimeField(db_index=True)

    classified_domains = ArrayField(models.CharField(max_length=100), default=list, blank=True)
    classified_intent = models.CharField(max_length=30)
    classifier_confidence = models.FloatField(null=True, blank=True)
    classifier_tokens = models.PositiveIntegerField(default=0)
    classifier_latency_ms = models.PositiveIntegerField(default=0)

    agents_used = ArrayField(models.CharField(max_length=100), default=list, blank=True)
    agent_breakdown = models.JSONField(default=list, blank=True)

    total_tokens = models.PositiveIntegerField(default=0)
    prompt_tokens = models.PositiveIntegerField(default=0)
    completion_tokens = models.PositiveIntegerField(default=0)
    embedding_tokens = models.PositiveIntegerField(default=0)

    total_latency_ms = models.PositiveIntegerField(default=0)
    chunks_retrieved = models.PositiveSmallIntegerField(default=0)
    graph_nodes_retrieved = models.PositiveSmallIntegerField(default=0)

    response_length = models.PositiveIntegerField(default=0)
    was_synthesized = models.BooleanField(default=False)
    synthesis_tokens = models.PositiveIntegerField(default=0)

    error = models.TextField(null=True, blank=True)
    error_code = models.CharField(max_length=50, null=True, blank=True)

    class Meta:
        verbose_name = _("Orchestrator Request Log")
        verbose_name_plural = _("Orchestrator Request Logs")
        indexes = [
            models.Index(fields=["company", "timestamp"]),
            models.Index(fields=["company", "user", "timestamp"]),
            models.Index(fields=["timestamp"]),
            models.Index(fields=["company", "classified_intent"]),
            models.Index(fields=["error_code"]),
        ]
