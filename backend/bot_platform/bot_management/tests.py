from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, connections
from django.db.models import ProtectedError
from django.test import TestCase, TransactionTestCase
from django.urls import reverse
from django.core.management import call_command
from unittest.mock import patch

from bot_management.forms import BotActionForm
from bot_management.models import (
    Bot, BotAccess, BotAction, BotPlugin, BotRunner, BotService,
    Platform, PluginDefinition, ServiceDefinition,
)


class BotModelTests(TestCase):
    def setUp(self):
        self.runner = BotRunner.objects.create(
            name="runner-one",
            api_key="runner-key",
            is_active=True,
        )

    def create_bot(self, **overrides):
        data = {
            "name": "test-bot",
            "platform": Platform.TELEGRAM,
            "runner": self.runner,
            "token": "bot-token",
            "api_key": "bot-api-key",
        }
        data.update(overrides)
        return Bot.objects.create(**data)

    def test_new_bot_starts_at_version_one(self):
        bot = self.create_bot()

        self.assertEqual(bot.version, 1)

    def test_api_key_is_generated_when_omitted(self):
        bot = Bot.objects.create(
            name="generated-key-bot",
            platform=Platform.TELEGRAM,
            runner=self.runner,
            token="bot-token",
        )

        self.assertTrue(bot.api_key.startswith("bot_"))

    def test_saving_existing_bot_increments_version(self):
        bot = self.create_bot()

        bot.save()

        bot.refresh_from_db()
        self.assertEqual(bot.version, 2)

    def test_partial_update_persists_incremented_version(self):
        bot = self.create_bot()

        bot.is_active = True
        bot.save(update_fields=["is_active"])

        bot.refresh_from_db()
        self.assertTrue(bot.is_active)
        self.assertEqual(bot.version, 2)

    def test_runner_with_assigned_bots_cannot_be_deleted(self):
        self.create_bot()

        with self.assertRaises(ProtectedError):
            self.runner.delete()


class ConcurrentBotVersionTests(TransactionTestCase):
    def test_parallel_saves_increment_version_for_each_change(self):
        bot = Bot.objects.create(name="bot", platform=Platform.TELEGRAM, token="original")
        ready = Barrier(2, timeout=10)

        def save_field(field, value):
            try:
                instance = Bot.objects.get(pk=bot.pk)
                setattr(instance, field, value)
                ready.wait()
                instance.save(update_fields=[field])
                return instance.version
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            rename = pool.submit(save_field, "name", "renamed")
            rotate_token = pool.submit(save_field, "token", "updated-token")
            self.assertCountEqual([rename.result(timeout=15), rotate_token.result(timeout=15)], [2, 3])

        bot.refresh_from_db()
        self.assertEqual((bot.name, bot.token, bot.version), ("renamed", "updated-token", 3))


class BotPluginTests(TestCase):
    def setUp(self):
        self.bot = Bot.objects.create(name="bot", platform=Platform.TELEGRAM, token="token", api_key="key")
        self.plugin = PluginDefinition.objects.create(code="welcome", title="Welcome", default_config={"text": "Hello"})

    def test_only_available_plugin_can_be_installed(self):
        with self.assertRaises(ValidationError):
            BotPlugin.objects.create(bot=self.bot, plugin=self.plugin)

    def test_plugin_change_increments_bot_version(self):
        self.bot.available_plugins.add(self.plugin)
        item = BotPlugin.objects.create(bot=self.bot, plugin=self.plugin, config={"text": "Hi"})
        self.bot.refresh_from_db()
        self.assertEqual(self.bot.version, 2)
        item.is_enabled = True
        item.save()
        self.bot.refresh_from_db()
        self.assertEqual(self.bot.version, 3)

    def test_plugin_change_and_deletion_roll_back_if_version_bump_fails(self):
        self.bot.available_plugins.add(self.plugin)
        item = BotPlugin.objects.create(bot=self.bot, plugin=self.plugin)
        item_id = item.pk
        item.is_enabled = True

        with patch.object(Bot, "bump_version", side_effect=RuntimeError("version update failed")):
            with self.assertRaisesRegex(RuntimeError, "version update failed"):
                item.save(update_fields=["is_enabled"])
            self.assertFalse(BotPlugin.objects.get(pk=item_id).is_enabled)

            with self.assertRaisesRegex(RuntimeError, "version update failed"):
                item.delete()
            self.assertTrue(BotPlugin.objects.filter(pk=item_id).exists())


