from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("bot_management", "0010_botruntimestatus_contract_errors")]

    operations = [
        migrations.AlterField(
            model_name="botaction",
            name="scope",
            field=models.CharField(
                choices=[("any", "Любой чат"), ("private", "Личный диалог"), ("group", "Группа")],
                default="any",
                max_length=100,
            ),
        ),
    ]
