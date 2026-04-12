import uuid

from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError
from django.db import models
from django.utils.translation import gettext_lazy as _

from apps.projects.models import Project

class User(AbstractUser):
    id = models.UUIDField(
        _("ID"),
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )
    description = models.TextField(
        _("Description"),
        max_length=250,
        null=True,
        blank=True,
    )
    must_change_password = models.BooleanField(
        _("Password Expire"),
        default=False,
        null=True,
        blank=True,
    )
    token_version = models.PositiveBigIntegerField(
        _("Token Version"),
        default=1,
        blank=True,
    )
    department = models.ForeignKey(
        "departments.Department",
        on_delete=models.RESTRICT,
        related_name="user_department",
        null=True,
        blank=True,
    )
    position = models.CharField(
        _("Position"),
        max_length=100,
        blank=True,
        null=True,
    )

    class Meta:
        verbose_name = _("User")
        verbose_name_plural = _("Users")

    def rotate_token(self):
        self.token_version += 1
        self.save(update_fields=["token_version"])

class Role(models.Model):
    id = models.UUIDField(
        _("ID"),
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
        unique=True,
    )
    name = models.CharField(
        _("Name"),
        max_length=100,
        blank=False,
    )
    description = models.CharField(
        _("Description"),
        max_length=250,
        blank=True,
    )
    level = models.PositiveBigIntegerField(
        _("Level"),
        default=1,
        blank=False
    )
    permissions = models.JSONField(
        _("Permissions"),
        default=dict,
        blank=False,
    )
    created_at = models.DateTimeField(
        _("Created At"),
        auto_now_add=True,
        blank=False,
    )
    updated_at = models.DateTimeField(
        _("Updated At"),
        auto_now_add=True,
        blank=False,
    )
    def __str__(self):
        return self.name

    class Meta:
        verbose_name = _("Role")
        verbose_name_plural = _("Roles")

class UserProjectRole(models.Model):
    id = models.UUIDField(
        _("ID"),
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
        unique=True,
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="project_roles"
    )
    project = models.ForeignKey(
        Project,
        on_delete=models.CASCADE,
        related_name="user_roles"
    )
    role = models.ForeignKey(
        Role,
        on_delete=models.CASCADE,
    )
    is_active = models.BooleanField(
        default=True)
    assigned_at = models.DateTimeField(
        _("Assigned At"),
        auto_now_add=True,
    )

    created_at = models.DateTimeField(
        _("Created At"),
        auto_now_add=True,
        blank=False,
    )
    updated_at = models.DateTimeField(
        _("Updated At"),
        auto_now_add=True,
        blank=False,
    )
    class Meta:
        unique_together = ("user", "project")


class Permission(models.Model):
    class Scope(models.TextChoices):
        SYSTEM = "system", _("System")
        COMPANY = "company", _("Company")
        PROJECT = "project", _("Project")
        DEPARTMENT = "department", _("Department")

    id = models.UUIDField(_("ID"), primary_key=True, default=uuid.uuid4, editable=False, unique=True)
    code = models.CharField(_("Code"), max_length=150, unique=True)
    module = models.CharField(_("Module"), max_length=100, default="core")
    scope = models.CharField(_("Scope"), max_length=20, choices=Scope.choices, default=Scope.SYSTEM)
    is_active = models.BooleanField(_("Is Active"), default=True)
    description = models.CharField(_("Description"), max_length=250, blank=True)
    created_at = models.DateTimeField(_("Created At"), auto_now_add=True)
    updated_at = models.DateTimeField(_("Updated At"), auto_now=True)

    def __str__(self):
        return self.code

    class Meta:
        verbose_name = _("Permission")
        verbose_name_plural = _("Permissions")


class RolePermission(models.Model):
    id = models.UUIDField(_("ID"), primary_key=True, default=uuid.uuid4, editable=False, unique=True)
    role = models.ForeignKey(Role, on_delete=models.CASCADE, related_name="role_permissions")
    permission = models.ForeignKey(Permission, on_delete=models.CASCADE, related_name="permission_roles")
    created_at = models.DateTimeField(_("Created At"), auto_now_add=True)

    class Meta:
        unique_together = ("role", "permission")

    def __str__(self):
        return f"{self.role} -> {self.permission}"


