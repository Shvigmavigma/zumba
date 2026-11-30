import asyncio
import unittest
from unittest.mock import patch

import httpx

from app.routers import live_timing


class ServerMonitoringTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        live_timing._server_cache.clear()

    async def test_servers_are_independent_when_one_times_out(self):
        class Client:
            def __init__(self, **kwargs):
                pass

            async def __aenter__(self):
                return self

            async def __aexit__(self, *args):
                pass

            async def get(self, url):
                if url == "http://one/INFO":
                    raise httpx.ConnectTimeout("unavailable")
                return httpx.Response(
                    200,
                    json={"track": "rj_imola_2024", "clients": 2, "maxclients": 38, "session": 1, "sessiontypes": [1, 3]},
                    request=httpx.Request("GET", url),
                )

        with patch.object(live_timing, "_server_urls", {"1": "http://one/INFO", "2": "http://two/INFO"}), \
             patch.object(live_timing, "_store", None), \
             patch.object(live_timing.httpx, "AsyncClient", Client):
            first, second = await asyncio.gather(live_timing.server_snapshot("1"), live_timing.server_snapshot("2"))

        self.assertFalse(first["active"])
        self.assertTrue(second["active"])
        self.assertEqual((second["track"], second["clients"], second["capacity"], second["sessionType"]), ("rj_imola_2024", 2, 38, 3))

    async def test_invalid_session_index_remains_online_with_unknown_session(self):
        class Client:
            def __init__(self, **kwargs):
                pass

            async def __aenter__(self):
                return self

            async def __aexit__(self, *args):
                pass

            async def get(self, url):
                return httpx.Response(
                    200,
                    json={"track": "monza", "clients": 0, "maxclients": 10, "session": 8, "sessiontypes": [1]},
                    request=httpx.Request("GET", url),
                )

        with patch.object(live_timing, "_server_urls", {"1": "http://one/INFO"}), \
             patch.object(live_timing, "_store", None), \
             patch.object(live_timing.httpx, "AsyncClient", Client):
            result = await live_timing.server_snapshot("1")
        self.assertTrue(result["active"])
        self.assertIsNone(result["sessionType"])

    async def test_second_server_failure_does_not_block_first(self):
        class Client:
            def __init__(self, **kwargs):
                pass

            async def __aenter__(self):
                return self

            async def __aexit__(self, *args):
                pass

            async def get(self, url):
                if url == "http://two/INFO":
                    raise httpx.ReadTimeout("unavailable")
                return httpx.Response(
                    200,
                    json={"track": "monza", "clients": 0, "maxclients": 50, "session": 0, "sessiontypes": [1]},
                    request=httpx.Request("GET", url),
                )

        with patch.object(live_timing, "_server_urls", {"1": "http://one/INFO", "2": "http://two/INFO"}), \
             patch.object(live_timing, "_store", None), \
             patch.object(live_timing.httpx, "AsyncClient", Client):
            first, second = await asyncio.gather(live_timing.server_snapshot("1"), live_timing.server_snapshot("2"))
        self.assertTrue(first["active"])
        self.assertEqual(first["track"], "monza")
        self.assertFalse(second["active"])


class DetailedTimingTest(unittest.IsolatedAsyncioTestCase):
    async def test_snapshots_are_separate_and_forward_server_selection(self):
        calls = []

        class Client:
            def __init__(self, **kwargs):
                pass
            async def __aenter__(self):
                return self
            async def __aexit__(self, *args):
                pass
            async def get(self, url, params):
                calls.append(params["server"])
                if params["server"] == 0:
                    raise httpx.ConnectTimeout("offline")
                return httpx.Response(200, json={"Track": "road_atlanta", "TrackConfig": "grandprix"}, request=httpx.Request("GET", url))

        with patch.object(live_timing, "_local", {"1": {}, "2": {}}), \
             patch.object(live_timing, "_store", None), \
             patch.object(live_timing.httpx, "AsyncClient", Client):
            first, second = await asyncio.gather(live_timing.snapshot("1"), live_timing.snapshot("2"))
            self.assertFalse(first["active"])
            self.assertTrue(second["active"])
            self.assertEqual(second["session"]["track"], "road_atlanta")
            self.assertCountEqual(calls, [0, 1])
            self.assertEqual((await live_timing.snapshot("2"))["session"]["track"], "road_atlanta")
            self.assertEqual(len(calls), 2)
