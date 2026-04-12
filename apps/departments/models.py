import uuid

from django.db import models
from django.utils.translation import gettext_lazy as _


class Department(models.Model):
    id = models.UUIDField(_("ID"), primary_key=True, default=uuid.uuid4, editable=False, unique=True)
    name = models.CharField(_("Department Name"), max_length=150, blank=False)
    description = models.TextField(_("Description"), max_length=255, blank=True)
    created_at = models.DateTimeField(_("Created At"), auto_now_add=True, blank=False)
    updated_at = models.DateTimeField(_("Updated At"), auto_now_add=True, blank=False)

    class Meta:
        db_table = "users_department"
        verbose_name = _("Department")
        verbose_name_plural = _("Departments")

    def __str__(self):
        return self.name
