import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("departments", "0001_initial"),
        ("users", "0003_permission_roleassignment_rolepermission_and_more"),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            state_operations=[migrations.DeleteModel(name="Department")],
            database_operations=[],
        ),
        migrations.AlterField(
            model_name="user",
            name="department",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.RESTRICT,
                related_name="user_department",
                to="departments.department",
            ),
        ),
        migrations.AlterField(
            model_name="permission",
            name="scope",
            field=models.CharField(
                choices=[
                    ("system", "System"),
                    ("company", "Company"),
                    ("project", "Project"),
                    ("department", "Department"),
                ],
                default="system",
                max_length=20,
                verbose_name="Scope",
            ),
        ),
        migrations.AddField(
            model_name="roleassignment",
            name="department",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.CASCADE,
                related_name="role_assignments",
                to="departments.department",
            ),
        ),
        migrations.AlterField(
            model_name="roleassignment",
            name="scope",
            field=models.CharField(
                choices=[
                    ("system", "System"),
                    ("company", "Company"),
                    ("project", "Project"),
                    ("department", "Department"),
                ],
                default="system",
                max_length=20,
                verbose_name="Scope",
            ),
        ),
        migrations.AddField(
            model_name="directpermissiongrant",
            name="department",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.CASCADE,
                related_name="direct_permission_grants",
                to="departments.department",
            ),
        ),
        migrations.AlterField(
            model_name="directpermissiongrant",
            name="scope",
            field=models.CharField(
                choices=[
                    ("system", "System"),
                    ("company", "Company"),
                    ("project", "Project"),
                    ("department", "Department"),
                ],
                default="system",
                max_length=20,
                verbose_name="Scope",
            ),
        ),
    ]