class ServiceAndActionTests(TestCase):
    def setUp(self):
        self.bot = Bot.objects.create(name="contracts", platform=Platform.TELEGRAM, token="token")
        self.service = ServiceDefinition.objects.create(code="directory", title="Directory")
        self.plugin = PluginDefinition.objects.create(
            code="welcome", title="Welcome",
            actions_schema={"welcome": {"types": ["command"]}},
        )
        self.plugin.required_services.add(self.service)
        self.bot.available_plugins.add(self.plugin)
        self.bot_plugin = BotPlugin.objects.create(bot=self.bot, plugin=self.plugin)

    def test_plugin_cannot_be_enabled_without_required_service(self):
        self.bot_plugin.is_enabled = True
        with self.assertRaises(ValidationError):
            self.bot_plugin.save()

    def test_required_service_cannot_be_disabled(self):
        service = BotService.objects.create(bot=self.bot, service=self.service, is_enabled=True)
        self.bot_plugin.is_enabled = True
        self.bot_plugin.save()

        service.is_enabled = False
        with self.assertRaises(ValidationError):
            service.save()

    def test_action_must_target_declared_handler(self):
        with self.assertRaises(ValidationError):
            BotAction.objects.create(
                bot=self.bot, plugin=self.bot_plugin, name="bad", handler="missing", type="command"
            )

    def test_action_form_only_accepts_configured_scopes(self):
        BotService.objects.create(bot=self.bot, service=self.service, is_enabled=True)
        self.bot_plugin.is_enabled = True
        self.bot_plugin.save()
        fields = {
            "plugin": self.bot_plugin.pk, "handler": "welcome",
            "type": "command", "name": "welcome",
        }
        for scope in BotAction.Scope.values:
            with self.subTest(scope=scope):
                form = BotActionForm({**fields, "scope": scope}, bot=self.bot)
                self.assertTrue(form.is_valid(), form.errors)
        invalid = BotActionForm({**fields, "scope": "unsupported"}, bot=self.bot)
        self.assertFalse(invalid.is_valid())
        self.assertIn("scope", invalid.errors)


class BuiltinCatalogTests(TestCase):
    def test_sync_creates_complete_catalog_and_dependencies(self):
        call_command("sync_builtin_catalog", verbosity=0)

        self.assertEqual(PluginDefinition.objects.count(), 9)
        self.assertEqual(ServiceDefinition.objects.count(), 1)
        march8 = PluginDefinition.objects.get(code="march8_plugin")
        birthday = PluginDefinition.objects.get(code="birthday_plugin")
        self.assertFalse(march8.required_services.exists())
        self.assertEqual(
            list(birthday.required_services.values_list("code", flat=True)),
            ["people_directory_service"],
        )
        self.assertIn("birthday_test", birthday.actions_schema)

    def test_ensure_runner_reads_key_from_environment(self):
        with patch.dict("os.environ", {"BOT_RUNNER_API_KEY": "local-runner-secret"}):
            call_command("ensure_runner", name="test-runner", verbosity=0)

        runner = BotRunner.objects.get(name="test-runner")
        self.assertTrue(runner.is_active)
        self.assertEqual(runner.api_key, "local-runner-secret")

    def test_ensure_runner_activates_existing_key_without_renaming(self):
        existing = BotRunner.objects.create(
            name="existing-runner", api_key="shared-runner-secret", is_active=False
        )

        with patch.dict("os.environ", {"BOT_RUNNER_API_KEY": "shared-runner-secret"}):
            call_command("ensure_runner", name="different-name", verbosity=0)

        existing.refresh_from_db()
        self.assertTrue(existing.is_active)
        self.assertFalse(BotRunner.objects.filter(name="different-name").exists())


class DashboardAccessTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(username="operator", password="pass")
        self.viewer = User.objects.create_user(username="viewer", password="pass")
        self.superuser = User.objects.create_superuser(username="root", password="pass", email="root@example.com")
        self.bot = Bot.objects.create(name="bot", platform=Platform.TELEGRAM, token="token", api_key="key")
        BotAccess.objects.create(user=self.user, bot=self.bot, role=BotAccess.Role.OPERATOR)
        BotAccess.objects.create(user=self.viewer, bot=self.bot, role=BotAccess.Role.VIEWER)

    def test_user_sees_assigned_bot(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("dashboard_bot_list"))
        self.assertContains(response, self.bot.name)

    def test_viewer_cannot_toggle_bot(self):
        self.client.force_login(self.viewer)
        response = self.client.post(reverse("dashboard_toggle_bot", args=[self.bot.pk]))
        self.assertEqual(response.status_code, 403)

    def test_operator_can_toggle_bot(self):
        self.client.force_login(self.user)
        self.client.post(reverse("dashboard_toggle_bot", args=[self.bot.pk]))
        self.bot.refresh_from_db()
        self.assertTrue(self.bot.is_active)

    def test_only_superuser_can_open_bot_creation(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(reverse("dashboard_bot_create")).status_code, 403)
        self.client.force_login(self.superuser)
        response = self.client.get(reverse("dashboard_bot_create"))
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, 'type="password"')
        self.assertContains(response, 'name="bot_name"')


