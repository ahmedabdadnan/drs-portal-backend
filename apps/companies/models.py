import uuid
from django.db import models
from django.utils.translation import gettext_lazy as _
from django.utils import timezone
from django.conf import settings


# =========================================================
# Base Entity
# =========================================================

class BaseEntity(models.Model):
    """Base entity with UUID PK and audit timestamps."""

    id = models.UUIDField(
        _("ID"),
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    created_at = models.DateTimeField(_("Created At"), auto_now_add=True)
    updated_at = models.DateTimeField(_("Updated At"), auto_now=True)

    class Meta:
        abstract = True


# =========================================================
# Company Aggregate Root
# =========================================================

class Company(BaseEntity):
    """Root aggregate for multi-tenant boundary."""

    # -----------------------
    # Enums
    # -----------------------

    class State(models.TextChoices):
        ACTIVE = "active", _("Active")
        SUSPENDED = "suspended", _("Suspended")
        ARCHIVED = "archived", _("Archived")

    class DefaultLanguage(models.TextChoices):
        AR = "ar", _("Arabic")
        EN = "en", _("English")

    # -----------------------
    # Identity
    # -----------------------

    name = models.CharField(
        _("Company Name"),
        max_length=255,
        unique=True,
    )

    code = models.CharField(
        _("Company Code"),
        max_length=50,
        unique=True,
    )

    description = models.TextField(
        _("Description"),
        blank=True,
        default="",
    )

    legal_name = models.CharField(
        _("Legal Name"),
        max_length=255,
        blank=True,
        null=True,
    )

    registration_number = models.CharField(
        _("Registration Number"),
        max_length=150,
        blank=True,
        null=True,
    )

    # -----------------------
    # Operational State
    # -----------------------

    state = models.CharField(
        _("Company State"),
        max_length=20,
        choices=State.choices,
        default=State.ACTIVE,
    )

    suspension_reason = models.TextField(
        _("Suspension Reason"),
        blank=True,
        null=True,
    )

    suspended_at = models.DateTimeField(
        _("Suspended At"),
        blank=True,
        null=True,
    )

    archived_at = models.DateTimeField(
        _("Archived At"),
        blank=True,
        null=True,
    )

    # -----------------------
    # Localization
    # -----------------------

    default_language = models.CharField(
        _("Default Language"),
        max_length=5,
        choices=DefaultLanguage.choices,
        default=DefaultLanguage.EN,
    )

    supported_languages = models.JSONField(
        _("Supported Languages"),
        default=list,
        blank=True,
    )

    timezone = models.CharField(
        _("Timezone"),
        max_length=50,
        default="Asia/Baghdad",
    )

    date_format = models.CharField(
        _("Date Format"),
        max_length=50,
        default="YYYY-MM-DD",
    )

    # -----------------------
    # Governance
    # -----------------------

    data_retention_days = models.PositiveIntegerField(
        _("Data Retention Days"),
        default=3650,
    )

    allow_external_collaboration = models.BooleanField(
        _("Allow External Collaboration"),
        default=False,
    )

    max_upload_size_mb = models.PositiveIntegerField(
        _("Max Upload Size (MB)"),
        default=50,
    )

    # -----------------------
    # Security
    # -----------------------

    auth_policy_version = models.PositiveIntegerField(
        _("Auth Policy Version"),
        default=1,
    )

    security_key_id = models.CharField(
        _("Security Key ID"),
        max_length=100,
        blank=True,
        null=True,
    )

    is_deleted = models.BooleanField(
        _("Soft Deleted"),
        default=False,
    )

    # -----------------------
    # Contact
    # -----------------------

    primary_contact_name = models.CharField(
        _("Primary Contact Name"),
        max_length=200,
    )

    primary_contact_email = models.EmailField(
        _("Primary Contact Email"),
    )

    billing_email = models.EmailField(
        _("Billing Email"),
    )

    class Meta:
        indexes = [
            models.Index(fields=["state"]),
            models.Index(fields=["state", "updated_at"]),
        ]

    def __str__(self):
        return self.name

    # -----------------------
    # Domain Methods
    # -----------------------

    def activate(self):
        if self.state == self.State.ACTIVE:
            return
        self.state = self.State.ACTIVE
        self.suspension_reason = None
        self.suspended_at = None
        self.save(update_fields=["state", "suspension_reason", "suspended_at", "updated_at"])

    def suspend(self, reason: str):
        if self.state == self.State.SUSPENDED:
            return
        self.state = self.State.SUSPENDED
        self.suspension_reason = reason
        self.suspended_at = timezone.now()
        self.save(update_fields=["state", "suspension_reason", "suspended_at", "updated_at"])

    def archive(self):
        if self.state == self.State.ARCHIVED:
            return
        self.state = self.State.ARCHIVED
        self.archived_at = timezone.now()
        self.save(update_fields=["state", "archived_at", "updated_at"])

    def rename(self, new_name: str):
        if not new_name:
            raise ValueError("Company name cannot be empty.")
        self.name = new_name
        self.save(update_fields=["name", "updated_at"])

    def bump_auth_policy_version(self):
        self.auth_policy_version += 1
        self.save(update_fields=["auth_policy_version", "updated_at"])


# =========================================================
# Company Membership
# =========================================================

class CompanyMembership(BaseEntity):
    """Users belonging to a company with role."""

    class Role(models.TextChoices):
        OWNER = "owner", _("Owner")
        ADMIN = "admin", _("Admin")
        MANAGER = "manager", _("Manager")
        MEMBER = "member", _("Member")
        VIEWER = "viewer", _("Viewer")

    company = models.ForeignKey(
        Company,
        on_delete=models.PROTECT,
        related_name="memberships",
    )

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="company_memberships",
    )

    role = models.CharField(
        _("Role"),
        max_length=20,
        choices=Role.choices,
        default=Role.MEMBER,
    )

    is_active = models.BooleanField(
        _("Is Active"),
        default=True,
    )

    joined_at = models.DateTimeField(
        _("Joined At"),
        auto_now_add=True,
    )

    class Meta:
        unique_together = ("company", "user")
        indexes = [
            models.Index(fields=["company", "role"]),
            models.Index(fields=["company", "is_active"]),
        ]

    def __str__(self):
        return f"{self.user} @ {self.company}"


