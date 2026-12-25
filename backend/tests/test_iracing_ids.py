"""The iRacing Customer ID: request, moderation, admin edits, and the races that ask for it."""

from pydantic import ValidationError
from sqlalchemy import select

from app.models import Crew, Race, RaceRegistration
from app.iracing_ids import ensure_can_enter_race
from app.routers import crews, races, users
from app.schemas import (
    CrewCreate,
    CrewManualCreate,
    CrewPilotRequest,
    ModerationRejectRequest,
    RaceRegisterRequest,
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
        self.assertEqual([row["iracing_id_taken"] for row in await self.call(users.pending_users, moderator=self.moder)], [False])
        await self.set_user(third, iracing_id="222")
        self.assertEqual([row["iracing_id_taken"] for row in await self.call(users.pending_users, moderator=self.moder)], [True])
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

    async def test_solo_registration_asks_for_a_confirmed_id(self):
        race = await self.create_race()
        none, waiting, linked = self.pilots[:3]
        await self.edit(waiting, iracing_id="222")
        await self.set_user(linked, iracing_id="333")
        payload = RaceRegisterRequest(car_model="BMW M4 GT3", pilot_number=5)
        params = await self.rejects(403, "iracing_id_required", races.register_for_race, race_id=race.id, payload=payload, user=none)
        self.assertEqual(params, {"missing_user_ids": [none.id], "pending_user_ids": []})
        await self.rejects(403, "iracing_id_pending", races.register_for_race, race_id=race.id, payload=payload, user=waiting)
        await self.rejects(403, "iracing_id_required", races.force_register_pilot_for_race, race_id=race.id, user_id=none.id, payload=payload, _=self.admin)
        # A waiting change does not take the confirmed ID away.
        await self.edit(linked, iracing_id="444")
        await self.call(races.register_for_race, race_id=race.id, payload=payload, user=linked)
        # The other games ask for nothing.
        other = await self.create_race(game="LMU")
        await self.call(races.register_for_race, race_id=other.id, payload=payload, user=none)
        async with self.Session() as session:
            entries = (await session.scalars(select(RaceRegistration).order_by(RaceRegistration.id))).all()
            self.assertEqual([(item.race_id, item.user_id) for item in entries], [(race.id, linked.id), (other.id, none.id)])

    async def test_every_crew_member_needs_an_id(self):
        race = await self.create_race(is_crew_event=True, crew_max_pilots=4)
        creator, mate, none, waiting = self.pilots[:4]
        await self.set_user(creator, iracing_id="1")
        await self.set_user(mate, iracing_id="2")
        await self.edit(waiting, iracing_id="4")

        def crew(*invited):
            return CrewCreate(name="Crew", car_model="BMW", race_number=7, invite_user_ids=[user.id for user in invited])

        await self.rejects(403, "iracing_id_required", crews.register_race_crew, race_id=race.id, payload=crew(mate), user=none)
        params = await self.rejects(403, "iracing_id_required", crews.register_race_crew, race_id=race.id, payload=crew(none, waiting), user=creator)
        self.assertEqual(params, {"missing_user_ids": [none.id], "pending_user_ids": [waiting.id]})
        await self.rejects(403, "iracing_id_pending", crews.register_race_crew, race_id=race.id, payload=crew(waiting), user=creator)
        created = await self.call(crews.register_race_crew, race_id=race.id, payload=crew(mate), user=creator)
        crew_id = created["my_crew_id"]
        await self.rejects(403, "iracing_id_required", crews.invite_to_crew, crew_id=crew_id, payload=CrewPilotRequest(user_id=none.id), user=creator)
        await self.rejects(403, "iracing_id_required", crews.staff_add_crew_member, crew_id=crew_id, payload=CrewPilotRequest(user_id=none.id), staff=self.moder)
        await self.rejects(
            403, "iracing_id_required", crews.register_race_crew_manually, race_id=race.id, staff=self.moder,
            payload=CrewManualCreate(name="Staff", car_model="BMW", race_number=8, creator_id=none.id, member_user_ids=[]),
        )
        # An invitation sent before the ID was taken away cannot be accepted.
        await self.call(crews.approve_crew, crew_id=crew_id, staff=self.moder)
        async with self.Session() as session:
            member_id = next(member.id for member in (await session.get(Crew, crew_id)).members if member.user_id == mate.id)
        await self.set_user(mate, iracing_id=None)
        await self.rejects(403, "iracing_id_required", crews.accept_crew_invitation, member_id=member_id, user=mate)
        await self.set_user(mate, iracing_id="2")
        await self.call(crews.accept_crew_invitation, member_id=member_id, user=mate)

    async def test_championship_stages_do_not_ask(self):
        ensure_can_enter_race(Race(game="iRacing", championship_id=1), self.pilots)
