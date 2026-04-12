from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("companies", "0004_companymembership_alignment"),
        ("ai_config", "0002_seed_defaults"),
    ]

    operations = [
        migrations.AddField(
            model_name="agentdefinition",
            name="availability",
            field=models.CharField(
                choices=[
                    ("company_only", "Company Only"),
                    ("selected_companies", "Selected Companies"),
                    ("all_companies", "All Companies"),
                ],
                default="company_only",
                max_length=30,
            ),
        ),
        migrations.AddField(
            model_name="agentdefinition",
            name="available_companies",
            field=models.ManyToManyField(blank=True, related_name="shared_agent_definitions", to="companies.company"),
        ),
    ]