class DashboardEventTests(TestCase):
    def setUp(self):
        self.client.force_login(get_user_model().objects.create_superuser(username="event-admin"))
        self.bot = Bot.objects.create(name="events", platform=Platform.TELEGRAM, token="token")
        definition = PluginDefinition.objects.create(
            code="events", title="Events",
            actions_schema={"handle": {"types": ["command", "chat_member_join", "callback"]}},
        )
        self.bot.available_plugins.add(definition)
        self.plugin = BotPlugin.objects.create(bot=self.bot, plugin=definition, is_enabled=True)
        self.create_url = reverse("dashboard_create_bot_action", args=[self.bot.pk])
        self.list_url = reverse("dashboard_bot_actions", args=[self.bot.pk])
        self.fields = {"plugin": self.plugin.pk, "handler": "handle", "scope": "any", "is_enabled": "on"}

    def test_command_requires_a_name_and_keeps_existing_entry_points(self):
        page = self.client.get(self.create_url)
        self.assertContains(page, "Новое событие")
        self.assertContains(page, "event_command.js")
        self.assertContains(page, '<option value="command" selected>Команда</option>', html=True)
        self.assertNotContains(page, '<option value="callback"')

        response = self.client.post(self.create_url, {**self.fields, "type": "command"})
        self.assertContains(response, "Введите команду.")
        self.assertFalse(self.bot.actions.exists())

        response = self.client.post(self.create_url, {**self.fields, "type": "command", "name": "start"})
        self.assertRedirects(response, self.list_url)
        self.assertEqual(self.bot.actions.get().name, "start")

    def test_noncommand_event_hides_command_and_keeps_name_on_edit(self):
        fields = {**self.fields, "type": "chat_member_join"}
        response = self.client.post(self.create_url, fields)
        self.assertRedirects(response, self.list_url)
        event = self.bot.actions.get()
        self.assertTrue(event.name)
        edit_url = reverse("dashboard_edit_bot_action", args=[self.bot.pk, event.pk])
        edit_page = self.client.get(edit_url)
        self.assertContains(edit_page, "Настройка события")
        self.assertContains(edit_page, '<div data-event-command hidden>')
        self.assertNotContains(edit_page, event.name)
        self.assertContains(self.client.get(self.list_url), "Участник вступил в чат")

        response = self.client.post(edit_url, {**fields, "scope": "group"})
        self.assertRedirects(response, self.list_url)
        self.assertEqual(self.bot.actions.get().name, event.name)

    def test_callback_cannot_be_created_from_dashboard_form(self):
        response = self.client.post(self.create_url, {**self.fields, "type": "callback"})
        self.assertIn("type", response.context["form"].errors)
        self.assertFalse(self.bot.actions.exists())

    def test_event_form_lists_only_selected_plugin_handlers_and_uses_catalog_labels(self):
        definition = PluginDefinition.objects.create(
            code="start_plugin", title="Стартовые сообщения",
            actions_schema={"start": {"types": ["command"]}},
        )
        self.bot.available_plugins.add(definition)
        plugin = BotPlugin.objects.create(bot=self.bot, plugin=definition, is_enabled=True)
        response = self.client.post(self.create_url, {
            **self.fields, "plugin": plugin.pk, "handler": "handle", "type": "command", "name": "start",
        })
        self.assertFormError(response.context["form"], "handler", "Выберите функцию выбранного плагина.")
        self.assertFalse(self.bot.actions.exists())

        event = BotAction.objects.create(
            bot=self.bot, plugin=plugin, type=BotAction.Type.COMMAND, handler="start", name="start",
        )
        page = self.client.get(reverse("dashboard_edit_bot_action", args=[self.bot.pk, event.pk]))
        self.assertContains(page, f'<option value="{plugin.pk}" selected>Стартовые сообщения</option>', html=True)
        self.assertContains(page, '<option value="start" selected>Отправить стартовое сообщение</option>', html=True)
        self.assertNotContains(page, '<option value="handle"')
        self.assertContains(page, "Выбирает одно из настроенных стартовых сообщений")
        self.assertContains(page, "event_handlers.js")
