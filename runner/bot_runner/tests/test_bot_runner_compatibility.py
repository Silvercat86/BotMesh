import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock

from core.bot_runner import BotRunner


class BotRunnerCompatibilityTests(unittest.IsolatedAsyncioTestCase):
    async def test_runtime_contract_mismatch_only_blocks_affected_bot_version(self):
        runner = BotRunner(api_key="runner-key", ping_interval=0)
        runner.init = AsyncMock()
        runner.api = api = AsyncMock()
        original = {"id": 1, "name": "original", "version": 1, "plugins": [], "services": []}
        second = {**original, "id": 2, "name": "second"}
        update = {**original, "version": 2}
        incompatible_update = {**update, "contract_errors": ["plugin: new_plugin"]}
        iterations = iter(([original], [incompatible_update, second], [update, second]))
        snapshots = []

        async def poll(contracts):
            snapshots.append(dict(runner.bot_instances))
            active = next(iterations)
            if active[0] is update:
                runner._running = False
            return {"active_bots": active}

        async def keep_polling():
            await asyncio.Future()

        def build_bot(data):
            return SimpleNamespace(
                name=data["name"], version=data["version"],
                init_plugins=AsyncMock(), run=keep_polling, shutdown=AsyncMock(),
            )

        api.get_active_bots.side_effect = poll
        runner.create_bot_instance = AsyncMock(side_effect=build_bot)
        await runner.run()

        advertised_contracts = api.get_active_bots.await_args.args[0]
        self.assertIn("start_plugin", advertised_contracts["plugins"])
        self.assertIn("people_directory_service", advertised_contracts["services"])
        self.assertIs(snapshots[1]["original"], snapshots[2]["original"])
        self.assertIn("second", snapshots[2])
        self.assertEqual(
            [call.args[0] for call in runner.create_bot_instance.await_args_list],
            [original, second, update],
        )
        self.assertEqual(api.report_bot_runtime.await_args_list[1].args[0][0], {
            "bot_id": 1, "applied_version": 1, "failed_version": 2,
            "failure": "contract_mismatch", "contract_errors": ["plugin: new_plugin"],
        })
        self.assertEqual(api.report_bot_runtime.await_args.args[0][0], {
            "bot_id": 1, "applied_version": 2, "failed_version": None,
            "failure": "", "contract_errors": [],
        })


if __name__ == "__main__":
    unittest.main()
