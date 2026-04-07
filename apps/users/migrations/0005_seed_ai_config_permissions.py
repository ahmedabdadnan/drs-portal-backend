from django.db import migrations


PERMISSIONS = [
    ("ai_config.provider.view", "ai_config", "company", "View model providers"),
    ("ai_config.provider.manage", "ai_config", "company", "Create/edit model providers"),
    ("ai_config.model.view", "ai_config", "company", "View model registry"),
    ("ai_config.model.manage", "ai_config", "company", "Create/edit model registrations"),
    ("ai_config.config.view", "ai_config", "company", "View orchestrator config"),
    ("ai_config.config.manage", "ai_config", "company", "Edit orchestrator config"),
    ("ai_config.agent.view", "ai_config", "company", "View agent definitions"),
    ("ai_config.agent.create", "ai_config", "company", "Create agents"),
    ("ai_config.agent.edit", "ai_config", "company", "Edit agent prompts and config"),
    ("ai_config.agent.sync", "ai_config", "company", "Sync agents to orchestrator"),
    ("ai_config.agent.disable", "ai_config", "company", "Disable/archive agents"),
    ("ai_config.telemetry.view", "ai_config", "company", "View orchestrator request logs"),
    ("ai_config.telemetry.export", "ai_config", "company", "Export telemetry data"),
    ("ai_config.budget.view", "ai_config", "company", "View token budget status"),
    ("ai_config.budget.manage", "ai_config", "company", "Set token budget limits"),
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
    Permission.objects.filter(code__startswith="ai_config.").delete()


class Migration(migrations.Migration):
    dependencies = [
        ("users", "0004_department_scope_and_refactor"),
    ]

    operations = [
        migrations.RunPython(seed_permissions, reverse_seed_permissions),
    ]
