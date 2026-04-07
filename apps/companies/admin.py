from django.contrib import admin
from apps.companies.models import Company, CompanyCertification, CompanyMembership, CertificationType


@admin.register(Company)
class CompanyAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "state", "updated_at")
    search_fields = ("name", "code")
    list_filter = ("state", "default_language")


@admin.register(CompanyMembership)
class CompanyMembershipAdmin(admin.ModelAdmin):
    list_display = ("company", "user", "role", "state", "joined_at")
    list_filter = ("state", "role")
    search_fields = ("company__name", "user__username", "user__email")


@admin.register(CertificationType)
class CertificationTypeAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "category", "is_active")
    list_filter = ("category", "is_active")


@admin.register(CompanyCertification)
class CompanyCertificationAdmin(admin.ModelAdmin):
    list_display = ("company", "certificate_name", "certification_type", "status", "expiry_date")
    list_filter = ("status", "certification_type")
