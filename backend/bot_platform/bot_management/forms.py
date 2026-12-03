from uuid import uuid4

from django import forms
from django.db.models import Q

from communication.models import Chat
from .builtin_catalog import ACTION_DETAILS
from .models import Bot, BotAction, BotPlugin, BotService


class BotForm(forms.ModelForm):
    bot_name = forms.CharField(
        label="Название бота",
        max_length=100,
        widget=forms.TextInput(attrs={"autocomplete": "off"}),
    )
    token = forms.CharField(
        label="Токен мессенджера",
        required=False,
        widget=forms.Textarea(
            attrs={
                "autocomplete": "off",
                "rows": 1,
                "spellcheck": "false",
                "style": "resize:none;min-height:44px",
            }
        ),
    )

    class Meta:
        model = Bot
        fields = ["platform", "runner", "token", "available_plugins", "is_active"]
        labels = {
            "platform": "Платформа",
            "runner": "Runner",
            "available_plugins": "Доступные модули",
            "is_active": "Бот включён",
        }
        widgets = {
            "available_plugins": forms.CheckboxSelectMultiple(),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            self.fields["bot_name"].initial = self.instance.name
            self.fields["token"].help_text = "Оставьте пустым, чтобы сохранить текущий токен."
        else:
            self.fields["token"].help_text = "Введите токен, выданный платформой мессенджера."
        self.order_fields(["bot_name", "platform", "runner", "token", "available_plugins", "is_active"])

    def clean_bot_name(self):
        name = self.cleaned_data["bot_name"].strip()
        duplicate = Bot.objects.filter(name=name).exclude(pk=self.instance.pk).exists()
        if duplicate:
            raise forms.ValidationError("Бот с таким названием уже существует.")
        return name

    def clean_token(self):
        token = self.cleaned_data.get("token", "").strip()
        if token:
            return token
        if self.instance.pk:
            return Bot.objects.only("token").get(pk=self.instance.pk).token
        raise forms.ValidationError("Введите токен бота.")

    def save(self, commit=True):
        self.instance.name = self.cleaned_data["bot_name"]
        return super().save(commit=commit)

    def clean_available_plugins(self):
        selected = self.cleaned_data["available_plugins"]
        if self.instance.pk:
            installed = self.instance.plugins.values_list("plugin_id", flat=True)
            if set(installed) - set(selected.values_list("pk", flat=True)):
                raise forms.ValidationError("Сначала удалите подключённые модули, которые хотите убрать из доступных.")
        return selected


class PluginConfigForm(forms.Form):
    def __init__(self, *args, bot_plugin: BotPlugin, **kwargs):
        super().__init__(*args, **kwargs)
        self.bot_plugin = bot_plugin
        definition = bot_plugin.plugin
        merged = {**(definition.default_config or {}), **(bot_plugin.config or {})}
        for key, schema in (definition.config_schema or {}).items():
            field_type, label, value = schema.get("type"), schema.get("label", key), merged.get(key)
            if field_type == "int":
                self.fields[key] = forms.IntegerField(label=label, initial=value, required=False, min_value=schema.get("min"), max_value=schema.get("max"))
            elif field_type == "float":
                self.fields[key] = forms.FloatField(label=label, initial=value, required=False, min_value=schema.get("min"), max_value=schema.get("max"))
            elif field_type == "chat":
                choices = [("", "Не выбрано")] + [(str(c.chat_id), c.title or str(c.chat_id)) for c in Chat.objects.filter(platform=bot_plugin.bot.platform).order_by("title", "chat_id")]
                self.fields[key] = forms.ChoiceField(label=label, choices=choices, initial="" if value is None else str(value), required=False)
            elif field_type == "bool":
                self.fields[key] = forms.BooleanField(label=label, initial=bool(value), required=False)
            elif field_type in {"list", "dict", "json"}:
                self.fields[key] = forms.JSONField(
                    label=label,
                    initial=value,
                    required=False,
                    widget=forms.Textarea(attrs={"rows": 6}),
                )
            else:
                self.fields[key] = forms.CharField(label=label, initial="" if value is None else str(value), required=False, widget=forms.Textarea if schema.get("format") == "textarea" else forms.TextInput)

    def apply(self):
        result = dict(self.bot_plugin.config or {})
        for key, schema in (self.bot_plugin.plugin.config_schema or {}).items():
            value = self.cleaned_data.get(key)
            result[key] = int(value) if schema.get("type") == "chat" and value else value
        self.bot_plugin.config = result
        self.bot_plugin.save(update_fields=["config", "updated_at"])


class ServiceConfigForm(forms.Form):
    def __init__(self, *args, bot_service: BotService, **kwargs):
        super().__init__(*args, **kwargs)
        self.bot_service = bot_service
        definition = bot_service.service
        merged = {**(definition.default_config or {}), **(bot_service.config or {})}
        for key, schema in (definition.config_schema or {}).items():
            field_type = schema.get("type")
            common = {"label": schema.get("label", key), "initial": merged.get(key), "required": False}
            if field_type == "int":
                self.fields[key] = forms.IntegerField(**common, min_value=schema.get("min"), max_value=schema.get("max"))
            elif field_type == "bool":
                self.fields[key] = forms.BooleanField(**common)
            elif field_type in {"list", "dict", "json"}:
                self.fields[key] = forms.JSONField(**common, widget=forms.Textarea(attrs={"rows": 8}))
            else:
                self.fields[key] = forms.CharField(**common)

    def apply(self):
        self.bot_service.config = {**(self.bot_service.config or {}), **self.cleaned_data}
        self.bot_service.save(update_fields=["config", "updated_at"])


class BotActionBaseForm(forms.ModelForm):
    name = forms.CharField(label="Команда", required=False, max_length=100)

    class Meta:
        model = BotAction
        fields = ["bot", "plugin", "handler", "type", "name", "scope", "is_enabled"]
        labels = {
            "bot": "Бот", "plugin": "Плагин", "handler": "Функция", "type": "Тип события",
            "scope": "Область", "is_enabled": "Включено",
        }

    class Media:
        js = ("bot_management/event_command.js",)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["plugin"].label_from_instance = lambda item: item.plugin.title
        type_field = self.fields["type"]
        if self.instance.pk and self.instance.type == BotAction.Type.CALLBACK:
            type_field.disabled = True
        else:
            type_field.choices = [
                choice for choice in type_field.choices if choice[0] != BotAction.Type.CALLBACK
            ]
        if self.instance.type != BotAction.Type.COMMAND:
            self.initial["name"] = ""

    @property
    def show_command(self):
        return self["type"].value() == BotAction.Type.COMMAND

    def clean_name(self):
        event_type = self.cleaned_data.get("type")
        if event_type == BotAction.Type.COMMAND:
            command = self.cleaned_data["name"]
            if not command:
                raise forms.ValidationError("Введите команду.")
            return command
        return self.instance.name if self.instance.pk else uuid4().hex


class BotActionForm(BotActionBaseForm):
    class Meta(BotActionBaseForm.Meta):
        fields = ["plugin", "handler", "type", "name", "scope", "is_enabled"]

    class Media:
        js = ("bot_management/event_handlers.js",)

    def __init__(self, *args, bot: Bot, **kwargs):
        super().__init__(*args, **kwargs)
        self.bot = bot
        plugins = bot.plugins.filter(
            Q(is_enabled=True) | Q(pk=self.instance.plugin_id)
        ).select_related("plugin")
        self.fields["plugin"].queryset = plugins
        self.handler_options = {}
        for item in plugins:
            details = ACTION_DETAILS.get(item.plugin.code, {})
            options = []
            for handler in item.plugin.actions_schema or {}:
                title, description = details.get(handler, (handler, ""))
                options.append({"value": handler, "title": title, "description": description})
            self.handler_options[str(item.pk)] = options

        self.selected_handlers = self.handler_options.get(str(self["plugin"].value()), [])
        self.fields["handler"] = forms.CharField(
            label="Функция",
            max_length=100,
            error_messages={"required": "Выберите функцию."},
            widget=forms.Select(
                attrs={"aria-describedby": "event-handler-description"},
                choices=[("", "Выберите функцию")] + [
                    (option["value"], option["title"]) for option in self.selected_handlers
                ],
            ),
        )

    @property
    def handler_description(self):
        selected = self["handler"].value()
        return next(
            (option["description"] for option in self.selected_handlers if option["value"] == selected),
            "",
        )

    def save(self, commit=True):
        self.instance.bot = self.bot
        return super().save(commit=commit)
