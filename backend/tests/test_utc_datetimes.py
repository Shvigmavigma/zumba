from datetime import datetime, timedelta, timezone
from unittest import TestCase

from app.schemas import ChampionshipCreate, TimeoutRequest


class UtcDatetimeTests(TestCase):
    def test_naive_timestamps_are_read_as_utc(self):
        request = TimeoutRequest(timeout_end="2026-10-25T01:30:09")
        self.assertEqual(request.timeout_end, datetime(2026, 10, 25, 1, 30, 9, tzinfo=timezone.utc))
        self.assertIs(request.timeout_end.tzinfo, timezone.utc)

    def test_offset_timestamps_become_the_same_instant_in_utc(self):
        request = TimeoutRequest(timeout_end="2026-10-25T03:30:00+03:00")
        self.assertEqual(request.timeout_end, datetime(2026, 10, 25, 0, 30, tzinfo=timezone.utc))
        self.assertEqual(request.timeout_end.utcoffset(), timedelta(0))

    def test_mixing_naive_and_aware_dates_validates_instead_of_crashing(self):
        championship = ChampionshipCreate(
            name="Season",
            classes=["GT3"],
            registration_start="2026-10-01T10:00:00",
            registration_end="2026-10-05T10:00:00+03:00",
            championship_start="2026-10-06T10:00:00Z",
            championship_end="2026-11-01T10:00:00",
        )
        self.assertEqual(championship.registration_end, datetime(2026, 10, 5, 7, tzinfo=timezone.utc))