class RoleAssignment(models.Model):
    class Scope(models.TextChoices):
        SYSTEM = "system", _("System")
        COMPANY = "company", _("Company")
        PROJECT = "project", _("Project")
        DEPARTMENT = "department", _("Department")

    id = models.UUIDField(_("ID"), primary_key=True, default=uuid.uuid4, editable=False, unique=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name=_("User"), on_delete=models.CASCADE, related_name="role_assignments")
    role = models.ForeignKey(Role, verbose_name=_("Role"), on_delete=models.CASCADE, related_name="role_assignments")
    scope = models.CharField(_("Scope"), max_length=20, choices=Scope.choices, default=Scope.SYSTEM)
    company = models.ForeignKey(
        "companies.Company", verbose_name=_("Company"), on_delete=models.CASCADE, null=True, blank=True, related_name="role_assignments"
    )
    project = models.ForeignKey(Project, verbose_name=_("Project"), on_delete=models.CASCADE, null=True, blank=True, related_name="role_assignments")
    department = models.ForeignKey(
        "departments.Department",
        verbose_name=_("Department"),
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="role_assignments",
    )
    is_active = models.BooleanField(_("Is Active"), default=True)
    created_at = models.DateTimeField(_("Created At"), auto_now_add=True)
    updated_at = models.DateTimeField(_("Updated At"), auto_now=True)

    class Meta:
        verbose_name = _("Role Assignment")
        verbose_name_plural = _("Role Assignments")
        indexes = [models.Index(fields=["user", "scope", "is_active"])]

    def __str__(self):
        return f"{self.user} - {self.role} ({self.scope})"

    def clean(self):
        scope_requirements = {
            self.Scope.SYSTEM: (False, False, False),
            self.Scope.COMPANY: (True, False, False),
            self.Scope.PROJECT: (False, True, False),
            self.Scope.DEPARTMENT: (False, False, True),
        }
        must_company, must_project, must_department = scope_requirements[self.scope]
        if bool(self.company_id) != must_company:
            raise ValidationError({"company": _("Company must be set only for company scope.")})
        if bool(self.project_id) != must_project:
            raise ValidationError({"project": _("Project must be set only for project scope.")})
        if bool(self.department_id) != must_department:
            raise ValidationError({"department": _("Department must be set only for department scope.")})
        if self.project_id and self.company_id:
            raise ValidationError({"company": _("Company must be empty when project scope is used.")})
        if self.department_id and (self.company_id or self.project_id):
            raise ValidationError({"department": _("Department scope cannot be combined with company or project.")})
        super().clean()


class DirectPermissionGrant(models.Model):
    class Scope(models.TextChoices):
        SYSTEM = "system", _("System")
        COMPANY = "company", _("Company")
        PROJECT = "project", _("Project")
        DEPARTMENT = "department", _("Department")

    id = models.UUIDField(_("ID"), primary_key=True, default=uuid.uuid4, editable=False, unique=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name=_("User"), on_delete=models.CASCADE, related_name="direct_permission_grants")
    permission = models.ForeignKey(Permission, verbose_name=_("Permission"), on_delete=models.CASCADE, related_name="direct_user_grants")
    scope = models.CharField(_("Scope"), max_length=20, choices=Scope.choices, default=Scope.SYSTEM)
    company = models.ForeignKey(
        "companies.Company", verbose_name=_("Company"), on_delete=models.CASCADE, null=True, blank=True, related_name="direct_permission_grants"
    )
    project = models.ForeignKey(
        Project, verbose_name=_("Project"), on_delete=models.CASCADE, null=True, blank=True, related_name="direct_permission_grants"
    )
    department = models.ForeignKey(
        "departments.Department",
        verbose_name=_("Department"),
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="direct_permission_grants",
    )
    is_grant = models.BooleanField(default=True)
    is_active = models.BooleanField(_("Is Active"), default=True)
    reason = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(_("Created At"), auto_now_add=True)
    updated_at = models.DateTimeField(_("Updated At"), auto_now=True)

    class Meta:
        indexes = [models.Index(fields=["user", "is_active", "is_grant"])]

    def __str__(self):
        return f"{self.user} - {self.permission} ({'grant' if self.is_grant else 'deny'})"

    def clean(self):
        scope_requirements = {
            self.Scope.SYSTEM: (False, False, False),
            self.Scope.COMPANY: (True, False, False),
            self.Scope.PROJECT: (False, True, False),
            self.Scope.DEPARTMENT: (False, False, True),
        }
        must_company, must_project, must_department = scope_requirements[self.scope]
        if bool(self.company_id) != must_company:
            raise ValidationError({"company": _("Company must be set only for company scope.")})
        if bool(self.project_id) != must_project:
            raise ValidationError({"project": _("Project must be set only for project scope.")})
        if bool(self.department_id) != must_department:
            raise ValidationError({"department": _("Department must be set only for department scope.")})
        if self.project_id and self.company_id:
            raise ValidationError({"company": _("Company must be empty when project scope is used.")})
        if self.department_id and (self.company_id or self.project_id):
            raise ValidationError({"department": _("Department scope cannot be combined with company or project.")})
        super().clean()
