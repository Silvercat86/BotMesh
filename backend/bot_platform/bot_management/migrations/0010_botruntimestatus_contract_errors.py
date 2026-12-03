from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("bot_management", "0009_botruntimestatus")]

    operations = [
        migrations.AddField(
            model_name="botruntimestatus",
            name="contract_errors",
            field=models.JSONField(blank=True, default=list),
        ),
        migrations.AlterField(
            model_name="botruntimestatus",
            name="failure",
            field=models.CharField(
                blank=True,
                choices=[
                    ("invalid_config", "Настройки не прошли проверку"),
                    ("start_failed", "Ошибка запуска с новой конфигурацией"),
                    ("contract_mismatch", "Несовместимые контракты runner"),
                ],
                max_length=20,
            ),
        ),
    ]
