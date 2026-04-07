from django.urls import include, path
from rest_framework.routers import DefaultRouter

from apps.companies.views import (
    CertificationTypeViewSet,
    CompanyCertificationViewSet,
    CompanyMembershipViewSet,
    CompanyViewSet,
)

router = DefaultRouter()
router.register("companies", CompanyViewSet, basename="company")
router.register("company-memberships", CompanyMembershipViewSet, basename="company-membership")
router.register("certification-types", CertificationTypeViewSet, basename="certification-type")
router.register("company-certifications", CompanyCertificationViewSet, basename="company-certification")

urlpatterns = [path("", include(router.urls))]
