from apps.companies.models import CompanyMembership


class CompanyScopedAdminMixin:
    """
    Scope admin querysets to the user's active company unless superuser.
    """

    company_field_name = "company"

    def get_user_company(self, request):
        membership = CompanyMembership.objects.filter(
            user=request.user,
            state=CompanyMembership.State.ACTIVE,
        ).select_related("company").first()
        return membership.company if membership else None

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if request.user.is_superuser:
            return qs
        company = self.get_user_company(request)
        if not company:
            return qs.none()
        field = self.company_field_name
        if field == "job__company":
            return qs.filter(job__company=company)
        return qs.filter(**{field: company})
