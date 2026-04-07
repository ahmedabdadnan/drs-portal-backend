import uuid

from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        ("users", "0003_permission_roleassignment_rolepermission_and_more"),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.CreateModel(
                    name="Department",
                    fields=[
                        ("id", models.UUIDField(primary_key=True, serialize=False, editable=False, unique=True, default=uuid.uuid4)),
                        ("name", models.CharField(max_length=150, verbose_name="Department Name")),
                        ("description", models.TextField(blank=True, max_length=255, verbose_name="Description")),
                        ("created_at", models.DateTimeField(auto_now_add=True, verbose_name="Created At")),
                        ("updated_at", models.DateTimeField(auto_now_add=True, verbose_name="Updated At")),
                    ],
                    options={"db_table": "users_department"},
                )
            ],
            database_operations=[],
        ),
    ]
