import httpx
from django import forms
from django.contrib import admin
from django.utils.translation import gettext_lazy as _
from unfold.decorators import action, display

from apps.ai_config.enums import AgentAvailability
from apps.ai_config.encryption import decrypt_value, encrypt_value
from apps.ai_config.models import AgentDefinition, ModelProvider, ModelRegistration, OrchestratorConfig, OrchestratorRequestLog
from apps.ai_config.services.sync import OrchestratorSyncService
from config.admin_mixins import CompanyScopedAdminMixin
from config.admin_utils import BaseProjectAdmin


class ModelProviderAdminForm(forms.ModelForm):
    api_key_plaintext = forms.CharField(required=False, widget=forms.PasswordInput(render_value=True))

    class Meta:
        model = ModelProvider
        fields = "__all__"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk and self.instance.api_key_encrypted:
            try:
                self.initial["api_key_plaintext"] = decrypt_value(self.instance.api_key_encrypted)
            except Exception:
                self.initial["api_key_plaintext"] = ""

    def save(self, commit=True):
        obj = super().save(commit=False)
        plaintext = self.cleaned_data.get("api_key_plaintext")
        if plaintext:
            obj.api_key_encrypted = encrypt_value(plaintext)
        if commit:
            obj.save()
            self.save_m2m()
        return obj


class AgentDefinitionAdminForm(forms.ModelForm):
    class Meta:
        model = AgentDefinition
        fields = "__all__"

    def clean(self):
        cleaned_data = super().clean()
        availability = cleaned_data.get("availability")
        selected_companies = cleaned_data.get("available_companies")
        if availability == AgentAvailability.SELECTED_COMPANIES and not selected_companies:
            self.add_error("available_companies", _("Select at least one company."))
        if availability == AgentAvailability.COMPANY_ONLY and selected_companies:
            self.add_error("available_companies", _("Clear selected companies when availability is company only."))
        return cleaned_data


