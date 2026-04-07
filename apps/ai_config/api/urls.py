from django.urls import path

from apps.ai_config.api.views import OrchestratorBundleView, TelemetryBatchView, TelemetryView, TokenVersionView

urlpatterns = [
    path("orchestrator-bundle/<uuid:company_id>/", OrchestratorBundleView.as_view(), name="ai-config-bundle"),
    path("telemetry/", TelemetryView.as_view(), name="ai-config-telemetry"),
    path("telemetry/batch/", TelemetryBatchView.as_view(), name="ai-config-telemetry-batch"),
    path("token-version/<uuid:user_id>/", TokenVersionView.as_view(), name="ai-config-token-version"),
]
