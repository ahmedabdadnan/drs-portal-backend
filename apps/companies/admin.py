from django.contrib import admin
from unfold.decorators import action

from config.admin_mixins import CompanyScopedAdminMixin
from config.admin_utils import BaseProjectAdmin, STATE_LABELS
from apps.companies.models import Company, CompanyCertification, CompanyMembership, CertificationType


@admin.register(Company)
class CompanyAdmin(CompanyScopedAdminMixin, BaseProjectAdmin):
    list_display = ("name", "code", "state", "updated_at")
    search_fields = ("name", "code")
    list_filter = ("state", "default_language")
    readonly_fields = ("id", "created_at", "updated_at")
    actions = ("activate_companies", "suspend_companies")
    actions_detail = ("activate_company_action", "suspend_company_action", "archive_company_action")

    @admin.action(description="Activate selected companies")
    def activate_companies(self, request, queryset):
        for company in queryset:
            try:
                company.activate()
            except Exception as exc:  # noqa: BLE001
                self.message_user(request, f"{company}: {exc}", level="error")

    @admin.action(description="Suspend selected companies")
    def suspend_companies(self, request, queryset):
        for company in queryset:
            try:
                company.suspend(reason="Admin bulk action")
            except Exception as exc:  # noqa: BLE001
                self.message_user(request, f"{company}: {exc}", level="error")

    @action(description="Activate company")
    def activate_company_action(self, request, object_id):
        company = self.get_object(request, object_id)
        company.activate()
        self.message_user(request, "Company activated.")

    @action(description="Suspend company")
    def suspend_company_action(self, request, object_id):
        company = self.get_object(request, object_id)
        company.suspend(reason="Admin action")
        self.message_user(request, "Company suspended.")

    @action(description="Archive company")
    def archive_company_action(self, request, object_id):
        company = self.get_object(request, object_id)
        company.archive()
        self.message_user(request, "Company archived.")


@admin.register(CompanyMembership)
class CompanyMembershipAdmin(CompanyScopedAdminMixin, BaseProjectAdmin):
    list_display = ("company", "user", "role", "state", "joined_at")
    list_filter = ("state", "role")
    search_fields = ("company__name", "user__username", "user__email")
    list_select_related = ("company", "user")
    actions_detail = (
        "activate_membership_action",
        "suspend_membership_action",
        "revoke_membership_action",
    )

    @action(description="Activate membership")
    def activate_membership_action(self, request, object_id):
        membership = self.get_object(request, object_id)
        membership.activate(actor=request.user)
        self.message_user(request, "Membership activated.")

    @action(description="Suspend membership")
    def suspend_membership_action(self, request, object_id):
        membership = self.get_object(request, object_id)
        membership.suspend(reason="Admin action", actor=request.user)
        self.message_user(request, "Membership suspended.")

    @action(description="Revoke membership")
    def revoke_membership_action(self, request, object_id):
        membership = self.get_object(request, object_id)
        membership.revoke(reason="Admin action", actor=request.user)
        self.message_user(request, "Membership revoked.")


@admin.register(CertificationType)
class CertificationTypeAdmin(BaseProjectAdmin):
    list_display = ("name", "code", "category", "is_active")
    list_filter = ("category", "is_active")
    search_fields = ("name", "code")


@admin.register(CompanyCertification)
class CompanyCertificationAdmin(CompanyScopedAdminMixin, BaseProjectAdmin):
    list_display = ("company", "certificate_name", "certification_type", "status", "expiry_date")
    list_filter = ("status", "certification_type")
    list_select_related = ("company", "certification_type")
