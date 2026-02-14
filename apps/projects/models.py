from django.db import models
from django.utils.translation import gettext_lazy as _
import uuid

class Project(models.Model):
    id = models.UUIDField(
        _("ID"),
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
        unique=True,
    )
    name = models.CharField(
        _("Name"),
        max_length=150,
        blank=False
    )
    code = models.CharField(
        _("Project Code"),
        max_length=150,
        unique=True,
        blank=False,
    )
    description = models.CharField(
        _("Description"),
        max_length=255,
        blank=True,
    )

    is_active = models.BooleanField(
        _("Is Active"),
        default=True,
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
    def __str__(self) -> str:
        return self.name
