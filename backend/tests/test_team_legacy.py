import unittest
from datetime import datetime, timezone
from types import SimpleNamespace

from fastapi import HTTPException
from pydantic import ValidationError

from app.routers import teams
from app.schemas import TeamLegacyUpdate, TeamRead


def handler(function):
    # The rate limiter wraps the handlers; call the functions under it.
    return getattr(function, "__wrapped__", function)


def team(is_legacy=False):
    now = datetime(2026, 12, 4, tzinfo=timezone.utc)
    return SimpleNamespace(
        id=17,
        name="GETPC Racing Team",
        abbreviation="GET",
        description="",
        avatar_color="#a3e635",
        avatar_url=None,
        owner_id=23,
        is_legacy=is_legacy,
        created_at=now,
        updated_at=now,
    )


class FakeSession:
    def __init__(self, found=None):
        self.found = found
        self.commits = 0

    async def scalar(self, statement):
        return self.found

    async def commit(self):
        self.commits += 1


class TeamLegacyTests(unittest.IsolatedAsyncioTestCase):
    def test_every_team_says_whether_it_is_legacy(self):
        for flag in (False, True):
            payload = teams.team_payload(team(flag), 3, 10, None, None)
            self.assertIs(payload["is_legacy"], flag)
            self.assertIs(TeamRead(**payload).is_legacy, flag)

    async def test_an_admin_marks_a_team_legacy_and_takes_it_back(self):
        found = team()
        session = FakeSession(found)
        result = await handler(teams.set_team_legacy)(17, TeamLegacyUpdate(is_legacy=True), SimpleNamespace(), SimpleNamespace(id=1), session)
        self.assertTrue(found.is_legacy)
        self.assertEqual((result.id, result.is_legacy), (17, True))
        await handler(teams.set_team_legacy)(17, TeamLegacyUpdate(is_legacy=False), SimpleNamespace(), SimpleNamespace(id=1), session)
        self.assertFalse(found.is_legacy)
        self.assertEqual(session.commits, 2)

    async def test_a_missing_team_is_not_found(self):
        with self.assertRaises(HTTPException) as caught:
            await handler(teams.set_team_legacy)(99, TeamLegacyUpdate(is_legacy=True), SimpleNamespace(), SimpleNamespace(id=1), FakeSession())
        self.assertEqual(caught.exception.status_code, 404)

    def test_the_mark_is_a_yes_or_a_no(self):
        with self.assertRaises(ValidationError):
            TeamLegacyUpdate(is_legacy="sometimes")


if __name__ == "__main__":
    unittest.main()
