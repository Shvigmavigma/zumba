import unittest
from datetime import datetime, timezone
from types import SimpleNamespace

from fastapi import HTTPException
from pydantic import ValidationError

from app.models import MedalCode, PilotMedal, User
from app.routers import users
from app.schemas import PilotMedalAward, UserPublic


def handler(function):
    # The rate limiter wraps the handlers; call the functions under it.
    return getattr(function, "__wrapped__", function)


def pilot(user_id=5):
    return SimpleNamespace(
        id=user_id,
        nickname="CTEPH",
        first_name="Victor",
        last_name="Rezov",
        pilot_number=77,
        avatar_url=None,
        avatar_color="#1652d8",
    )


class FakeSession:
    def __init__(self, user=None, existing=None, medal=None):
        self.user = user
        self.existing = existing
        self.medal = medal
        self.added = []
        self.deleted = []
        self.commits = 0

    async def get(self, model, key):
        if model is User:
            return self.user if self.user is not None and self.user.id == key else None
        if model is PilotMedal:
            return self.medal if self.medal is not None and self.medal.id == key else None
        return None

    async def scalar(self, statement):
        return self.existing

    def add(self, item):
        self.added.append(item)

    async def delete(self, item):
        self.deleted.append(item)

    async def commit(self):
        self.commits += 1

    async def refresh(self, item):
        item.id = item.id or 7
        item.awarded_at = item.awarded_at or datetime(2026, 12, 3, tzinfo=timezone.utc)


class AwardMedalTest(unittest.IsolatedAsyncioTestCase):
    async def award(self, session, medal="f4_s2_champion", user_id=5):
        return await handler(users.award_pilot_medal)(
            user_id=user_id,
            payload=PilotMedalAward(medal=medal),
            request=None,
            admin=SimpleNamespace(id=1),
            session=session,
        )

    async def test_a_medal_is_awarded_once_per_pilot(self):
        session = FakeSession(user=pilot())
        row = await self.award(session)
        self.assertEqual(row.medal, MedalCode.f4_s2_champion)
        self.assertEqual((row.user_id, row.nickname, row.pilot_number), (5, "CTEPH", 77))
        self.assertEqual(session.added[0].awarded_by_id, 1)
        self.assertEqual(session.commits, 1)

        session.existing = session.added[0]
        with self.assertRaises(HTTPException) as caught:
            await self.award(session)
        self.assertEqual(caught.exception.status_code, 409)

    async def test_another_medal_for_the_same_pilot_is_fine(self):
        session = FakeSession(user=pilot())
        await self.award(session, "f4_s2_champion")
        row = await self.award(session, "nascar_champion")
        self.assertEqual(row.medal, MedalCode.nascar_champion)

    async def test_unknown_pilot_and_unknown_medal(self):
        with self.assertRaises(HTTPException) as caught:
            await self.award(FakeSession(user=None))
        self.assertEqual(caught.exception.status_code, 404)
        with self.assertRaises(ValidationError):
            PilotMedalAward(medal="gold_star")


class RevokeMedalTest(unittest.IsolatedAsyncioTestCase):
    async def revoke(self, session, user_id=5, medal_id=7):
        return await handler(users.revoke_pilot_medal)(user_id=user_id, medal_id=medal_id, request=None, _=None, session=session)

    async def test_revoking_removes_the_medal(self):
        medal = SimpleNamespace(id=7, user_id=5)
        session = FakeSession(medal=medal)
        await self.revoke(session)
        self.assertEqual(session.deleted, [medal])
        self.assertEqual(session.commits, 1)

    async def test_a_medal_of_another_pilot_is_not_found(self):
        session = FakeSession(medal=SimpleNamespace(id=7, user_id=9))
        with self.assertRaises(HTTPException) as caught:
            await self.revoke(session)
        self.assertEqual(caught.exception.status_code, 404)
        self.assertEqual(session.deleted, [])


class ProfileMedalsTest(unittest.TestCase):
    def test_a_profile_lists_its_medals(self):
        field = UserPublic.model_fields["medals"]
        self.assertEqual(field.default_factory(), [])


if __name__ == "__main__":
    unittest.main()