# =========================================================
# Certification Types
# =========================================================

class CertificationType(BaseEntity):
    """Controlled list of certification categories."""

    name = models.CharField(
        _("Certification Type"),
        max_length=150,
        unique=True,
    )

    description = models.TextField(
        _("Description"),
        blank=True,
        default="",
    )

    def __str__(self):
        return self.name


# =========================================================
# Company Certifications
# =========================================================

class CompanyCertification(BaseEntity):
    """Certifications owned by a company."""

    company = models.ForeignKey(
        Company,
        on_delete=models.CASCADE,
        related_name="certifications",
    )

    certification_type = models.ForeignKey(
        CertificationType,
        on_delete=models.PROTECT,
        related_name="company_certifications",
    )

    certificate_name = models.CharField(
        _("Certificate Name"),
        max_length=255,
    )

    issued_by = models.CharField(
        _("Issued By"),
        max_length=255,
        blank=True,
        null=True,
    )

    issue_date = models.DateField(
        _("Issue Date"),
        blank=True,
        null=True,
    )

    expiry_date = models.DateField(
        _("Expiry Date"),
        blank=True,
        null=True,
    )

    document_file = models.FileField(
        _("Certificate File"),
        upload_to="company_certifications/",
        blank=True,
        null=True,
    )

    class Meta:
        indexes = [
            models.Index(fields=["company"]),
            models.Index(fields=["certification_type"]),
        ]

    def __str__(self):
        return f"{self.certificate_name} ({self.company.name})"

