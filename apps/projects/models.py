import uuid
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from django.conf import settings
from apps.companies.models import Company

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
    created_at = models.DateTimeField(
        _("Created At"),
        auto_now_add=True,
        blank=False,
        null=False,
    )
    updated_at = models.DateTimeField(
        _("Updated At"),
        auto_now=True,
        null=False,
        blank=False,
    )

    class Meta:
        abstract = True


# =========================================================
# Project Aggregate Root
# =========================================================

class Project(BaseEntity):

    # -----------------------
    # Enums
    # -----------------------

    class State(models.TextChoices):
        ACTIVE = "active", _("Active")
        SUSPENDED = "suspended", _("Suspended")
        ARCHIVED = "archived", _("Archived")

    # - Identity
    # -----------------------
    name = models.CharField(
        _("Name"),
        max_length=150,
        blank=False
    )
    company = models.ForeignKey(
        Company,
        on_delete=models.PROTECT,
        related_name="projects",
        verbose_name=_("Company"),
    )
    code = models.CharField(
        _("Project Code"),
        max_length=150,
        blank=False,
        null=False,
    )
    description = models.TextField(
        _("Description"),
        blank=True,
        null=False,
    )
    website_url = models.URLField(
        _("Website"),
        blank=True,
        default="",
    )
   

    # - Life Cycle & Security
    # -----------------------
    state = models.CharField(
        _("Project State"),
        choices=State.choices,
        default=State.ACTIVE,
        blank=False,
        null=False,
    )
    state_reason = models.CharField(
        _("State Reason"),
        max_length=255,
        null=True,
        blank=True,
    )
    suspended_at = models.DateTimeField(
        _("Suspended At"),
        null=True,
        blank=True,
    )
    archived_at = models.DateTimeField(
        _("Archived At"),
        null=True,
        blank=True,
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="user_projects",
        null=True,
        blank=True,
        verbose_name=_("Created By"),
    )

    # - Constraints & indexing
    # ------------------------
    class Meta:
        verbose_name = _("Project")
        verbose_name_plural = _("Projects")
        constraints = [
            models.UniqueConstraint(fields=["company", "name"],
                                    name="uq_project_company_name"),
            models.UniqueConstraint(fields=["company", "code"],
                                    name="uq_project_company_code"),
        ]
        indexes = [
            models.Index(fields=["company", "state"],
                         name="ix_project_company_state"),
            models.Index(fields=["company", "updated_at"],
                         name="ix_project_company_updated"),
            models.Index(fields=["state"], name="ix_project_state"),
        ]

    def __str__(self) -> str:
        return f'{self.name}-{self.code}'

    # -----------------------
    # Domain Methods
    # -----------------------

    # - Life Cycle
    # -----------------------

    def activate(self, reason: str | None = None, actor=None):
        if self.company.state != self.company.State.ACTIVE:
            raise ValueError("Company must be active to activate the project")
        if self.state == self.State.ACTIVE:
            return
        if self.state == self.State.ARCHIVED:
            raise ValueError("Project is Archived")
        self.state = self.State.ACTIVE
        self.suspended_at = None
        self.archived_at = None
        self.state_reason = None
        self.save(update_fields=["state", "suspended_at",
                                 "archived_at", "state_reason",
                                 "updated_at"])

    def suspend(self, reason: str, actor=None):
        if self.state == self.State.ARCHIVED:
            raise ValueError("Project is archived")
        if self.state == self.State.SUSPENDED:
            raise ValueError("Project is already suspended")
        self.state = self.State.SUSPENDED
        self.state_reason = reason
        self.suspended_at = timezone.now()
        self.save(update_fields=["state", "state_reason",
                                 "suspended_at", "updated_at"])

    def archive(self, actor=None, reason: str | None = None):
        if self.state == self.State.ARCHIVED:
            raise ValueError("Project is already archived")
        self.state = self.State.ARCHIVED
        self.state_reason = reason
        self.archived_at = timezone.now()
        self.save(update_fields=["state", "state_reason",
                                 "archived_at", "updated_at"])


    # - Mutations
    # -----------------------

    def rename(self, new_name: str, actor=None):
        new_name = (new_name or "").strip()
        if not new_name:
            raise ValueError("New name must not be empty")
        if self.state == self.State.ARCHIVED:
            raise ValueError("Can't rename: project is archived")
        self.name = new_name
        self.save(update_fields=["name", "updated_at"])


