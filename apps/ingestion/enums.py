from django.db import models
from django.utils.translation import gettext_lazy as _


class IngestionState(models.TextChoices):
    CREATED = "created", _("Created")
    VALIDATING = "validating", _("Validating")
    SCANNING = "scanning", _("Scanning")
    OCR = "ocr", _("OCR")
    CHUNKING = "chunking", _("Chunking")
    EMBEDDING = "embedding", _("Embedding")
    VECTOR_PUSH = "vector_push", _("Vector Push")
    VERIFIED = "verified", _("Verified")
    FAILED = "failed", _("Failed")
    RETRYING = "retrying", _("Retrying")
    CANCELLED = "cancelled", _("Cancelled")


class StepStatus(models.TextChoices):
    STARTED = "started", _("Started")
    COMPLETED = "completed", _("Completed")
    FAILED = "failed", _("Failed")
    RETRYING = "retrying", _("Retrying")
    CANCELLED = "cancelled", _("Cancelled")
    SKIPPED = "skipped", _("Skipped")
