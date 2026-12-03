import secrets

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models, transaction
from django.db.models import F


def generate_bot_api_key():
    return f"bot_{secrets.token_urlsafe(32)}"


class Platform(models.TextChoices):
    TELEGRAM = "telegram"
    MAX = "max"


class PluginDefinition(models.Model):
    code = models.CharField(max_length=100, unique=True)
    title = models.CharField(max_length=50)
    description = models.TextField(blank=True)
    default_config = models.JSONField(default=dict)
    config_schema = models.JSONField(default=dict)
    runtime_schema = models.JSONField(default=dict, blank=True)
    required_services = models.ManyToManyField(
        "ServiceDefinition", related_name="required_by_plugins", blank=True
    )
    actions_schema = models.JSONField(default=dict, blank=True)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.code


class Bot(models.Model):
    name = models.CharField(max_length=100, unique=True)
    platform = models.CharField(max_length=20, choices=Platform.choices)
    runner = models.ForeignKey(
        "BotRunner", on_delete=models.PROTECT, related_name="bots", null=True, blank=True
    )
    available_plugins = models.ManyToManyField(
        PluginDefinition, related_name="available_for_bots", blank=True
    )
    token = models.CharField(max_length=255)
    api_key = models.CharField(max_length=255, unique=True, default=generate_bot_api_key, editable=False)
    version = models.PositiveBigIntegerField(default=1, editable=False)
    is_active = models.BooleanField(default=False)

    @transaction.atomic
    def save(self, *args, **kwargs):
        if self.pk is not None:
            current_version = (
                type(self).objects.select_for_update(no_key=True)
                .filter(pk=self.pk)
                .values_list("version", flat=True)
                .first()
            )
            if current_version is not None:
                self.version = current_version + 1
        self.version = max(self.version, 1)
        update_fields = kwargs.get("update_fields")
        if update_fields is not None:
            kwargs["update_fields"] = set(update_fields) | {"version"}
        super().save(*args, **kwargs)

    def bump_version(self):
        type(self).objects.filter(pk=self.pk).update(version=F("version") + 1)
        self.refresh_from_db(fields=["version"])

    def __str__(self):
        status = "active" if self.is_active else "not active"
        return f"{self.name} ({status})"


class BotRunner(models.Model):
    name = models.CharField(max_length=100, unique=True)
    api_key = models.CharField(max_length=255, unique=True)
    is_active = models.BooleanField(default=False)

    def __str__(self):
        status = "active" if self.is_active else "not active"
        return f"{self.name} ({status})"


class BotRuntimeStatus(models.Model):
    class Failure(models.TextChoices):
        INVALID_CONFIG = "invalid_config", "Настройки не прошли проверку"
        START_FAILED = "start_failed", "Ошибка запуска с новой конфигурацией"
        CONTRACT_MISMATCH = "contract_mismatch", "Несовместимые контракты runner"

    bot = models.OneToOneField(Bot, on_delete=models.CASCADE, primary_key=True, related_name="runtime_status")
    runner = models.ForeignKey(BotRunner, on_delete=models.CASCADE)
    applied_version = models.PositiveBigIntegerField(null=True)
    failed_version = models.PositiveBigIntegerField(null=True)
    failure = models.CharField(max_length=20, choices=Failure.choices, blank=True)
    contract_errors = models.JSONField(default=list, blank=True)
    reported_at = models.DateTimeField()


class BotAccess(models.Model):
    class Role(models.TextChoices):
        VIEWER = "viewer", "Viewer"
        OPERATOR = "operator", "Operator"
        MANAGER = "manager", "Manager"
        TECHNICAL_ADMIN = "technical_admin", "Technical administrator"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="bot_accesses")
    bot = models.ForeignKey(Bot, on_delete=models.CASCADE, related_name="user_accesses")
    role = models.CharField(max_length=30, choices=Role.choices, default=Role.VIEWER)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "bot"], name="unique_user_bot_access")]

    @property
    def can_manage(self):
        return self.role != self.Role.VIEWER

    def __str__(self):
        return f"{self.user} → {self.bot} ({self.role})"


