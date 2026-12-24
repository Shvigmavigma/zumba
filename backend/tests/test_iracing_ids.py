"""The iRacing Customer ID: request, moderation and admin edits."""

from pydantic import ValidationError

from app.routers import users
from app.schemas import (
    ModerationRejectRequest,
    UserAdminUpdate,
    UserPublic,
    UserUpdate,
)
from tests.iracing_base import IracingDbTest


class IracingIdTest(IracingDbTest):
    async def edit(self, user, **fields):
        return await self.call(users.update_me, payload=UserUpdate(**fields), user=user)

    async def test_request_is_merged_and_applied_by_a_moderator(self):
        pilot = self.pilots[0]
        answer = await self.edit(pilot, iracing_id=" 123456 ")
        self.assertIsNone(answer["iracing_id"])
        self.assertEqual(answer["pending_profile_changes"], {"iracing_id": "123456"})
        # Another edit joins the request instead of replacing it; a value put back leaves it.
        answer = await self.edit(pilot, nickname="Fresh", country="RU")
        self.assertEqual(answer["pending_profile_changes"], {"iracing_id": "123456", "nickname": "Fresh", "country": "RU"})
        answer = await self.edit(pilot, nickname=pilot.nickname)
        self.assertEqual(answer["pending_profile_changes"], {"iracing_id": "123456", "country": "RU"})

        queue = await self.call(users.pending_users, moderator=self.moder)
        self.assertEqual([(row["iracing_id"], row["pending_profile_changes"]["iracing_id"]) for row in queue], [(None, "123456")])
        approved = await self.call(users.approve_user, user_id=pilot.id, moderator=self.moder)
        self.assertEqual((approved.iracing_id, approved.country, approved.pending_profile_changes), ("123456", "RU", None))
        history = await self.call(users.moderation_history, moderator=self.moder)
        self.assertEqual(history[0]["request_snapshot"]["iracing_id"], "123456")

        # The confirmed ID stays until a change or a removal is approved.
        answer = await self.edit(pilot, iracing_id="654321")
        self.assertEqual((answer["iracing_id"], answer["pending_profile_changes"]), ("123456", {"iracing_id": "654321"}))
        await self.call(users.reject_user, user_id=pilot.id, payload=ModerationRejectRequest(reason="Wrong"), moderator=self.moder)
        answer = await self.edit(pilot, iracing_id="")
        self.assertEqual((answer["iracing_id"], answer["pending_profile_changes"]), ("123456", {"iracing_id": None}))
        approved = await self.call(users.approve_user, user_id=pilot.id, moderator=self.moder)
        self.assertIsNone(approved.iracing_id)
        # Without a confirmed ID an empty value takes the request back.
        await self.edit(pilot, iracing_id="123456")
        self.assertIsNone((await self.edit(pilot, iracing_id=None))["pending_profile_changes"])

    async def test_id_is_unique_among_confirmed_and_requested(self):
        first, second, third = self.pilots[:3]
        await self.set_user(first, iracing_id="111")
        await self.edit(second, iracing_id="222")
        for taken in ("111", "222"):
            params = await self.rejects(409, "iracing_id_taken", users.update_me, payload=UserUpdate(iracing_id=taken), user=third)
            self.assertEqual(params, {"iracing_id": taken})
            await self.rejects(409, "iracing_id_taken", users.update_user_profile, user_id=third.id, payload=UserAdminUpdate(iracing_id=taken), admin=self.admin)
        # The ID went to somebody else while the request waited: the request stays in the queue.
        await self.set_user(third, iracing_id="222")
        await self.rejects(409, "iracing_id_taken", users.approve_user, user_id=second.id, moderator=self.moder)
        self.assertEqual((await self.user(second)).pending_profile_changes, {"iracing_id": "222"})

    async def test_admin_sets_and_clears_the_id_and_keeps_a_request(self):
        pilot = self.pilots[0]
        await self.edit(pilot, iracing_id="123", nickname="Fresh")

        async def admin_edit(**fields):
            return await self.call(users.update_user_profile, user_id=pilot.id, payload=UserAdminUpdate(**fields), admin=self.admin)

        self.assertEqual((await admin_edit(country="RU"))["pending_profile_changes"], {"iracing_id": "123"})
        answer = await admin_edit(iracing_id="555")
        self.assertEqual((answer["iracing_id"], answer["pending_profile_changes"]), ("555", None))
        self.assertIsNone((await admin_edit(iracing_id=None))["iracing_id"])
        self.assertEqual((await self.edit(self.admin, iracing_id="777"))["iracing_id"], "777")

    def test_only_digits_and_never_in_the_public_profile(self):
        for value in ("12a", "-5", "0123", "1" * 13, "１２３"):
            with self.assertRaises(ValidationError):
                UserUpdate(iracing_id=value)
        self.assertNotIn("iracing_id", UserPublic.model_fields)
