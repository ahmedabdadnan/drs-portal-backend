from django.urls import include, path

from apps.ingestion.views import IngestionStatusView

urlpatterns = [
    path("ingestion/status/", IngestionStatusView.as_view(), name="ingestion-status"),
    path("ingestion/", include("apps.ingestion.api.urls")),
]
