from rest_framework import viewsets

from apps.companies.models import Company, CompanyCertification, CompanyMembership, CertificationType
from apps.companies.serializers import (
    CompanyCertificationSerializer,
    CompanyMembershipSerializer,
    CompanySerializer,
    CertificationTypeSerializer,
)
from apps.users.api_permissions import HasCodePermission


class CompanyViewSet(viewsets.ModelViewSet):
    queryset = Company.objects.all()
    serializer_class = CompanySerializer
    permission_classes = [HasCodePermission]
    permission_code = "companies.manage"


class CompanyMembershipViewSet(viewsets.ModelViewSet):
    queryset = CompanyMembership.objects.select_related("company", "user")
    serializer_class = CompanyMembershipSerializer
    permission_classes = [HasCodePermission]
    permission_code = "companies.membership.manage"


class CertificationTypeViewSet(viewsets.ModelViewSet):
    queryset = CertificationType.objects.all()
    serializer_class = CertificationTypeSerializer
    permission_classes = [HasCodePermission]
    permission_code = "companies.certification.manage"


class CompanyCertificationViewSet(viewsets.ModelViewSet):
    queryset = CompanyCertification.objects.select_related("company", "certification_type")
    serializer_class = CompanyCertificationSerializer
    permission_classes = [HasCodePermission]
    permission_code = "companies.certification.manage"

# Create your views here.
