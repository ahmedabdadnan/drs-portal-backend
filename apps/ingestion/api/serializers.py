from rest_framework import serializers

from apps.ingestion.models import IngestionJob, IngestionPipelineConfig, IngestionStepLog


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
