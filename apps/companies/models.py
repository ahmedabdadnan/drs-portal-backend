import uuid
from django.db import models
from django.utils.translation import gettext_lazy as _
from django.utils import timezone
from django.conf import settings
from django.db import transaction
from django.core.exceptions import ValidationError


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

    website_url = models.URLField(
        _("Website"),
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
        verbose_name = _("Company")
        verbose_name_plural = _("Companies")
        indexes = [
            models.Index(fields=["state"]),
            models.Index(fields=["state", "updated_at"]),
        ]

    def __str__(self):
        return self.name

    # -----------------------
    # Domain Methods
    # -----------------------

    @transaction.atomic
    def activate(self):
        if self.state == self.State.ACTIVE:
            return
        self.state = self.State.ACTIVE
        self.suspension_reason = None
        self.suspended_at = None
        self.save(update_fields=["state", "suspension_reason", "suspended_at", "updated_at"])

    @transaction.atomic
    def suspend(self, reason: str):
        if self.state == self.State.SUSPENDED:
            return
        self.state = self.State.SUSPENDED
        self.suspension_reason = reason
        self.suspended_at = timezone.now()
        self.save(update_fields=["state", "suspension_reason", "suspended_at", "updated_at"])

    @transaction.atomic
    def archive(self):
        if self.state == self.State.ARCHIVED:
            return
        self.state = self.State.ARCHIVED
        self.archived_at = timezone.now()
        self.save(update_fields=["state", "archived_at", "updated_at"])

    @transaction.atomic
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

    # -----------------------
    # Enums
    # -----------------------

    class Role(models.TextChoices):
        OWNER = "owner", _("Owner")
        ADMIN = "admin", _("Admin")
        MANAGER = "manager", _("Manager")
        MEMBER = "member", _("Member")
        VIEWER = "viewer", _("Viewer")

    class State(models.TextChoices):
        ACTIVE = "active", _("Active")
        SUSPENDED = "suspended", _("Suspended")
        REVOKED = "revoked", _("Revoked")

    # - Identity
    # -----------------------

    company = models.ForeignKey(
        Company,
        verbose_name=_("Company"),
        on_delete=models.PROTECT,
        related_name="memberships",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name=_("User"),
        on_delete=models.CASCADE,
        related_name="company_memberships",
    )
    role = models.CharField(
        _("Role"),
        max_length=20,
        choices=Role.choices,
        default=Role.MEMBER,
    )

    # - Life Cycle & Security
    # -----------------------

    state = models.CharField(
        _("State"),
        default=State.ACTIVE,
        choices=State.choices,
        blank=False,
        null=False,
    )
    suspended_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="membership_suspended",
        null=True,
        blank=True,
        verbose_name=_("Suspended By")
    )
    suspend_reason = models.TextField(
        _("Suspend Reason"),
        null=True,
        blank=True,
    )
    suspended_at = models.DateTimeField(
        _("Suspended At"),
        null=True,
        blank=True,
    )
    revoked_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="membership_revoked",
        null=True,
        blank=True,
        verbose_name=_("Revoked By")
    )
    revoked_at = models.DateTimeField(
        _("Revoked At"),
        blank=True,
        null=True,
    )
    revoke_reason = models.TextField(
        _("Revoke Reason"),
        blank=True,
        null=True,
    )
    joined_at = models.DateTimeField(
        _("Joined At"),
        auto_now_add=True,
    )
    last_access_at = models.DateTimeField(
        _("Last Access At"),
        null=True,
        blank=True,
    )

    class Meta:
        verbose_name = _("Company Membership")
        verbose_name_plural = _("Company Memberships")
        unique_together = ("company", "user")
        indexes = [
            models.Index(fields=["company", "role"]),
            models.Index(fields=["company", "state"]),
        ]

    def __str__(self):
        return f"{self.user} @ {self.company}"

    # -----------------------
    # Domain Methods
    # -----------------------

    @transaction.atomic
    def activate(self, actor=None):
        if self.state == self.State.ACTIVE:
            raise ValueError("Membership is already active")
        if self.state == self.State.REVOKED:
            raise ValueError("Membership is revoked")
        if self.company.state != self.company.State.ACTIVE:
            raise ValueError("Company must be active")
        self.state = self.State.ACTIVE
        [self.suspend_reason ,self.suspended_at,
         self.suspended_by] = None, None, None
        self.save(update_fields=["state", "updated_at",
                                 "joined_at", "suspended_by",
                                 "suspend_reason", "suspended_at"])

    @transaction.atomic
    def suspend(self, reason: str = "", actor=None):
        if self.state == self.State.SUSPENDED:
            raise ValueError("Membership is already suspended")
        if self.state == self.State.REVOKED:
            raise ValueError("Membership is revoked")
        if self.company.state != self.company.State.ACTIVE:
            raise ValueError("Company must be active")
        self.state = self.State.SUSPENDED
        self.suspend_reason = reason
        self.suspended_at = timezone.now()
        self.save(update_fields=["state", "updated_at",
                                 "suspend_reason", "suspended_at",
                                 "suspended_by"])

    @transaction.atomic
    def revoke(self, reason: str = "", actor=None):
        if self.state == self.State.REVOKED:
            raise ValueError("Membership already revoked")
        if self.company.state != self.company.State.ACTIVE:
            raise ValueError("Company must be active")
        if not self.user.is_active:
            raise ValueError("User is not active")
        self.state = self.State.REVOKED
        self.revoke_reason = reason
        self.revoked_at = timezone.now()
        [self.suspend_reason ,self.suspended_at,
         self.suspended_by] = None, None, None
        self.save(update_fields=["updated_at", "state",
                                 "revoked_by", "revoke_reason",
                                 "revoked_at", "suspended_at",
                                 "suspended_by", "suspend_reason"])

    @transaction.atomic
    def change_role(self, role: str, actor=None):
        if not role:
            raise ValueError("Role can't be empty")
        if self.role == role:
            return
        if self.state != self.State.ACTIVE:
            raise ValueError("Membership is not active")
        if self.company.state != self.company.State.ACTIVE:
            raise ValueError("Company must be active")
        if not self.user.is_active:
            raise ValueError("User is not active")
        if role == self.Role.OWNER:
            raise ValueError("Can't change current owner")
        self.role = role
        self.save(update_fields=["updated_at", "role"])

    @transaction.atomic
    def touch_last_access(self, at=None):
        if self.state != self.State.ACTIVE:
            raise ValueError("Membership is not active")
        if self.company.state != self.company.State.ACTIVE:
            raise ValueError("Company must be active")
        self.last_access_at = timezone.now()
        self.save(update_fields=["updated_at", "last_access_at"])

    @transaction.atomic
    def transfer_ownership(self, to_membership, actor=None):
        if to_membership.state != self.State.ACTIVE:
            raise ValueError("To membership must be active")
        if self.state != self.State.ACTIVE:
            raise ValueError("Membership is not active")
        if self.role != self.Role.OWNER:
            raise ValueError("Only owner is allowed")
        self.role = self.Role.ADMIN
        to_membership.role = self.Role.OWNER
        to_membership.save(updated_fields=["role", "updated_at"])
        self.save(update_fields=["role", "updated_at"])



