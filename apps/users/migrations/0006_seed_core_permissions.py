from django.db import migrations


PERMISSIONS = [
    ("users.department.manage", "users", "system", "Manage departments"),
    ("users.manage", "users", "system", "Manage users"),
    ("users.role.manage", "users", "system", "Manage roles"),
    ("users.project_role.manage", "users", "project", "Manage legacy project roles"),
    ("users.permission.manage", "users", "system", "Manage permissions and role bindings"),
    ("users.role.assign", "users", "company", "Assign roles to users"),
    ("users.permission.grant", "users", "company", "Grant/deny direct permissions"),
    ("companies.manage", "companies", "company", "Manage companies"),
    ("companies.membership.manage", "companies", "company", "Manage company memberships"),
    ("companies.certification.manage", "companies", "company", "Manage certification types and company certifications"),
    ("projects.manage", "projects", "company", "Manage projects"),
    ("projects.membership.manage", "projects", "project", "Manage project memberships"),
    ("projects.access.manage", "projects", "project", "Manage project company access"),
    ("documents.category.manage", "documents", "company", "Manage categories"),
    ("documents.tag.manage", "documents", "company", "Manage tags"),
    ("documents.manage", "documents", "company", "Manage documents"),
    ("documents.version.manage", "documents", "company", "Manage document versions"),
    ("documents.chunk.manage", "documents", "company", "Manage document chunks"),
    ("ingestion.status.read", "ingestion", "system", "Read ingestion service status"),
    ("audit.status.read", "audit", "system", "Read audit service status"),
    ("ingestion.job.view", "ingestion", "company", "View ingestion jobs"),
    ("ingestion.job.retry", "ingestion", "company", "Retry ingestion jobs"),
    ("ingestion.job.cancel", "ingestion", "company", "Cancel ingestion jobs"),
    ("ingestion.job.force_reindex", "ingestion", "company", "Force re-index for ingestion jobs"),
    ("ingestion.metrics.view", "ingestion", "company", "View ingestion metrics"),
    ("ingestion.vector.sync_status", "ingestion", "company", "View vector sync status"),
    ("ingestion.pipeline.configure", "ingestion", "company", "Manage ingestion pipeline config"),
    ("ingestion.source.manage", "ingestion", "company", "Manage data sources"),
    ("ingestion.source.sync", "ingestion", "company", "Run source sync operations"),
    ("ingestion.source.owner_controls", "ingestion", "company", "Manage source owner controls"),
    ("ingestion.source.credentials.rotate", "ingestion", "company", "Rotate source credentials"),
    ("ingestion.source.credentials.test", "ingestion", "company", "Test source credentials"),
    ("ingestion.source.view", "ingestion", "company", "View source jobs and items"),
]


def seed_permissions(apps, schema_editor):
    Permission = apps.get_model("users", "Permission")
    for code, module, scope, description in PERMISSIONS:
        Permission.objects.get_or_create(
            code=code,
            defaults={"module": module, "scope": scope, "description": description, "is_active": True},
        )


def reverse_seed_permissions(apps, schema_editor):
    Permission = apps.get_model("users", "Permission")
    Permission.objects.filter(code__in=[code for code, _, _, _ in PERMISSIONS]).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("users", "0005_seed_ai_config_permissions"),
    ]

    operations = [
        migrations.RunPython(seed_permissions, reverse_seed_permissions),
    ]

