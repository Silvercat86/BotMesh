import asyncio
import os
import unittest
from threading import Event
from unittest.mock import patch

from services.people_directory import PeopleDirectoryService


class PeopleDirectoryCredentialsTests(unittest.TestCase):
    def test_runner_credentials_are_used_when_source_has_no_credentials(self):
        source = {"url": "https://docs.google.com/example"}

        with patch.dict(os.environ, {"BOTMESH_GOOGLE_CREDENTIALS_BASE64": "runner-secret"}):
            value = PeopleDirectoryService._service_account_b64(source)

        self.assertEqual(value, "runner-secret")

    def test_source_credentials_have_priority(self):
        source = {"service_account_b64": "source-secret"}

        with patch.dict(os.environ, {"BOTMESH_GOOGLE_CREDENTIALS_BASE64": "runner-secret"}):
            value = PeopleDirectoryService._service_account_b64(source)

        self.assertEqual(value, "source-secret")


class PeopleDirectoryAsyncTests(unittest.IsolatedAsyncioTestCase):
    async def test_slow_load_leaves_loop_free_and_parallel_requests_share_cache(self):
        source = {"url": "https://docs.google.com/example"}
        service = PeopleDirectoryService({"employees": source})
        loop = asyncio.get_running_loop()
        load_started = asyncio.Event()
        release_load = Event()
        people = [object()]

        def load_people(source_config):
            loop.call_soon_threadsafe(load_started.set)
            if not release_load.wait(timeout=5):
                raise TimeoutError("Test did not release the directory load")
            return people

        with patch.object(service, "_load_people", side_effect=load_people) as load:
            first = asyncio.create_task(service.get_people_async("employees"))
            second = asyncio.create_task(service.get_people_async("employees"))
            try:
                await asyncio.wait_for(load_started.wait(), timeout=2)
                self.assertFalse(first.done())
                self.assertFalse(second.done())
            finally:
                release_load.set()
                results = await asyncio.gather(first, second)

            self.assertEqual(results, [people, people])
            load.assert_called_once_with(source)


if __name__ == "__main__":
    unittest.main()
