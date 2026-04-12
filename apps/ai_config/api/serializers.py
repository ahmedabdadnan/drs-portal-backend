from rest_framework import serializers

from apps.ai_config.encryption import decrypt_value
from apps.ai_config.models import AgentDefinition, ModelProvider, ModelRegistration, OrchestratorConfig, OrchestratorRequestLog


class ModelProviderSerializer(serializers.ModelSerializer):
    api_key = serializers.SerializerMethodField()

    class Meta:
        model = ModelProvider
        fields = ["slug", "provider_type", "base_url", "api_key", "api_version", "extra_headers"]

    def get_api_key(self, obj):
        if not obj.api_key_encrypted:
            return None
        return decrypt_value(obj.api_key_encrypted)


class ModelRegistrationSerializer(serializers.ModelSerializer):
    provider_slug = serializers.CharField(source="provider.slug", read_only=True)

    class Meta:
        model = ModelRegistration
        fields = [
            "id",
            "model_id",
            "provider_slug",
            "model_type",
            "context_window",
            "max_output_tokens",
            "supports_streaming",
            "supports_function_calling",
        ]


class OrchestratorConfigSerializer(serializers.ModelSerializer):
    classifier_model_id = serializers.UUIDField()
    default_embedding_model_id = serializers.UUIDField()
    synthesizer_model_id = serializers.UUIDField()

    class Meta:
        model = OrchestratorConfig
        fields = [
            "classifier_model_id",
            "classifier_temperature",
            "classifier_max_tokens",
            "classifier_prompt_override",
            "default_embedding_model_id",
            "synthesizer_model_id",
            "synthesizer_temperature",
            "max_tokens_per_request",
            "max_agents_per_request",
            "rate_limit_per_user_per_min",
            "rate_limit_per_company_per_min",
            "monthly_token_budget",
            "monthly_tokens_used",
            "default_retrieval_top_k",
            "default_score_threshold",
            "graph_enrichment_enabled",
            "streaming_enabled",
            "fallback_response",
        ]


class AgentDefinitionSerializer(serializers.ModelSerializer):
    chat_model_id = serializers.UUIDField()
    embedding_model_id = serializers.UUIDField(allow_null=True)

    class Meta:
        model = AgentDefinition
        fields = [
            "id",
            "slug",
            "name",
            "domain",
            "domain_keywords",
            "domain_description",
            "system_prompt",
            "prompt_version",
            "chat_model_id",
            "embedding_model_id",
            "temperature",
            "max_tokens",
            "vector_collection",
            "graph_query_template",
            "retrieval_top_k",
            "retrieval_score_threshold",
            "is_default",
            "priority",
            "state",
            "availability",
            "available_companies",
        ]


class OrchestratorBundleSerializer(serializers.Serializer):
    company_id = serializers.UUIDField(source="company.id")
    company_slug = serializers.CharField(source="company.code")
    providers = ModelProviderSerializer(many=True)
    models = ModelRegistrationSerializer(many=True)
    orchestrator_config = OrchestratorConfigSerializer()
    agents = AgentDefinitionSerializer(many=True)


class OrchestratorRequestLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = OrchestratorRequestLog
        fields = "__all__"