class BotPlugin(models.Model):
    bot = models.ForeignKey(Bot, on_delete=models.CASCADE, related_name="plugins")
    plugin = models.ForeignKey(PluginDefinition, on_delete=models.PROTECT, related_name="bot_instances")
    is_enabled = models.BooleanField(default=False)
    config = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["bot", "plugin"], name="unique_bot_plugin")]

    def clean(self):
        super().clean()
        if self.bot_id and self.plugin_id and not self.bot.available_plugins.filter(pk=self.plugin_id).exists():
            raise ValidationError({"plugin": "Plugin is not available for this bot."})
        if self.is_enabled and self.bot_id and self.plugin_id:
            required = set(self.plugin.required_services.values_list("id", flat=True))
            enabled = set(self.bot.services.filter(is_enabled=True).values_list("service_id", flat=True))
            if missing := required - enabled:
                codes = self.plugin.required_services.filter(id__in=missing).values_list("code", flat=True)
                raise ValidationError({"is_enabled": f"Enable required services first: {', '.join(codes)}"})

    @transaction.atomic
    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)
        self.bot.bump_version()

    @transaction.atomic
    def delete(self, *args, **kwargs):
        bot = self.bot
        result = super().delete(*args, **kwargs)
        bot.bump_version()
        return result

    def __str__(self):
        return f"{self.bot.name}: {self.plugin.code}"


class ServiceDefinition(models.Model):
    code = models.CharField(max_length=100, unique=True)
    title = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    default_config = models.JSONField(default=dict, blank=True)
    config_schema = models.JSONField(default=dict, blank=True)
    runtime_schema = models.JSONField(default=dict, blank=True)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.code


class BotService(models.Model):
    bot = models.ForeignKey(Bot, on_delete=models.CASCADE, related_name="services")
    service = models.ForeignKey(ServiceDefinition, on_delete=models.PROTECT, related_name="bot_instances")
    is_enabled = models.BooleanField(default=False)
    config = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["bot", "service"], name="unique_bot_service")]

    def clean(self):
        super().clean()
        if not self.is_enabled and self.pk:
            dependent = self.bot.plugins.filter(
                is_enabled=True, plugin__required_services=self.service
            ).exists()
            if dependent:
                raise ValidationError({"is_enabled": "This service is required by an enabled plugin."})

    @transaction.atomic
    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)
        self.bot.bump_version()

    @transaction.atomic
    def delete(self, *args, **kwargs):
        if self.bot.plugins.filter(is_enabled=True, plugin__required_services=self.service).exists():
            raise ValidationError("This service is required by an enabled plugin.")
        bot = self.bot
        result = super().delete(*args, **kwargs)
        bot.bump_version()
        return result

    def __str__(self):
        return f"{self.bot.name}: {self.service.code}"


class BotAction(models.Model):
    class Type(models.TextChoices):
        COMMAND = "command", "Команда"
        CALLBACK = "callback", "Нажатие кнопки"
        CHAT_MEMBER_JOIN = "chat_member_join", "Участник вступил в чат"
        CHAT_MEMBER_LEAVE = "chat_member_leave", "Участник покинул чат"
        OTHER = "other", "Другое событие"

    class Scope(models.TextChoices):
        ANY = "any", "Любой чат"
        PRIVATE = "private", "Личный диалог"
        GROUP = "group", "Группа"

    bot = models.ForeignKey(Bot, on_delete=models.CASCADE, related_name="actions")
    plugin = models.ForeignKey(BotPlugin, on_delete=models.CASCADE, related_name="actions")
    name = models.CharField(max_length=100)
    handler = models.CharField(max_length=100)
    type = models.CharField(max_length=30, choices=Type.choices, default=Type.COMMAND)
    scope = models.CharField(max_length=100, choices=Scope.choices, default=Scope.ANY)
    is_enabled = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Событие"
        verbose_name_plural = "События"
        constraints = [models.UniqueConstraint(fields=["bot", "type", "name"], name="unique_bot_action_trigger")]

    def clean(self):
        super().clean()
        if self.plugin_id and self.bot_id and self.plugin.bot_id != self.bot_id:
            raise ValidationError({"plugin": "Plugin belongs to another bot."})
        if self.plugin_id:
            schema = self.plugin.plugin.actions_schema or {}
            contract = schema.get(self.handler)
            if contract is None:
                raise ValidationError({"handler": "Выберите функцию выбранного плагина."})
            allowed_types = contract.get("types", [])
            if allowed_types and self.type not in allowed_types:
                raise ValidationError({"type": "Action type is not supported by this handler."})

    @transaction.atomic
    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)
        self.bot.bump_version()

    @transaction.atomic
    def delete(self, *args, **kwargs):
        bot = self.bot
        result = super().delete(*args, **kwargs)
        bot.bump_version()
        return result

    def __str__(self):
        return f"{self.bot.name}: {self.name} -> {self.plugin.plugin.code}.{self.handler}"


class PluginState(models.Model):
    bot = models.ForeignKey(Bot, on_delete=models.CASCADE)
    plugin_code = models.CharField(max_length=100)
    key = models.CharField(max_length=255)
    value = models.JSONField(default=dict)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["bot", "plugin_code", "key"], name="unique_bot_plugin_state_key")]
        indexes = [models.Index(fields=["bot", "plugin_code", "key"])]

    def __str__(self):
        return f"({self.bot.name}) {self.plugin_code} : {self.key} ({self.value})"
