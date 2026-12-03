import asyncio
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock

from core.api import APIClientError, APINetworkError
from core.base_plugin import BasePlugin
from core.bot_instance import MaxBotInstance, TelegramBotInstance
from core.bot_runner import BotRunner
from plugins.march8.plugin import March8Plugin


def bot_data(name, version=1):
    return {"name": name, "version": version, "plugins": [], "services": []}


class FakeBot:
    def __init__(self, name, version, *, fail=False):
        self.name = name
        self.version = version
        self.fail = fail
        self.initialized = False
        self.closed = False
        self.polling = False

    async def init_plugins(self):
        self.initialized = True
        if self.fail:
            raise RuntimeError("setup failed")

    async def run(self):
        self.polling = True
        try:
            await asyncio.Future()
        finally:
            self.polling = False

    async def shutdown(self):
        if self.polling:
            raise AssertionError("polling was still active during shutdown")
        self.closed = True


class RunnerLifecycleTests(unittest.IsolatedAsyncioTestCase):
    async def test_forbidden_stops_bots_and_keeps_polling_for_reactivation(self):
        runner = BotRunner("key", ping_interval=0)
        first = FakeBot("one", 1)
        restarted = FakeBot("one", 1)
        runner.create_bot_instance = AsyncMock(side_effect=[first, restarted])
        runner.init = AsyncMock()
        runner.api = AsyncMock()
        active = {"active_bots": [bot_data("one")]}
        responses = iter([
            active,
            APINetworkError("temporarily unavailable"),
            APIClientError({"error": "forbidden"}, status=403),
            active,
        ])
        snapshots = []

        async def get_active_bots(contracts):
            snapshots.append((runner.bot_instances.get("one"), first.closed))
            response = next(responses)
            if len(snapshots) == 4:
                runner._running = False
            if isinstance(response, Exception):
                raise response
            return response

        runner.api.get_active_bots.side_effect = get_active_bots
        await runner.run()

        self.assertEqual(snapshots, [(None, False), (first, False), (first, False), (None, True)])
        self.assertEqual(runner.create_bot_instance.await_count, 2)

    async def test_completed_polling_is_restarted_without_version_change(self):
        runner = BotRunner("key")
        first = FakeBot("one", 1)
        second = FakeBot("one", 1)
        instances = iter((first, second))
        runner.create_bot_instance = AsyncMock(side_effect=lambda data: next(instances))

        await runner.actualize_bots([bot_data("one")])
        await asyncio.sleep(0)
        runner.bot_tasks["one"].cancel()
        await asyncio.gather(runner.bot_tasks["one"], return_exceptions=True)
        await runner.actualize_bots([bot_data("one")])
        self.assertNotIn("one", runner.bot_instances)
        runner.retry_after["one"] = 0
        await runner.actualize_bots([bot_data("one")])

        self.assertTrue(first.closed)
        self.assertIs(runner.bot_instances["one"], second)
        await runner.shutdown()
        self.assertTrue(second.closed)
        self.assertFalse(second.polling)

    async def test_failed_setup_is_cleaned_and_does_not_block_other_bots(self):
        runner = BotRunner("key")
        broken = FakeBot("broken", 1, fail=True)
        healthy = FakeBot("healthy", 1)
        runner.create_bot_instance = AsyncMock(
            side_effect=lambda data: broken if data["name"] == "broken" else healthy
        )

        await runner.actualize_bots([bot_data("broken"), bot_data("healthy")])

        self.assertTrue(broken.closed)
        self.assertIn("healthy", runner.bot_instances)
        self.assertIn("broken", runner.retry_after)
        await runner.shutdown()

    async def test_stopped_schedule_restarts_bot_even_while_polling_runs(self):
        runner = BotRunner("key")
        first = FakeBot("one", 1)
        second = FakeBot("one", 1)
        instances = iter((first, second))
        runner.create_bot_instance = AsyncMock(side_effect=lambda data: next(instances))
        await runner.actualize_bots([bot_data("one")])
        await asyncio.sleep(0)
        schedule_task = asyncio.create_task(asyncio.sleep(0))
        await schedule_task
        first.plugins = [SimpleNamespace(_schedule_task=schedule_task)]

        await runner.actualize_bots([bot_data("one")])
        self.assertTrue(first.closed)
        runner.retry_after["one"] = 0
        await runner.actualize_bots([bot_data("one")])

        self.assertIs(runner.bot_instances["one"], second)
        await runner.shutdown()

    async def test_invalid_update_keeps_old_bot_running(self):
        runner = BotRunner("key")
        old = FakeBot("one", 1)
        runner.create_bot_instance = AsyncMock(return_value=old)
        await runner.actualize_bots([bot_data("one")])
        await asyncio.sleep(0)

        invalid = bot_data("one", 2)
        invalid["plugins"] = [{"name": "missing_plugin"}]
        await runner.actualize_bots([invalid])

        self.assertIs(runner.bot_instances["one"], old)
        self.assertFalse(old.closed)
        self.assertTrue(old.polling)
        await runner.shutdown()

    async def test_failed_update_restores_previous_config_until_retry(self):
        runner = BotRunner("key")
        runner.api = AsyncMock()
        self.addAsyncCleanup(runner.shutdown)
        old = FakeBot("one", 1)
        broken = FakeBot("one", 2, fail=True)
        restored = FakeBot("one", 1)
        replacement = FakeBot("one", 2)
        runner.create_bot_instance = AsyncMock(side_effect=[old, broken, restored, replacement])
        old_config = bot_data("one")
        new_config = {**bot_data("one", 2), "id": 42}
        await runner.actualize_bots([old_config])
        await asyncio.sleep(0)

        await runner.actualize_bots([new_config])
        await asyncio.sleep(0)

        self.assertTrue(old.closed)
        self.assertTrue(broken.closed)
        self.assertIs(runner.bot_instances["one"], restored)
        self.assertTrue(restored.polling)
        self.assertEqual(runner.create_bot_instance.await_args.args, (old_config,))
        await runner.report_runtime([new_config])
        runner.api.report_bot_runtime.assert_awaited_once_with([{
            "bot_id": 42, "applied_version": 1, "failed_version": 2, "failure": "start_failed",
            "contract_errors": [],
        }])
        await runner.actualize_bots([new_config])
        self.assertEqual(runner.create_bot_instance.await_count, 3)

        runner.retry_after["one"] = 0
        await runner.actualize_bots([new_config])
        self.assertTrue(restored.closed)
        self.assertIs(runner.bot_instances["one"], replacement)
        await runner.report_runtime([new_config])
        runner.api.report_bot_runtime.assert_awaited_with([{
            "bot_id": 42, "applied_version": 2, "failed_version": None, "failure": "",
            "contract_errors": [],
        }])

    async def test_background_tasks_stop_with_plugin(self):
        plugin = BasePlugin()
        task = plugin.start_background_task(asyncio.sleep(3600))
        await asyncio.sleep(0)

        await plugin.shutdown()

        self.assertTrue(task.done())
        self.assertTrue(task.cancelled())

    async def test_telegram_version_change_finishes_old_polling_before_starting_new(self):
        runner = BotRunner("key")
        self.addAsyncCleanup(runner.shutdown)
        token = "123456:ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghi"
        old = TelegramBotInstance(token, "key", "one", [], [], version=1)
        replacement = TelegramBotInstance(token, "key", "one", [], [], version=2)
        runner.create_bot_instance = AsyncMock(side_effect=[old, replacement])
        old_polling = asyncio.get_running_loop().create_future()
        new_polling = asyncio.get_running_loop().create_future()

        async def poll_old(**kwargs):
            old_polling.set_result(asyncio.current_task())
            await asyncio.Future()

        async def poll_new(**kwargs):
            new_polling.set_result(old_polling.result().done())
            await asyncio.Future()

        old.dp._polling = poll_old
        replacement.dp._polling = poll_new
        await runner.actualize_bots([bot_data("one")])
        await asyncio.wait_for(old_polling, timeout=2)

        await asyncio.wait_for(runner.actualize_bots([bot_data("one", 2)]), timeout=2)

        self.assertTrue(await asyncio.wait_for(new_polling, timeout=2))
        self.assertTrue(old.http_session.closed)

    async def test_stop_telegram_bot_before_polling_starts(self):
        runner = BotRunner("key")
        self.addAsyncCleanup(runner.shutdown)
        telegram = TelegramBotInstance(
            "123456:ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghi", "key", "one", [], [],
        )
        telegram.run = AsyncMock(side_effect=asyncio.Event().wait)
        runner.create_bot_instance = AsyncMock(return_value=telegram)
        await runner.actualize_bots([bot_data("one")])
        task = runner.bot_tasks["one"]

        await asyncio.wait_for(runner.stop_bot("one"), timeout=2)

        self.assertTrue(task.cancelled())
        self.assertTrue(telegram.http_session.closed)

    async def test_schedules_are_isolated_per_plugin_instance(self):
        with tempfile.TemporaryDirectory() as directory:
            first = March8Plugin("first", directory, hour=6, chat_id=1)
            second = March8Plugin("second", directory, hour=7, chat_id=2)
            first._register_daily_job()
            second._register_daily_job()

            self.assertEqual(len(first.scheduler.jobs), 1)
            self.assertEqual(len(second.scheduler.jobs), 1)
            self.assertIsNot(first.scheduler, second.scheduler)
            first.scheduler.clear()
            self.assertEqual(len(second.scheduler.jobs), 1)

    async def test_unstarted_adapters_close_their_sessions(self):
        telegram = TelegramBotInstance(
            "123456:ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghi", "key", "telegram", [], []
        )
        maximum = MaxBotInstance("test-token", "key", "max", [], [])

        await telegram.shutdown()
        await maximum.shutdown()

        self.assertTrue(telegram.http_session.closed)
        self.assertTrue(maximum.http_session.closed)


if __name__ == "__main__":
    unittest.main()
