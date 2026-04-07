from rest_framework import serializers

from apps.ingestion.models import DataSource, IngestionJob, IngestionPipelineConfig, IngestionStepLog, SourceItem, SourceSyncJob
from apps.ingestion.source_schema import validate_omit_filters, validate_source_config


class IngestionStepLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = IngestionStepLog
        fields = "__all__"


class IngestionJobSerializer(serializers.ModelSerializer):
    step_logs = IngestionStepLogSerializer(many=True, read_only=True)

    class Meta:
        model = IngestionJob
        fields = "__all__"


class IngestionPipelineConfigSerializer(serializers.ModelSerializer):
    class Meta:
        model = IngestionPipelineConfig
        fields = "__all__"


class DataSourceSerializer(serializers.ModelSerializer):
    credentials = serializers.JSONField(write_only=True, required=False)

    class Meta:
        model = DataSource
        fields = "__all__"
        read_only_fields = ("credentials_ref",)

    def validate(self, attrs):
        source_type = attrs.get("source_type") or getattr(self.instance, "source_type", None)
        config = attrs.get("config", getattr(self.instance, "config", {}))
        omit_filters = attrs.get("omit_filters", getattr(self.instance, "omit_filters", []))

        attrs["config"] = validate_source_config(source_type, config)
        attrs["omit_filters"] = validate_omit_filters(omit_filters)
        return attrs


class SourceSyncJobSerializer(serializers.ModelSerializer):
    class Meta:
        model = SourceSyncJob
        fields = "__all__"


class SourceItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = SourceItem
        fields = "__all__"
