from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

urlpatterns = [
    path("schema/", SpectacularAPIView.as_view(), name="api-schema"),
    path("docs/", SpectacularSwaggerView.as_view(url_name="api-schema"), name="api-docs"),
    path("departments/", include("apps.departments.urls")),
    path("users/", include("apps.users.urls")),
    path("projects/", include("apps.projects.urls")),
    path("companies/", include("apps.companies.urls")),
    path("documents/", include("apps.documents.urls")),
    path("ai-config/", include("apps.ai_config.api.urls")),
    path("", include("apps.ingestion.urls")),
    path("", include("apps.audit.urls")),
]
