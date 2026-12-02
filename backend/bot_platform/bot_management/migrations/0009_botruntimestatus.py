import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("bot_management", "0008_servicedefinition_remove_bot_actions_and_more")]

    operations = [
        migrations.CreateModel(
            name="BotRuntimeStatus",
            fields=[
                ("bot", models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, primary_key=True, related_name="runtime_status", serialize=False, to="bot_management.bot")),
                ("applied_version", models.PositiveBigIntegerField(null=True)),
                ("failed_version", models.PositiveBigIntegerField(null=True)),
                ("failure", models.CharField(blank=True, choices=[("invalid_config", "Настройки не прошли проверку"), ("start_failed", "Ошибка запуска с новой конфигурацией")], max_length=20)),
                ("reported_at", models.DateTimeField()),
                ("runner", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to="bot_management.botrunner")),
            ],
        ),
    ]