# =========================================================
# Certification Types
# =========================================================

class CertificationType(BaseEntity):
    """Controlled list of certification categories."""

    # -----------------------
    # Enums
    # -----------------------

    class Category(models.TextChoices):
        ISO = "iso", _("Iso")
        PARTNER = "partner", _("Partner")
        GOV = "gov", _("Gov")
        OTHER = "other", _("Other")

    name = models.CharField(
        _("Certification Type"),
        max_length=150,
        unique=True,
    )
    code = models.CharField(
        _("Code"),
        max_length=100,
        blank=False,
        null= False,
        unique=True,
    )
    category = models.CharField(
        _("Category"),
        choices=Category.choices,
        default=Category.OTHER,
        null=False,
        blank=False,
    )
    is_active = models.BooleanField(
        _("Is Active"),
        default= False,
        null=False,
        blank=False,
    )
    description = models.TextField(
        _("Description"),
        blank=True,
        default="",
    )
    class Meta:
        verbose_name = _("Certification Type")
        verbose_name_plural = _("Certification Types")
        unique_together = ("name", "code")
        indexes = [
            models.Index(fields=["code", "name"])
        ]

    def __str__(self):
        return f'{self.name}-{self.category}'

    # -----------------------
    # Domain Methods
    # -----------------------

    @transaction.atomic
    def activate(self, actor=None):
        if self.is_active:
            raise ValueError("Type is already active")
        self.is_active = True,
        self.save(update_fields=["updated_at", "is_active"])

    @transaction.atomic
    def deactivate(self, actor=None):
        if not self.is_active:
            raise ValueError("Type is already inactive")
        self.is_active = False
        self.save(update_fields=["updated_at", "is_active"])

    @transaction.atomic
    def rename(self, new_name:str, actor=None):
        if not self.is_active:
            raise ValueError("Type is inactive")
        if not new_name or new_name == "":
            raise ValidationError("New name can't be empty or null")
        self.name = new_name
        self.save(update_fields=["updated_at", "name"])



