from django.urls import path

from apps.audit.views import AuditStatusView

urlpatterns = [
    path("audit/status/", AuditStatusView.as_view(), name="audit-status"),
]
