from django.urls import include, path
from rest_framework.routers import DefaultRouter

from apps.ingestion.api.views import (
    IngestionJobViewSet,
    IngestionMetricsViewSet,
    IngestionPipelineConfigViewSet,
    IngestionVectorStatusViewSet,
)

router = DefaultRouter()
router.register("jobs", IngestionJobViewSet, basename="ingestion-jobs")
router.register("metrics", IngestionMetricsViewSet, basename="ingestion-metrics")
router.register("vector-status", IngestionVectorStatusViewSet, basename="ingestion-vector-status")
router.register("pipeline-config", IngestionPipelineConfigViewSet, basename="ingestion-pipeline-config")

urlpatterns = [
    path("", include(router.urls)),
]
