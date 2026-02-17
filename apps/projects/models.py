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

    created_at = models.DateTimeField(_("Created At"), auto_now_add=True)
    updated_at = models.DateTimeField(_("Updated At"), auto_now=True)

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
        unique=True,
        blank=False,
        null=False,
    )
    description = models.TextField(
        _("Description"),
        blank=True,
        null=False,
    )

    # - Life Cycle & Security
    # -----------------------
    state = models.CharField(
        _("Company State"),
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
        constraints = [
            models.Index(fields=["company", "state"]),
            models.Index(fields=["company", "updated_at"]),
            models.Index(fields=["state"]),
        ]
        unique = [
            models.UniqueConstraint(fields=["company", "name"]),
            models.UniqueConstraint(fields=["company", "code"]),
        ]

    def __str__(self) -> str:
        return f'{self.name}-{self.code}'

    # -----------------------
    # Domain Methods
    # -----------------------

    # - Life Cycle
    # -----------------------

    def activate(self, reason: str, actor=None):
        try:
            if self.company.state != self.company.State.ACTIVE:
                raise Exception("Company must be active, to activate the project")
            if self.state == self.State.ACTIVE:
                return
            self.state = self.State.ACTIVE
            self.suspended_at = None
            self.state_reason = None
            self.save(update_fields=["state",
                                     "suspended_at",
                                     "state_reason"])
        except Exception as ex:
            return ex.__str__()

    def suspend(self, reason: str, actor:None):
        try:
            if self.state == self.State.ARCHIVED:
                raise Exception("Project is archived")
            if self.state == self.State.SUSPENDED:
                raise Exception("Project is already suspended")
            self.state = self.State.SUSPENDED
            self.state_reason = reason
            self.suspended_at = timezone.now()
            self.save(update_fields=["state",
                                     "state_reason",
                                     "suspended_at"])
        except Exception as ex:
            return ex.__str__()

    def archive(self, actor=None, reason=None):
        try:
            if self.state == self.State.ARCHIVED:
                raise Exception("Project is already archived")
            self.state = self.State.ARCHIVED
            self.archived_at = timezone.now()
            self.save(update_fields=["state",
                                     "archived_at"])
        except Exception as ex:
            return ex.__str__()


    # - Mutations
    # -----------------------

    def rename(self, new_name: str):
        try:
            if new_name is None:
                raise Exception("New name must not be empty or null")
            if self.state == self.State.ARCHIVED:
                raise Exception("Can't rename, project is Archived")
            self.name = new_name
            self.save(update_fields=["name",
                                     "updated_at"])
        except Exception as ex:
            return ex.__str__()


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
    

