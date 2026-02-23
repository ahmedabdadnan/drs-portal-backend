import uuid
from django.db import models
from django.contrib.auth.models import AbstractUser
from django.utils.translation import gettext_lazy as _
from apps.projects.models import Project
from django.conf import settings


class Department(models.Model):
    id = models.UUIDField(
        _("ID"),
        primary_key=True,
        default= uuid.uuid4,
        editable=False,
        unique=True,
    )
    name = models.CharField(
        _("Department Name"),
        max_length=150,
        blank=False,
    )
    description = models.TextField(
        _("Description"),
        max_length=255,
        blank=True,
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
        Department,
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
