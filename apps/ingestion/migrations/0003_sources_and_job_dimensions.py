from django.db import migrations, models
import django.db.models.deletion
import django.utils.timezone
import uuid


class Migration(migrations.Migration):
    dependencies = [
        ("companies", "0004_companymembership_alignment"),
        ("documents", "0005_remove_project_file_hash_unique"),
        ("ingestion", "0002_alter_ingestionjob_idempotency_key"),
        ("projects", "0002_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="DataSource",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True, verbose_name="Created At")),
                ("updated_at", models.DateTimeField(auto_now=True, verbose_name="Updated At")),
                ("name", models.CharField(max_length=120)),
                (
                    "source_type",
                    models.CharField(
                        choices=[("document", "Document"), ("whatsapp", "WhatsApp"), ("email", "Email"), ("odoo", "Odoo")],
                        max_length=20,
                    ),
                ),
                ("status", models.CharField(choices=[("active", "Active"), ("paused", "Paused"), ("error", "Error")], default="active", max_length=20)),
                ("sync_mode", models.CharField(choices=[("batch", "Batch"), ("realtime", "Near Realtime"), ("hybrid", "Hybrid")], default="hybrid", max_length=20)),
                ("credentials_ref", models.CharField(blank=True, default="", max_length=255)),
                ("config", models.JSONField(blank=True, default=dict)),
                ("omit_filters", models.JSONField(blank=True, default=list)),
                ("last_synced_at", models.DateTimeField(blank=True, null=True)),
                (
                    "company",
                    models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="data_sources", to="companies.company"),
                ),
            ],
            options={"indexes": [models.Index(fields=["company", "source_type", "status"], name="ingestion_d_company_45d639_idx")]},
        ),
        migrations.CreateModel(
            name="SourceSyncJob",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True, verbose_name="Created At")),
                ("updated_at", models.DateTimeField(auto_now=True, verbose_name="Updated At")),
                ("status", models.CharField(choices=[("started", "Started"), ("completed", "Completed"), ("failed", "Failed")], default="started", max_length=20)),
                ("sync_cursor", models.CharField(blank=True, default="", max_length=255)),
                ("window_start", models.DateTimeField(blank=True, null=True)),
                ("window_end", models.DateTimeField(blank=True, null=True)),
                ("ingested_count", models.PositiveIntegerField(default=0)),
                ("failed_count", models.PositiveIntegerField(default=0)),
                ("last_error", models.TextField(blank=True, default="")),
                ("started_at", models.DateTimeField(auto_now_add=True)),
                ("completed_at", models.DateTimeField(blank=True, null=True)),
                (
                    "source",
                    models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="sync_jobs", to="ingestion.datasource"),
                ),
            ],
            options={"indexes": [models.Index(fields=["source", "status", "started_at"], name="ingestion_s_source__43ecf5_idx")]},
        ),
        migrations.CreateModel(
            name="SourceItem",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True, verbose_name="Created At")),
                ("updated_at", models.DateTimeField(auto_now=True, verbose_name="Updated At")),
                ("external_id", models.CharField(max_length=255)),
                ("content_type", models.CharField(blank=True, default="", max_length=100)),
                ("content_text", models.TextField(blank=True, default="")),
                ("content_metadata", models.JSONField(blank=True, default=dict)),
                ("checksum", models.CharField(blank=True, default="", max_length=128)),
                ("version_key", models.CharField(blank=True, default="", max_length=255)),
                ("ingested_at", models.DateTimeField(default=django.utils.timezone.now)),
                ("is_latest", models.BooleanField(default=True)),
                ("category", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="source_items", to="documents.category")),
                ("company", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="source_items", to="companies.company")),
                ("project", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="source_items", to="projects.project")),
                ("source", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="items", to="ingestion.datasource")),
            ],
            options={
                "indexes": [
                    models.Index(fields=["source", "external_id"], name="ingestion_s_source__afbdd9_idx"),
                    models.Index(fields=["company", "project"], name="ingestion_s_company_44fa3f_idx"),
                ]
            },
        ),
        migrations.AddField(
            model_name="ingestionjob",
            name="category",
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="ingestion_jobs", to="documents.category"),
        ),
        migrations.AddField(
            model_name="ingestionjob",
            name="source_item",
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="ingestion_jobs", to="ingestion.sourceitem"),
        ),
        migrations.AddField(
            model_name="ingestionjob",
            name="source_type",
            field=models.CharField(
                choices=[("document", "Document"), ("whatsapp", "WhatsApp"), ("email", "Email"), ("odoo", "Odoo")],
                default="document",
                max_length=20,
            ),
        ),
        migrations.AddField(
            model_name="ingestionjob",
            name="vector_namespace",
            field=models.CharField(blank=True, default="", max_length=120),
        ),
        migrations.AddConstraint(
            model_name="datasource",
            constraint=models.UniqueConstraint(fields=("company", "name", "source_type"), name="ingestion_datasource_unique"),
        ),
        migrations.AddConstraint(
            model_name="sourceitem",
            constraint=models.UniqueConstraint(fields=("source", "external_id", "version_key"), name="ingestion_sourceitem_unique"),
        ),
    ]