# =========================================================
# Company Certifications
# =========================================================

class CompanyCertification(BaseEntity):
    """Certifications owned by a company."""

    # -----------------------
    # Enums
    # -----------------------

    class Status(models.TextChoices):
        NEW = "new", _("New")
        PENDING_VERIFICATION = "pending_verification", _("Pending Verification")
        ACTIVE = "active", _("Active")
        EXPIRED = "expired", _("Expired")
        REVOKED = "revoked", _("Revoked")
        SUPERSEDED = "superseded", _("Superseded")


    company = models.ForeignKey(
        Company,
        on_delete=models.CASCADE,
        related_name="certifications",
        verbose_name=_("Company")
    )

    certification_type = models.ForeignKey(
        CertificationType,
        on_delete=models.PROTECT,
        related_name="company_certifications",
        verbose_name=_("Certification Type")
    )

    certificate_name = models.CharField(
        _("Certificate Name"),
        max_length=255,
        null=False,
        blank=False,
    )

    status = models.CharField(
        _("Certification Status"),
        default=Status.NEW,
        choices=Status.choices,
        null=False,
        blank=False,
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
    verified_at = models.DateTimeField(
        _("Verified At"),
        blank=True,
        null=True,
    )
    verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="verified_certifications",
        verbose_name=_("Verified By")
    )

    class Meta:
        verbose_name = _("Company Certification")
        verbose_name_plural = _("Company Certifications")
        indexes = [
            models.Index(fields=["company"]),
            models.Index(fields=["certification_type"]),
        ]

    def __str__(self):
        return f"{self.certificate_name} ({self.company.name})"

    # -----------------------
    # Domain Methods
    # -----------------------

    @transaction.atomic
    def submit_for_verification(self, actor=None):
        if self.status == self.Status.PENDING_VERIFICATION:
            raise ValueError("Already sent for verification")
        if not self.certification_type or not self.issued_by \
            or self.document_file:
            raise ValueError("Must have base metadata")
        if self.status == self.Status.ACTIVE:
            raise ValueError("Certification is already active")
        self.status = self.Status.PENDING_VERIFICATION
        self.save(update_fields=["updated_at", "status"])

    @transaction.atomic
    def mark_verified(self):
        if self.status == self.Status.ACTIVE:
            raise ValueError("Certification is already active")
        if self.status == self.Status.REVOKED \
            or self.status == self.Status.EXPIRED:
            raise ValueError("Certification is either revoked or expired")
        if self.status == self.Status.NEW:
            raise ValueError("Certification must be submitted for verification")
        if not self.certification_type.is_active:
            raise ValueError("Certification type is not active")
        self.status = self.Status.ACTIVE
        self.verified_at = timezone.now()
        self.save(update_fields=["updated_at", "status",
                                 "verified_at", "verified_by"])
        


