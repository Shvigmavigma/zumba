import asyncio
import unittest
from unittest.mock import patch

import orjson
import websockets

from app.routers import live_timing


class Browser:
    def __init__(self):
        self.sent = []

    async def accept(self):
        pass

    async def send_json(self, data):
        self.sent.append(data)

    async def close(self):
        pass


class LivePositionsTest(unittest.IsolatedAsyncioTestCase):
    async def test_large_session_message_does_not_stop_the_positions(self):
        # The race server's first message is the whole session, laps included.
        # It grows while the session runs: 2.4 MB was seen, over the 1 MiB
        # that websockets accepts by default.
        session = {"EventType": 200, "Message": {"SessionInfo": {"Track": "spa2022", "TrackConfig": ""}, "Laps": "x" * 8_000_000}}
        position = {"EventType": 53, "Message": {"CarID": 12, "Pos": {"X": 1.0, "Z": 2.0}}}

        async def race_server(connection):
            for event in (session, position):
                await connection.send(orjson.dumps(event).decode())

        browser = Browser()
        async with websockets.serve(race_server, "127.0.0.1", 0) as server:
            port = server.sockets[0].getsockname()[1]
            with patch.object(live_timing, "_origin", f"http://127.0.0.1:{port}"):
                await asyncio.wait_for(live_timing.positions(browser, "1"), 30)

        self.assertEqual(browser.sent, [{"track": "spa2022", "layout": ""}, {"slot": 12, "x": 1.0, "z": 2.0}])


if __name__ == "__main__":
    unittest.main()
