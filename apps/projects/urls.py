from django.urls import include, path
from rest_framework.routers import DefaultRouter

from apps.projects.views import ProjectCompanyAccessViewSet, ProjectMembershipViewSet, ProjectViewSet

router = DefaultRouter()
router.register("projects", ProjectViewSet, basename="project")
router.register("project-memberships", ProjectMembershipViewSet, basename="project-membership")
router.register("project-company-access", ProjectCompanyAccessViewSet, basename="project-company-access")

urlpatterns = [path("", include(router.urls))]
