from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("bot_management", "0011_alter_botaction_scope")]

    operations = [
        migrations.AlterModelOptions(
            name="botaction",
            options={"verbose_name": "Событие", "verbose_name_plural": "События"},
        ),
        migrations.AlterField(
            model_name="botaction",
            name="type",
            field=models.CharField(
                choices=[
                    ("command", "Команда"),
                    ("callback", "Нажатие кнопки"),
                    ("chat_member_join", "Участник вступил в чат"),
                    ("chat_member_leave", "Участник покинул чат"),
                    ("other", "Другое событие"),
                ],
                default="command",
                max_length=30,
            ),
        ),
    ]