# =========================================================
# ProjectCompanyAccess (collaboration: company ↔ project)
# =========================================================
class ProjectCompanyAccess(BaseEntity):
    """ Project can be a colab between companies"""

    # -----------------------
    # Enums
    # -----------------------

    class AccessLevel(models.TextChoices):
        READ = 'read', _("Read")
        CONTRIBUTE_DOCS = "contribute_docs", _("Contribute Documents")
        MANAGE = "manage", _("Manage")

    class AccessState(models.TextChoices):
        ACTIVE = "active", _("Active")
        REVOKED = "revoked", _("Revoked")

    # - Identity
    # -----------------------
    project = models.ForeignKey(
        Project,
        on_delete=models.PROTECT,
        related_name="company_project",
        verbose_name=_("Project Of a Company"),
        null=False,
        blank=False,
    )
    company = models.ForeignKey(
        Company,
        on_delete=models.PROTECT,
        related_name="project_company",
        verbose_name=_("Company to access"),
        null=False,
        blank=False,
    )

    # - Security
    # -----------------------
    access_level = models.CharField(
        _("Access Level"),
        max_length=50,
        choices=AccessLevel.choices,
        default=AccessLevel.READ,
        null=False,
        blank=False,
    )
    state = models.CharField(
        _("Access State"),
        default=AccessState.ACTIVE,
        choices=AccessState.choices,
        blank=False,
        null=False
    )
    granted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="access_granted",
        null=True,
        blank=True,
        verbose_name=_("Granted By")
    )
    granted_at = models.DateTimeField(
        _("Granted At"),
        auto_now_add=True,
        blank=True,
        null=True,
    )
    revoked_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="access_revoked",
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

    class Meta:
        verbose_name = _("Project Company Access")
        verbose_name_plural = _("Project Company Accesses")
        constraints = [
            models.UniqueConstraint(fields=["project","company"],
                                    name="unique_project_per_company"),
        ]
        indexes = [
            models.Index(fields=["project", "state"]),
            models.Index(fields=["company", "state"]),
            models.Index(fields=["project", "access_level"]),
        ]

    # -----------------------
    # Domain Methods
    # -----------------------

    def grant(self, level, actor=None):
        if self.project.company_id == self.company_id: # type: ignore
            raise ValueError("Project already belongs to the company")
        if self.company.state != self.company.State.ACTIVE:
            raise ValueError("Company must be active")
        if self.state == self.AccessState.REVOKED:
            raise ValueError("Access is revoked")
        self.access_level = level
        self.state = self.AccessState.ACTIVE
        self.granted_at = timezone.now()
        self.granted_by = actor
        self.save(update_fields=["access_level",
                                 "state","granted_at",
                                 "granted_by", "updated_at"])

    def revoke(self, reason: str, actor=None):
        if self.state == self.AccessState.REVOKED:
            raise ValueError("Access already revoked")
        self.state = self.AccessState.REVOKED
        self.revoke_reason = reason
        self.revoked_at = timezone.now()
        self.revoked_by = actor
        self.save(update_fields=["state", "revoke_reason",
                                 "revoked_at", "revoked_by",
                                 "updated_at"])


# =========================================================
# ProjectMembership Entity
# =========================================================

class ProjectMembership(BaseEntity):

    # -----------------------
    # Enums
    # -----------------------

    class ProjectRole(models.TextChoices):
        PROJECT_ADMIN = "project_admin", _("Project Admin")
        EDITOR = "editor", _("Editor")
        VIEWER = "viewer", _("Viewer")
        AUDITOR = "auditor", _("Auditor")

    class State(models.TextChoices):
        ACTIVE = "active", _("Active")
        SUSPENDED = "suspended", _("Suspended")
        REVOKED = "revoked", _("Revoked")

    # - Identity
    # -----------------------

    project = models.ForeignKey(
        Project,
        on_delete=models.PROTECT,
        related_name="memberships",
        blank=False,
        null=False,
        verbose_name=_("Project")
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="project_memberships",
        blank=False,
        null=False,
        verbose_name=_("User")
    )
    role = models.CharField(
        _("Role in Project"),
        default=ProjectRole.VIEWER,
        choices=ProjectRole.choices,
        blank=False,
        null=False,
    )

    # - Life Cycle
    # -----------------------

    state = models.CharField(
        _("Membership State"),
        default=State.ACTIVE,
        choices=State.choices,
        blank=False,
        null=False,
    )
    revoked_reason = models.TextField(
        _("Revoke Reason"),
        null=True,
        blank=True,
    )
    revoked_at = models.DateTimeField(
        _("Revoked At"),
        null=True,
        blank=True,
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
    joined_at = models.DateTimeField(
        _("Joined At"),
        auto_now_add=True,
        null=False,
        blank=False,
    )

    class Meta:
        verbose_name = _("Project Membership")
        verbose_name_plural = _("Project Memberships")
        constraints = [
            models.UniqueConstraint(fields=["project", "user"],
                                    name="unique_user_project")
        ]
        indexes = [
            models.Index(fields=["project", "role"]),
            models.Index(fields=["project", "state"]),
            models.Index(fields=["user", "state"]),
        ]

    # -----------------------
    # Domain Methods
    # -----------------------

    def activate(self, actor=None):
        if self.state == self.State.ACTIVE:
            return
        if self.state == self.State.REVOKED:
            raise ValueError("Cannot activate a revoked membership")
        if self.project.state != self.project.State.ACTIVE:
            raise ValueError("Project must be active")
        self.state = self.State.ACTIVE
        self.suspended_at = None
        self.suspend_reason = None
        self.save(update_fields=["state", "suspended_at",
                                 "suspend_reason", "updated_at"])

    def suspend(self, reason: str = "", actor=None):
        if self.project.state != self.project.State.ACTIVE:
            raise ValueError("Project must be active")
        if self.state == self.State.REVOKED:
            raise ValueError("Cannot suspend a revoked membership")
        if self.state == self.State.SUSPENDED:
            raise ValueError("Membership is already suspended")
        self.state = self.State.SUSPENDED
        self.suspend_reason = reason
        self.suspended_at = timezone.now()
        self.save(update_fields=["state", "suspend_reason",
                                 "suspended_at", "updated_at"])

    def revoke(self, reason: str = "", actor=None):
        if self.project.state != self.project.State.ACTIVE:
            raise ValueError("Project must be active")
        if self.state == self.State.REVOKED:
            raise ValueError("Membership already revoked")
        self.state = self.State.REVOKED
        self.revoked_reason = reason
        self.revoked_at = timezone.now()
        self.save(update_fields=["state", "revoked_reason",
                                 "revoked_at", "updated_at"])
