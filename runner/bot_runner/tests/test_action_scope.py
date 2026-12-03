import unittest
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

from aiogram.types import Chat, Message, User
from maxapi.types import MessageCreated

from core.action import Action, ActionScope
from core.bot_instance import MaxBotInstance, TelegramBotInstance


class ActionScopeTests(unittest.IsolatedAsyncioTestCase):
    async def test_telegram_command_scope_filters_private_groups_and_supergroups(self):
        for scope, allowed_chat_types in (
            (ActionScope.ANY, {"private", "group", "supergroup"}),
            (ActionScope.PRIVATE, {"private"}),
            (ActionScope.GROUP, {"group", "supergroup"}),
        ):
            handler = AsyncMock()
            plugin = SimpleNamespace(
                name="plugin", get_action=lambda name: handler, shutdown=AsyncMock(),
            )
            action = Action("scope", "plugin", "handle", scope)
            instance = TelegramBotInstance("12345:fake", "key", "telegram", [plugin], [], [action])
            self.addAsyncCleanup(instance.shutdown)
            instance._register_actions()

            for chat_type in ("private", "group", "supergroup"):
                with self.subTest(scope=scope, chat_type=chat_type):
                    message = Message(
                        message_id=1, date=datetime.now(timezone.utc),
                        chat=Chat(id=42, type=chat_type),
                        from_user=User(id=1, is_bot=False, first_name="User"), text="/scope",
                    )
                    handler.reset_mock()
                    await instance.dp.message.trigger(message, bot=instance.bot)
                    self.assertEqual(handler.await_count, int(chat_type in allowed_chat_types))

    async def test_max_command_scope_filters_dialogs_groups_and_channels(self):
        for scope, allowed_chat_types in (
            (ActionScope.ANY, {"dialog", "chat", "channel"}),
            (ActionScope.PRIVATE, {"dialog"}),
            (ActionScope.GROUP, {"chat"}),
        ):
            handler = AsyncMock()
            plugin = SimpleNamespace(
                name="plugin", get_action=lambda name: handler, shutdown=AsyncMock(),
            )
            action = Action("scope", "plugin", "handle", scope)
            instance = MaxBotInstance("test-token", "key", "max", [plugin], [], [action])
            self.addAsyncCleanup(instance.shutdown)
            instance.adapter.convert_message = Mock()
            instance._register_actions()
            instance.dp.check_me = AsyncMock()
            await instance.dp.startup(instance.bot)

            for chat_type in ("dialog", "chat", "channel"):
                with self.subTest(scope=scope, chat_type=chat_type):
                    event = MessageCreated.model_validate({
                        "bot": instance.bot, "timestamp": 1,
                        "message": {
                            "timestamp": 1,
                            "recipient": {"chat_id": 42, "chat_type": chat_type},
                            "body": {"mid": "message", "seq": 1, "text": "/scope"},
                        },
                    })
                    handler.reset_mock()
                    await instance.dp.handle(event)
                    self.assertEqual(handler.await_count, int(chat_type in allowed_chat_types))
