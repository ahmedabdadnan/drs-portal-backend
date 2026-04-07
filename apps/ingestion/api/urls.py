from django.urls import include, path
from rest_framework.routers import DefaultRouter

from apps.ingestion.api.views import (
    DataSourceViewSet,
    IngestionJobViewSet,
    IngestionMetricsViewSet,
    IngestionPipelineConfigViewSet,
    IngestionVectorStatusViewSet,
    SourceItemViewSet,
    SourceSyncJobViewSet,
)

router = DefaultRouter()
router.register("jobs", IngestionJobViewSet, basename="ingestion-jobs")
router.register("metrics", IngestionMetricsViewSet, basename="ingestion-metrics")
router.register("vector-status", IngestionVectorStatusViewSet, basename="ingestion-vector-status")
router.register("pipeline-config", IngestionPipelineConfigViewSet, basename="ingestion-pipeline-config")
router.register("sources", DataSourceViewSet, basename="ingestion-sources")
router.register("source-sync-jobs", SourceSyncJobViewSet, basename="ingestion-source-sync-jobs")
router.register("source-items", SourceItemViewSet, basename="ingestion-source-items")

urlpatterns = [
    path("", include(router.urls)),
]
