import uuid

from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("companies", "0004_companymembership_alignment"),
        ("ingestion", "0003_sources_and_job_dimensions"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="SecretVaultEntry",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True, verbose_name="Created At")),
                ("updated_at", models.DateTimeField(auto_now=True, verbose_name="Updated At")),
                ("provider", models.CharField(default="internal", max_length=30)),
                ("secret_type", models.CharField(default="source_credentials", max_length=50)),
                ("key_version", models.PositiveIntegerField(default=1)),
                ("nonce", models.CharField(max_length=128)),
                ("ciphertext", models.TextField()),
                ("metadata", models.JSONField(blank=True, default=dict)),
                ("rotated_at", models.DateTimeField(blank=True, null=True)),
                ("company", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="vault_entries", to="companies.company")),
                ("created_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, to=settings.AUTH_USER_MODEL)),
            ],
            options={"indexes": [models.Index(fields=["company", "provider", "created_at"], name="ingestion_s_company_123f4d_idx")]},
        ),
    ]
