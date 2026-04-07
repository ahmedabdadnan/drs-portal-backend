from django.db import migrations


def seed_defaults(apps, schema_editor):
    Company = apps.get_model("companies", "Company")
    ModelProvider = apps.get_model("ai_config", "ModelProvider")
    ModelRegistration = apps.get_model("ai_config", "ModelRegistration")
    OrchestratorConfig = apps.get_model("ai_config", "OrchestratorConfig")

    for company in Company.objects.all()[:1]:
        provider, _ = ModelProvider.objects.get_or_create(
            company=company,
            slug="ollama-local",
            defaults={
                "name": "Ollama Local",
                "provider_type": "ollama",
                "base_url": "http://ollama.default.svc:11434",
                "is_available": True,
                "last_health_status": "unknown",
            },
        )
        chat_model, _ = ModelRegistration.objects.get_or_create(
            company=company,
            provider=provider,
            model_id="qwen2.5:7b",
            defaults={"display_name": "Qwen 2.5 7B", "model_type": "chat", "context_window": 8192, "max_output_tokens": 4096},
        )
        embed_model, _ = ModelRegistration.objects.get_or_create(
            company=company,
            provider=provider,
            model_id="nomic-embed-text",
            defaults={"display_name": "Nomic Embed Text", "model_type": "embedding", "context_window": 8192},
        )
        OrchestratorConfig.objects.get_or_create(
            company=company,
            defaults={
                "classifier_model_id": chat_model.id,
                "default_embedding_model_id": embed_model.id,
                "synthesizer_model_id": chat_model.id,
            },
        )


def reverse_seed_defaults(apps, schema_editor):
    return


class Migration(migrations.Migration):
    dependencies = [
        ("ai_config", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(seed_defaults, reverse_seed_defaults),
    ]