@admin.register(ModelProvider)
class ModelProviderAdmin(CompanyScopedAdminMixin, BaseProjectAdmin):
    form = ModelProviderAdminForm
    list_display = ["name", "slug", "provider_type", "display_health", "display_available", "base_url"]
    list_filter = ["provider_type", "is_available", ("company", admin.RelatedOnlyFieldListFilter)]
    search_fields = ["name", "slug", "base_url"]
    list_select_related = ["company"]
    readonly_fields = ["id", "last_health_check_at", "last_health_status", "created_at", "updated_at"]
    fieldsets = (
        (_("Identity"), {"fields": ("id", "company", "slug", "name", "provider_type")}),
        (_("Connection"), {"fields": ("base_url", "api_key_plaintext", "api_version", "extra_headers")}),
        (_("Health"), {"fields": ("is_available", "health_check_url", "last_health_check_at", "last_health_status")}),
        (_("Notes"), {"fields": ("notes",)}),
        (_("Timestamps"), {"fields": ("created_at", "updated_at"), "classes": ["collapse"]}),
    )
    actions_detail = ["check_health_action", "disable_action", "enable_action"]

    @display(description=_("Health"), label={"healthy": "success", "unhealthy": "danger", "unknown": "warning"})
    def display_health(self, obj):
        return obj.last_health_status or "unknown"

    @display(description=_("Available"), label=True)
    def display_available(self, obj):
        return _("Yes") if obj.is_available else _("No")

    @action(description=_("Check health now"))
    def check_health_action(self, request, object_id):
        provider = self.get_object(request, object_id)
        try:
            if provider.health_check_url:
                resp = httpx.get(provider.health_check_url, timeout=5.0)
                if resp.status_code == 200:
                    provider.mark_healthy()
                    self.message_user(request, _("Provider is healthy."))
                else:
                    provider.mark_unhealthy()
                    self.message_user(request, _("Provider returned %d.") % resp.status_code, level="warning")
            else:
                self.message_user(request, _("No health check URL configured."), level="warning")
        except Exception as exc:
            provider.mark_unhealthy()
            self.message_user(request, str(exc), level="error")

    @action(description=_("Disable provider"))
    def disable_action(self, request, object_id):
        self.get_object(request, object_id).disable(actor=request.user)

    @action(description=_("Enable provider"))
    def enable_action(self, request, object_id):
        self.get_object(request, object_id).enable(actor=request.user)

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(ModelRegistration)
class ModelRegistrationAdmin(CompanyScopedAdminMixin, BaseProjectAdmin):
    list_display = ["display_name", "model_id", "provider", "model_type", "display_available", "context_window"]
    list_filter = ["model_type", "is_available", ("provider", admin.RelatedOnlyFieldListFilter)]
    search_fields = ["model_id", "display_name"]
    list_select_related = ["provider", "company"]
    readonly_fields = ["id", "created_at", "updated_at"]

    @display(description=_("Available"), label=True)
    def display_available(self, obj):
        return _("Yes") if obj.is_available else _("No")

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(OrchestratorConfig)
class OrchestratorConfigAdmin(CompanyScopedAdminMixin, BaseProjectAdmin):
    list_display = ["company", "classifier_model", "default_embedding_model", "display_budget_status"]
    list_select_related = ["company", "classifier_model", "default_embedding_model", "synthesizer_model"]
    readonly_fields = ["id", "monthly_tokens_used", "created_at", "updated_at"]
    fieldsets = (
        (_("Company"), {"fields": ("id", "company")}),
        (_("Intent Classifier"), {"fields": ("classifier_model", "classifier_temperature", "classifier_max_tokens", "classifier_prompt_override")}),
        (_("Embedding"), {"fields": ("default_embedding_model",)}),
        (_("Synthesis"), {"fields": ("synthesizer_model", "synthesizer_temperature")}),
        (_("Token Budget"), {"fields": ("max_tokens_per_request", "max_agents_per_request", "monthly_token_budget", "monthly_tokens_used", "budget_alert_threshold_pct")}),
        (_("Rate Limiting"), {"fields": ("rate_limit_per_user_per_min", "rate_limit_per_company_per_min")}),
        (_("Retrieval Defaults"), {"fields": ("default_retrieval_top_k", "default_score_threshold", "graph_enrichment_enabled")}),
        (_("Behavior"), {"fields": ("streaming_enabled", "telemetry_enabled", "fallback_response")}),
        (_("Timestamps"), {"fields": ("created_at", "updated_at"), "classes": ["collapse"]}),
    )
    actions_detail = ["sync_full_config_action", "reset_monthly_usage_action"]

    @display(description=_("Budget"))
    def display_budget_status(self, obj):
        if not obj.monthly_token_budget:
            return "Unlimited"
        pct = round((obj.monthly_tokens_used / obj.monthly_token_budget) * 100)
        return f"{obj.monthly_tokens_used:,} / {obj.monthly_token_budget:,} ({pct}%)"

    @action(description=_("Sync full config to orchestrator"))
    def sync_full_config_action(self, request, object_id):
        config = self.get_object(request, object_id)
        try:
            OrchestratorSyncService.push_full_bundle(config.company)
            self.message_user(request, _("Full config synced to orchestrator."))
        except Exception as exc:
            self.message_user(request, str(exc), level="error")

    @action(description=_("Reset monthly token usage"))
    def reset_monthly_usage_action(self, request, object_id):
        config = self.get_object(request, object_id)
        config.reset_monthly_usage()
        self.message_user(request, _("Monthly token usage reset."))

    def save_model(self, request, obj, form, change):
        obj.updated_by = request.user
        if change:
            obj.update_config(actor=request.user, **{f: form.cleaned_data[f] for f in form.changed_data})
            return
        super().save_model(request, obj, form, change)

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(AgentDefinition)
class AgentDefinitionAdmin(CompanyScopedAdminMixin, BaseProjectAdmin):
    form = AgentDefinitionAdminForm
    list_display = ["name", "slug", "company", "domain", "availability", "display_state", "display_sync_status", "chat_model", "prompt_version", "display_last_synced"]
    list_filter = ["state", "sync_status", "domain", ("company", admin.RelatedOnlyFieldListFilter), ("chat_model__provider", admin.RelatedOnlyFieldListFilter)]
    search_fields = ["name", "slug", "domain"]
    list_select_related = ["company", "chat_model", "chat_model__provider", "embedding_model"]
    filter_horizontal = ("available_companies",)
    ordering = ["company__name", "priority", "name"]
    readonly_fields = ["id", "prompt_version", "sync_status", "sync_error", "last_synced_at", "created_at", "updated_at", "created_by"]
    actions = ["bulk_sync_agents"]
    actions_detail = ["sync_agent_action", "disable_agent_action", "enable_agent_action", "set_default_action"]
    fieldsets = (
        (_("Identity"), {"fields": ("id", "company", "slug", "name", "name_ar", "description")}),
        (_("Domain Scope"), {"fields": ("domain", "domain_keywords", "domain_description")}),
        (_("Availability"), {"fields": ("availability", "available_companies")}),
        (_("Prompt"), {"fields": ("system_prompt", "prompt_version")}),
        (_("Model"), {"fields": ("chat_model", "embedding_model", "temperature", "max_tokens")}),
        (_("Retrieval"), {"fields": ("vector_collection", "graph_query_template", "retrieval_top_k", "retrieval_score_threshold")}),
        (_("Lifecycle"), {"fields": ("state", "is_default", "priority")}),
        (_("Sync Status"), {"fields": ("sync_status", "last_synced_at", "sync_error")}),
        (_("Audit"), {"fields": ("created_at", "updated_at", "created_by"), "classes": ["collapse"]}),
    )

    @display(description=_("State"), label={"active": "success", "disabled": "warning", "archived": "info"})
    def display_state(self, obj):
        return obj.state

    @display(description=_("Sync"), label={"synced": "success", "pending": "warning", "failed": "danger"})
    def display_sync_status(self, obj):
        return obj.sync_status

    @display(description=_("Last Synced"))
    def display_last_synced(self, obj):
        return obj.last_synced_at.strftime("%Y-%m-%d %H:%M") if obj.last_synced_at else "—"

    @action(description=_("Sync selected agents to orchestrator"))
    def bulk_sync_agents(self, request, queryset):
        success, failed = 0, 0
        for agent in queryset.filter(state="active"):
            try:
                OrchestratorSyncService.push_agent(agent)
                success += 1
            except Exception:
                failed += 1
        self.message_user(request, _("Synced: %(s)d, Failed: %(f)d") % {"s": success, "f": failed})

    @action(description=_("Sync this agent now"))
    def sync_agent_action(self, request, object_id):
        agent = self.get_object(request, object_id)
        try:
            OrchestratorSyncService.push_agent(agent)
            self.message_user(request, _("Agent synced."))
        except Exception as exc:
            self.message_user(request, str(exc), level="error")

    @action(description=_("Disable agent"))
    def disable_agent_action(self, request, object_id):
        self.get_object(request, object_id).disable(actor=request.user)
        self.message_user(request, _("Agent disabled."))

    @action(description=_("Enable agent"))
    def enable_agent_action(self, request, object_id):
        self.get_object(request, object_id).activate(actor=request.user)
        self.message_user(request, _("Agent activated."))

    @action(description=_("Set as default agent"))
    def set_default_action(self, request, object_id):
        self.get_object(request, object_id).set_as_default(actor=request.user)
        self.message_user(request, _("Set as default agent."))

    def save_model(self, request, obj, form, change):
        if not change:
            obj.created_by = request.user
        obj.updated_by = request.user
        if change and "system_prompt" in form.changed_data:
            obj.prompt_version += 1
        obj.sync_status = "pending"
        super().save_model(request, obj, form, change)

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(OrchestratorRequestLog)
class OrchestratorRequestLogAdmin(CompanyScopedAdminMixin, BaseProjectAdmin):
    list_display = ["short_id", "company", "user", "display_intent", "display_agents", "total_tokens", "total_latency_ms", "display_error", "timestamp"]
    list_filter = ["classified_intent", ("company", admin.RelatedOnlyFieldListFilter), "timestamp"]
    search_fields = ["user__email", "classified_domains", "error"]
    list_select_related = ["company", "user"]
    ordering = ["-timestamp"]
    list_per_page = 100
    readonly_fields = [field.name for field in OrchestratorRequestLog._meta.fields]

    @display(description=_("ID"))
    def short_id(self, obj):
        return str(obj.id)[:8]

    @display(description=_("Intent"))
    def display_intent(self, obj):
        return obj.classified_intent

    @display(description=_("Agents"))
    def display_agents(self, obj):
        return ", ".join(obj.agents_used) if obj.agents_used else "—"

    @display(description=_("Error"), label=True)
    def display_error(self, obj):
        return _("Error") if obj.error else "—"

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
