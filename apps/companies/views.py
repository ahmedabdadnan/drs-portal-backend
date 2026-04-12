from rest_framework import viewsets
from rest_framework.exceptions import PermissionDenied

from apps.companies.models import Company, CompanyCertification, CompanyMembership, CertificationType
from apps.companies.serializers import (
    CompanyCertificationSerializer,
    CompanyMembershipSerializer,
    CompanySerializer,
    CertificationTypeSerializer,
)
from apps.users.api_permissions import HasCodePermission


def _allowed_company_ids(user):
    if user.is_superuser:
        return None
    return CompanyMembership.objects.filter(user=user, state=CompanyMembership.State.ACTIVE).values_list("company_id", flat=True)


class CompanyViewSet(viewsets.ModelViewSet):
    queryset = Company.objects.all()
    serializer_class = CompanySerializer
    permission_classes = [HasCodePermission]
    permission_code = "companies.manage"

    def get_queryset(self):
        qs = super().get_queryset()
        allowed_company_ids = _allowed_company_ids(self.request.user)
        if allowed_company_ids is None:
            return qs
        return qs.filter(id__in=allowed_company_ids)

    def perform_create(self, serializer):
        if not self.request.user.is_superuser:
            raise PermissionDenied("Only superusers can create new companies.")
        serializer.save()


class CompanyMembershipViewSet(viewsets.ModelViewSet):
    queryset = CompanyMembership.objects.select_related("company", "user")
    serializer_class = CompanyMembershipSerializer
    permission_classes = [HasCodePermission]
    permission_code = "companies.membership.manage"

    def get_queryset(self):
        qs = super().get_queryset()
        allowed_company_ids = _allowed_company_ids(self.request.user)
        if allowed_company_ids is None:
            return qs
        return qs.filter(company_id__in=allowed_company_ids)

    def perform_create(self, serializer):
        allowed_company_ids = _allowed_company_ids(self.request.user)
        company_id = serializer.validated_data["company"].id
        if allowed_company_ids is not None and company_id not in set(allowed_company_ids):
            raise PermissionDenied("Cannot create membership outside your companies.")
        serializer.save()


class CertificationTypeViewSet(viewsets.ModelViewSet):
    queryset = CertificationType.objects.all()
    serializer_class = CertificationTypeSerializer
    permission_classes = [HasCodePermission]
    permission_code = "companies.certification.manage"

    def perform_create(self, serializer):
        if not self.request.user.is_superuser:
            raise PermissionDenied("Only superusers can create certification types.")
        serializer.save()


class CompanyCertificationViewSet(viewsets.ModelViewSet):
    queryset = CompanyCertification.objects.select_related("company", "certification_type")
    serializer_class = CompanyCertificationSerializer
    permission_classes = [HasCodePermission]
    permission_code = "companies.certification.manage"

    def get_queryset(self):
        qs = super().get_queryset()
        allowed_company_ids = _allowed_company_ids(self.request.user)
        if allowed_company_ids is None:
            return qs
        return qs.filter(company_id__in=allowed_company_ids)

# Create your views here.
