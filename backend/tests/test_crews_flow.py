"""Crew races end to end against a real PostgreSQL database (a scratch
database is created next to the configured one; the tests are skipped when
PostgreSQL is not reachable).

The endpoint functions are called directly, as the other router tests do,
each call with its own session like a request.
"""

import unittest
import uuid
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest import mock

from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import select, text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app import db
from app.models import (
    Championship,
    Crew,
    CrewMember,
    CrewMemberStatus,
    Notification,
    Race,
    RaceStatus,
    Role,
    Team,
    TeamApplicationStatus,
    User,
    UserStatus,
)
from app.deps import require_admin
from app.notifications import purge_expired_notifications
from app.routers import championships, crews, notifications, race_assets, races
from app.schemas import (
    AcCarModsUpdate,
    AcsmResultsUpload,
    ChampionshipApplyRequest,
    ChampionshipCarUpdate,
    ChampionshipRegistrationModeration,
    ChampionshipRegistrationRead,
    CrewCreate,
    CrewManualCreate,
    CrewPilotRequest,
    CrewRejectRequest,
    CrewUpdate,
    ManualCrewResultsUpload,
    NotificationDeleteRequest,
    RaceCreate,
    RaceRegisterRequest,
    TeamRaceRegisterRequest,
)
from app.race_assets import get_race_assets
from app.services import build_rating_changes, get_rating_change_coefficient, user_game_rating_state


REQUEST = SimpleNamespace()
CAR = "BMW M4 GT3"


def handler(function):
    # The rate limiter wraps the handlers; call the functions under it.
    return getattr(function, "__wrapped__", function)


def now() -> datetime:
    return datetime.now(timezone.utc)


class CrewFlowTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        url = make_url(db.settings.database_url)
        database_name = f"bmrl_test_{uuid.uuid4().hex[:12]}"
        admin_engine = create_async_engine(url, isolation_level="AUTOCOMMIT", poolclass=NullPool)
        self.addAsyncCleanup(admin_engine.dispose)
        try:
            async with admin_engine.connect() as conn:
                await conn.execute(text(f'CREATE DATABASE "{database_name}"'))
        except OSError as error:
            self.skipTest(f"PostgreSQL is not reachable: {error}")
        self.addAsyncCleanup(self.drop_database, admin_engine, database_name)
        self.engine = create_async_engine(url.set(database=database_name), poolclass=NullPool)
        self.addAsyncCleanup(self.engine.dispose)
        patcher = mock.patch.object(db, "engine", self.engine)
        patcher.start()
        self.addCleanup(patcher.stop)
        await db.init_db()
        self.Session = async_sessionmaker(self.engine, class_=AsyncSession, expire_on_commit=False)
        async with self.Session() as session:
            self.admin = self.make_user(session, 0, Role.admin)
            self.moder = self.make_user(session, 1, Role.moder)
            self.pilots = [self.make_user(session, index, Role.pilot) for index in range(2, 12)]
            await session.commit()

    async def drop_database(self, admin_engine: AsyncEngine, database_name: str) -> None:
        async with admin_engine.connect() as conn:
            await conn.execute(text(f'DROP DATABASE IF EXISTS "{database_name}" WITH (FORCE)'))

    def make_user(self, session: AsyncSession, index: int, role: Role) -> User:
        user = User(
            login=f"user{index}",
            email=f"user{index}@example.com",
            password_hash="not-a-real-hash",
            first_name="Pilot",
            last_name=str(index),
            nickname=f"Pilot{index}",
            pilot_number=index + 1,
            steam_id=f"7656119800000{index:04d}",
            role=role,
            status=UserStatus.active,
        )
        session.add(user)
        return user

    async def call(self, function, **kwargs):
        async with self.Session() as session:
            return await handler(function)(request=REQUEST, session=session, **kwargs)

    async def rejects(self, status_code: int, function, **kwargs) -> str:
        with self.assertRaises(HTTPException) as caught:
            await self.call(function, **kwargs)
        self.assertEqual(caught.exception.status_code, status_code, caught.exception.detail)
        return caught.exception.detail

    async def create_race(self, crew_max: int | None = 3, team: bool = False, max_crews: int = 20) -> Race:
        payload = RaceCreate(
            name="Crew Endurance",
            description="",
            server_link="",
            registration_start=now() - timedelta(hours=1),
            datetime_end=now() + timedelta(days=1),
            datetime_start=now() + timedelta(days=2),
            max_pilots=max_crews,
            car_class="GT3",
            track="Monza",
            is_team_event=team,
            is_crew_event=crew_max is not None,
            crew_max_pilots=crew_max,
            is_official=True,
        )
        race = await self.call(races.create_race, payload=payload, user=self.admin)
        self.assertEqual(race.status, RaceStatus.registration_open)
        self.assertEqual((race.is_crew_event, race.crew_max_pilots), (crew_max is not None, crew_max))
        async with self.Session() as session:
            # One known car, whatever the class list of the installation holds.
            stored = await session.get(Race, race.id)
            stored.allowed_cars = [CAR]
            await session.commit()
        return race

    async def register(self, race: Race, creator: User, name: str = "Viridian", invite: list[User] = (), number: int | None = None) -> dict:
        payload = CrewCreate(name=name, car_model=CAR, race_number=number or creator.pilot_number, invite_user_ids=[user.id for user in invite])
        return await self.call(crews.register_race_crew, race_id=race.id, payload=payload, user=creator)

    async def crew_of(self, creator: User) -> Crew:
        async with self.Session() as session:
            return await session.scalar(select(Crew).where(Crew.creator_id == creator.id))

    async def member_status(self, crew_id: int, user: User) -> CrewMemberStatus | None:
        async with self.Session() as session:
            return await session.scalar(select(CrewMember.status).where(CrewMember.crew_id == crew_id, CrewMember.user_id == user.id))

    async def notices(self, user: User, kind: str | None = None) -> list[Notification]:
        async with self.Session() as session:
            stmt = select(Notification).where(Notification.user_id == user.id).order_by(Notification.id)
            if kind:
                stmt = stmt.where(Notification.kind == kind)
            return list((await session.scalars(stmt)).all())

    async def listed_notices(self, user: User) -> list:
        """The pilot's crew invitations as the notification list returns them."""
        async with self.Session() as session:
            listed = await handler(notifications.list_notifications)(request=REQUEST, user=user, session=session)
        return [note for note in listed if note.kind == "crew_invitation"]

    async def invitation_id(self, crew_id: int, user: User) -> int:
        async with self.Session() as session:
            return await session.scalar(select(CrewMember.id).where(CrewMember.crew_id == crew_id, CrewMember.user_id == user.id))

    # ------------------------------------------------------------ scenarios

    async def test_full_flow_invitations_go_out_only_after_approval(self):
        race = await self.create_race(crew_max=3)
        creator, first, second = self.pilots[0], self.pilots[1], self.pilots[2]
        await self.register(race, creator, "Viridian", [first, second])
        crew = await self.crew_of(creator)
        self.assertEqual(crew.status, TeamApplicationStatus.pending)
        self.assertEqual(await self.member_status(crew.id, creator), CrewMemberStatus.accepted)
        self.assertEqual(await self.member_status(crew.id, first), CrewMemberStatus.queued)
        # Not approved yet: nobody is invited.
        self.assertEqual(await self.notices(first), [])
        await self.rejects(409, crews.accept_crew_invitation, member_id=await self.invitation_id(crew.id, first), user=first)

        await self.call(crews.approve_crew, crew_id=crew.id, staff=self.moder)
        for invitee in (first, second):
            self.assertEqual(await self.member_status(crew.id, invitee), CrewMemberStatus.invited)
            [invitation] = await self.notices(invitee, "crew_invitation")
            self.assertEqual(invitation.params["crew_name"], "Viridian")
            self.assertEqual(invitation.params["event_id"], race.id)
        self.assertEqual(len(await self.notices(creator, "crew_approved")), 1)

        listing = await self.call(crews.accept_crew_invitation, member_id=await self.invitation_id(crew.id, first), user=first)
        self.assertEqual(listing["my_crew_id"], crew.id)
        self.assertEqual(await self.member_status(crew.id, first), CrewMemberStatus.accepted)
        self.assertEqual(len(await self.notices(creator, "crew_invitation_accepted")), 1)
        # Ignoring an invitation changes nothing.
        self.assertEqual(await self.member_status(crew.id, second), CrewMemberStatus.invited)

        public = await self.call(crews.list_race_crews, race_id=race.id, viewer=None)
        [shown] = public["crews"]
        self.assertEqual({member["user_id"] for member in shown["members"]}, {creator.id, first.id})
        self.assertIsNone(shown["rejection_reason"])

        # The pilot sees and reads their notifications.
        async with self.Session() as session:
            unread = await handler(notifications.unread_notification_count)(request=REQUEST, user=second, session=session)
        self.assertEqual(unread["unread"], 1)
        [note] = await self.notices(second)
        async with self.Session() as session:
            await handler(notifications.mark_notification_read)(notification_id=note.id, request=REQUEST, user=second, session=session)
            self.assertEqual((await handler(notifications.unread_notification_count)(request=REQUEST, user=second, session=session))["unread"], 0)
            with self.assertRaises(HTTPException):
                await handler(notifications.mark_notification_read)(notification_id=note.id, request=REQUEST, user=first, session=session)

    async def add_notices(self, user: User, *ages: tuple[int, int | None]) -> list[int]:
        """Notifications by (days since created, days since read or None)."""
        async with self.Session() as session:
            notes = [
                Notification(
                    user_id=user.id,
                    kind="crew_approved",
                    created_at=now() - timedelta(days=created),
                    read_at=None if read is None else now() - timedelta(days=read),
                )
                for created, read in ages
            ]
            session.add_all(notes)
            await session.commit()
            return [note.id for note in notes]

    async def test_old_notifications_are_purged(self):
        pilot = self.pilots[0]
        ids = await self.add_notices(pilot, (29, 29), (31, 31), (59, None), (61, None), (90, 1))
        async with self.Session() as session:
            await purge_expired_notifications(session)
            await session.commit()
        self.assertEqual([note.id for note in await self.notices(pilot)], [ids[0], ids[2], ids[4]])

    async def test_a_pilot_deletes_only_their_own_notifications(self):
        pilot, other = self.pilots[0], self.pilots[1]
        first, second, third = await self.add_notices(pilot, (1, None), (1, None), (1, 0))
        [foreign] = await self.add_notices(other, (1, None))

        result = await self.call(notifications.delete_notifications, payload=NotificationDeleteRequest(ids=[first, foreign]), user=pilot)
        self.assertEqual(result, {"unread": 1})
        self.assertEqual([note.id for note in await self.notices(pilot)], [second, third])
        self.assertEqual(len(await self.notices(other)), 1)
        with self.assertRaises(ValidationError):
            NotificationDeleteRequest(ids=[])

        self.assertEqual(await self.call(notifications.delete_all_notifications, user=pilot), {"unread": 0})
        self.assertEqual(await self.notices(pilot), [])
        self.assertEqual(len(await self.notices(other)), 1)

    async def test_a_crew_whose_change_is_being_checked_still_competes(self):
        race = await self.create_race(crew_max=3)
        creator, other = self.pilots[0], self.pilots[1]
        await self.register(race, creator, "Viridian")
        await self.register(race, other, "Emerald")
        crew, second = await self.crew_of(creator), await self.crew_of(other)
        for item in (crew, second):
            await self.call(crews.approve_crew, crew_id=item.id, staff=self.moder)
        await self.call(crews.update_crew, crew_id=crew.id, payload=CrewUpdate(name="Emerald"), user=creator)
        self.assertEqual((await self.crew_of(creator)).status, TeamApplicationStatus.pending)

        async with self.Session() as session:
            stored = await session.get(Race, race.id)
            stored.game = "AC"
            # A car named like a folder needs no mod setting.
            for item in (await session.scalars(select(Crew).where(Crew.race_id == race.id))).all():
                item.car_model = "ks_bmw_m4"
            await session.commit()
            entry_list = await races.build_ac_entry_list(session, stored)
            stored.game = "ACC"
            await session.commit()
        self.assertEqual(entry_list.count("TEAM=Emerald "), 2)
        self.assertNotIn("#", entry_list)
        self.assertIn(f"GUID={creator.steam_id}", entry_list)

        payload = ManualCrewResultsUpload(
            rows=[
                {"crew_id": crew.id, "finish_ms": 3_600_000, "lap_count": 40, "drivers": [{"user_id": creator.id, "laps": 40}]},
                {"crew_id": second.id, "finish_ms": 3_700_000, "lap_count": 40, "drivers": [{"user_id": other.id, "laps": 40}]},
            ]
        )
        await self.call(races.upload_manual_crew_results, race_id=race.id, payload=payload, user=self.admin)
        async with self.Session() as session:
            stored = await session.get(Race, race.id)
        self.assertEqual({row["crew_id"] for row in stored.results["rows"]}, {crew.id, second.id})

    async def test_admins_change_the_car_mods_apart_from_the_other_assets(self):
        route = next(item for item in race_assets.router.routes if item.path == "/ac-car-mods")
        self.assertIn(require_admin, [dependency.call for dependency in route.dependant.dependencies])
        async with self.Session() as session:
            before = await get_race_assets(session)
        payload = AcCarModsUpdate(ac_car_mods={CAR: {"folder": "lmgt3_bmw_m4_gt3"}})
        await self.call(race_assets.update_ac_car_mods, payload=payload, _=self.admin)
        # The admin's full save does not carry the mods and must not wipe them.
        data = before.model_dump()
        del data["ac_car_mods"]
        await self.call(race_assets.update_race_assets, payload=type(before).model_validate(data), _=self.admin)
        async with self.Session() as session:
            after = await get_race_assets(session)
        self.assertEqual(after.ac_car_mods[CAR].folder, "lmgt3_bmw_m4_gt3")
        self.assertEqual(after.classes, before.classes)

    async def test_crew_size_limit_counts_the_creator(self):
        race = await self.create_race(crew_max=2)
        creator = self.pilots[0]
        await self.rejects(409, crews.register_race_crew, race_id=race.id, user=creator, payload=CrewCreate(name="Big", car_model=CAR, race_number=5, invite_user_ids=[self.pilots[1].id, self.pilots[2].id]))
        await self.register(race, creator, "Pair", [self.pilots[1]])
        crew = await self.crew_of(creator)
        await self.rejects(409, crews.invite_to_crew, crew_id=crew.id, payload=CrewPilotRequest(user_id=self.pilots[2].id), user=creator)
        await self.rejects(409, crews.staff_add_crew_member, crew_id=crew.id, payload=CrewPilotRequest(user_id=self.pilots[2].id), staff=self.admin)

        solo = await self.create_race(crew_max=1)
        await self.rejects(409, crews.register_race_crew, race_id=solo.id, user=creator, payload=CrewCreate(name="Solo", car_model=CAR, race_number=5, invite_user_ids=[self.pilots[1].id]))
        await self.register(solo, creator, "Solo")

    async def test_name_is_validated_and_equal_names_are_numbered(self):
        race = await self.create_race()
        for bad in ("Viridian!", "a" * 25, "   "):
            with self.subTest(name=bad):
                await self.rejects(400, crews.register_race_crew, race_id=race.id, user=self.pilots[0], payload=CrewCreate(name=bad, car_model=CAR, race_number=7))
        await self.register(race, self.pilots[0], "Viridian")
        await self.register(race, self.pilots[1], "viridian")
        await self.register(race, self.pilots[2], "Лайм Ёж")
        listing = await self.call(crews.list_race_crews, race_id=race.id, viewer=self.admin)
        names = sorted(crew["display_name"] for crew in listing["crews"])
        self.assertEqual(names, sorted(["Viridian #1", "viridian #2", "Лайм Ёж"]))
        # The number is the system's: the stored name is what the pilot typed.
        crew = await self.crew_of(self.pilots[1])
        self.assertEqual(crew.name, "viridian")
        # Numbering is per race.
        other = await self.create_race()
        listing = await self.register(other, self.pilots[0], "Viridian")
        self.assertEqual(listing["crews"][0]["display_name"], "Viridian")

    async def test_a_pilot_is_in_one_crew_per_race(self):
        race = await self.create_race()
        creator_a, creator_b, pilot = self.pilots[0], self.pilots[1], self.pilots[2]
        await self.register(race, creator_a, "Alpha", [pilot])
        await self.register(race, creator_b, "Bravo", [pilot])
        crew_a, crew_b = await self.crew_of(creator_a), await self.crew_of(creator_b)
        # A creator cannot register a second crew, nor be invited elsewhere.
        detail = await self.rejects(409, crews.register_race_crew, race_id=race.id, user=creator_a, payload=CrewCreate(name="Again", car_model=CAR, race_number=50))
        self.assertEqual(detail, crews.ERR_ALREADY_IN_CREW)
        await self.call(crews.approve_crew, crew_id=crew_a.id, staff=self.moder)
        await self.call(crews.approve_crew, crew_id=crew_b.id, staff=self.moder)
        self.assertEqual([note.actionable for note in await self.listed_notices(pilot)], [True, True])
        await self.call(crews.accept_crew_invitation, member_id=await self.invitation_id(crew_a.id, pilot), user=pilot)
        # The notification list no longer offers either invitation: one is answered, the other closed.
        self.assertEqual([note.actionable for note in await self.listed_notices(pilot)], [False, False])
        # The other invitation ended; its creator was told and got a free seat.
        self.assertEqual(await self.member_status(crew_b.id, pilot), CrewMemberStatus.declined)
        [declined] = await self.notices(creator_b, "crew_invitation_declined")
        self.assertTrue(declined.params["joined_other"])
        await self.rejects(409, crews.accept_crew_invitation, member_id=await self.invitation_id(crew_b.id, pilot), user=pilot)
        detail = await self.rejects(409, crews.invite_to_crew, crew_id=crew_b.id, payload=CrewPilotRequest(user_id=pilot.id), user=creator_b)
        self.assertEqual(detail, crews.ERR_PILOT_IN_OTHER_CREW)
        detail = await self.rejects(409, crews.register_race_crew, race_id=race.id, user=pilot, payload=CrewCreate(name="Mine", car_model=CAR, race_number=51))
        self.assertEqual(detail, crews.ERR_ALREADY_IN_CREW)
        await self.rejects(409, crews.staff_add_crew_member, crew_id=crew_b.id, payload=CrewPilotRequest(user_id=pilot.id), staff=self.admin)
        # The database holds the rule too.
        async with self.Session() as session:
            session.add(CrewMember(crew_id=crew_b.id, race_id=race.id, user_id=pilot.id, status=CrewMemberStatus.accepted))
            with self.assertRaises(Exception):
                await session.commit()

    async def test_decline_tells_the_creator_and_a_replacement_goes_out_without_moderation(self):
        race = await self.create_race(crew_max=3)
        creator, declining, replacement, another = self.pilots[0], self.pilots[1], self.pilots[2], self.pilots[3]
        await self.register(race, creator, "Viridian", [declining])
        crew = await self.crew_of(creator)
        await self.call(crews.approve_crew, crew_id=crew.id, staff=self.moder)
        await self.call(crews.decline_crew_invitation, member_id=await self.invitation_id(crew.id, declining), user=declining)
        [notice] = await self.notices(creator, "crew_invitation_declined")
        self.assertEqual(notice.params["pilot_id"], declining.id)

        # Invite the same pilot again: it goes out at once, the crew stays approved.
        await self.call(crews.invite_to_crew, crew_id=crew.id, payload=CrewPilotRequest(user_id=declining.id), user=creator)
        crew = await self.crew_of(creator)
        self.assertEqual(crew.status, TeamApplicationStatus.approved)
        self.assertEqual(await self.member_status(crew.id, declining), CrewMemberStatus.invited)
        self.assertEqual(len(await self.notices(declining, "crew_invitation")), 2)

        # Declined again: this time someone else is invited, also at once.
        await self.call(crews.decline_crew_invitation, member_id=await self.invitation_id(crew.id, declining), user=declining)
        await self.call(crews.invite_to_crew, crew_id=crew.id, payload=CrewPilotRequest(user_id=replacement.id), user=creator)
        crew = await self.crew_of(creator)
        self.assertEqual(crew.status, TeamApplicationStatus.approved)
        self.assertEqual(await self.member_status(crew.id, replacement), CrewMemberStatus.invited)
        self.assertEqual(len(await self.notices(replacement, "crew_invitation")), 1)

        # No free replacement seat left: a further invitation is a change of the crew.
        await self.call(crews.invite_to_crew, crew_id=crew.id, payload=CrewPilotRequest(user_id=another.id), user=creator)
        crew = await self.crew_of(creator)
        self.assertEqual(crew.status, TeamApplicationStatus.pending)
        self.assertEqual(await self.member_status(crew.id, another), CrewMemberStatus.queued)
        self.assertEqual(await self.notices(another), [])

    async def test_renaming_or_changing_an_approved_crew_sends_it_to_moderation(self):
        race = await self.create_race(crew_max=3)
        creator, member = self.pilots[0], self.pilots[1]
        await self.register(race, creator, "Viridian", [member])
        crew = await self.crew_of(creator)
        await self.call(crews.approve_crew, crew_id=crew.id, staff=self.moder)
        await self.call(crews.accept_crew_invitation, member_id=await self.invitation_id(crew.id, member), user=member)

        await self.call(crews.update_crew, crew_id=crew.id, payload=CrewUpdate(name="Lime"), user=creator)
        crew = await self.crew_of(creator)
        self.assertEqual((crew.name, crew.status), ("Lime", TeamApplicationStatus.pending))
        await self.call(crews.approve_crew, crew_id=crew.id, staff=self.moder)

        await self.call(crews.remove_from_crew, crew_id=crew.id, user_id=member.id, user=creator)
        crew = await self.crew_of(creator)
        self.assertEqual(crew.status, TeamApplicationStatus.pending)
        self.assertEqual(await self.member_status(crew.id, member), CrewMemberStatus.canceled)
        self.assertEqual(len(await self.notices(member, "crew_member_removed")), 1)
        await self.call(crews.approve_crew, crew_id=crew.id, staff=self.moder)

        # Only the creator changes the crew.
        await self.rejects(403, crews.update_crew, crew_id=crew.id, payload=CrewUpdate(name="Mine"), user=member)
        await self.rejects(400, crews.remove_from_crew, crew_id=crew.id, user_id=creator.id, user=creator)

    async def test_a_rejection_needs_a_reason_and_tells_the_creator(self):
        with self.assertRaises(ValidationError):
            CrewRejectRequest(reason="  ")
        race = await self.create_race()
        creator = self.pilots[0]
        await self.register(race, creator, "Viridian", [self.pilots[1]])
        crew = await self.crew_of(creator)
        await self.call(crews.reject_crew, crew_id=crew.id, payload=CrewRejectRequest(reason="  Offensive name "), staff=self.moder)
        crew = await self.crew_of(creator)
        self.assertEqual((crew.status, crew.rejection_reason), (TeamApplicationStatus.rejected, "Offensive name"))
        [notice] = await self.notices(creator, "crew_rejected")
        self.assertEqual(notice.params["reason"], "Offensive name")
        self.assertEqual(await self.notices(self.pilots[1]), [])
        # The creator fixes the crew: it is back in the queue.
        await self.call(crews.update_crew, crew_id=crew.id, payload=CrewUpdate(name="Lime"), user=creator)
        self.assertEqual((await self.crew_of(creator)).status, TeamApplicationStatus.pending)
        queue = await self.call(crews.list_crews_for_moderation, staff=self.moder)
        self.assertEqual([item["id"] for item in queue], [crew.id])
        self.assertIsNotNone(queue[0]["history"])

    async def test_staff_register_rename_and_change_pilots_without_moderation(self):
        race = await self.create_race(crew_max=3)
        creator, member, extra = self.pilots[0], self.pilots[1], self.pilots[2]
        await self.call(
            crews.register_race_crew_manually,
            race_id=race.id,
            staff=self.moder,
            payload=CrewManualCreate(name="Viridian", car_model=CAR, race_number=33, creator_id=creator.id, member_user_ids=[member.id]),
        )
        crew = await self.crew_of(creator)
        self.assertEqual(crew.status, TeamApplicationStatus.approved)
        self.assertEqual(await self.member_status(crew.id, member), CrewMemberStatus.accepted)
        self.assertEqual(len(await self.notices(member, "crew_member_added")), 1)

        await self.register(race, self.pilots[3], "Viridian")
        await self.rejects(400, crews.staff_update_crew, crew_id=crew.id, payload=CrewUpdate(name="Bad_Name"), staff=self.admin)
        await self.call(crews.staff_update_crew, crew_id=crew.id, payload=CrewUpdate(name="Lime"), staff=self.admin)
        await self.call(crews.staff_add_crew_member, crew_id=crew.id, payload=CrewPilotRequest(user_id=extra.id), staff=self.admin)
        await self.call(crews.staff_remove_crew_member, crew_id=crew.id, user_id=member.id, staff=self.moder)
        crew = await self.crew_of(creator)
        self.assertEqual((crew.name, crew.status), ("Lime", TeamApplicationStatus.approved))
        self.assertEqual(await self.member_status(crew.id, extra), CrewMemberStatus.accepted)
        self.assertEqual(await self.member_status(crew.id, member), CrewMemberStatus.canceled)
        self.assertEqual([entry["action"] for entry in crew.history], ["registered_by_staff", "renamed", "added_by_staff", "removed"])
        # A staff rename keeps the numbering of equal names.
        await self.call(crews.staff_update_crew, crew_id=crew.id, payload=CrewUpdate(name="viridian"), staff=self.admin)
        listing = await self.call(crews.list_race_crews, race_id=race.id, viewer=self.admin)
        self.assertEqual(sorted(item["display_name"] for item in listing["crews"]), ["Viridian #2", "viridian #1"])

    async def test_every_driver_gets_the_rating_of_the_crews_place_as_in_a_solo_race(self):
        race = await self.create_race(crew_max=2)
        a1, a2, b1 = self.pilots[0], self.pilots[1], self.pilots[2]
        for creator, members, number in ((a1, [a2], 10), (b1, [], 20)):
            await self.call(
                crews.register_race_crew_manually,
                race_id=race.id,
                staff=self.admin,
                payload=CrewManualCreate(name=f"Crew {number}", car_model=CAR, race_number=number, creator_id=creator.id, member_user_ids=[m.id for m in members]),
            )
        crew_a, crew_b = await self.crew_of(a1), await self.crew_of(b1)
        payload = ManualCrewResultsUpload(
            rows=[
                {"crew_id": crew_a.id, "finish_ms": 3_600_000, "lap_count": 40, "drivers": [{"user_id": a1.id, "laps": 20}, {"user_id": a2.id, "laps": 20}]},
                {"crew_id": crew_b.id, "finish_ms": 3_610_000, "lap_count": 40, "drivers": [{"user_id": b1.id, "laps": 40}]},
            ]
        )
        await self.call(races.upload_manual_crew_results, race_id=race.id, payload=payload, user=self.admin)

        solo_users = {1: SimpleNamespace(id=1, rating=1000, rating_race_count=0, game_ratings={}, exclude_from_rer=False), 2: SimpleNamespace(id=2, rating=1000, rating_race_count=0, game_ratings={}, exclude_from_rer=False)}
        async with self.Session() as session:
            coefficient = await get_rating_change_coefficient(session)
        solo_changes, _ = build_rating_changes([{"user_id": 1, "position": 1, "finish_ms": 1}, {"user_id": 2, "position": 2, "finish_ms": 2}], solo_users, "ACC", coefficient)
        solo = {change["user_id"]: change["delta"] for change in solo_changes}
        async with self.Session() as session:
            ratings = {user.id: user_game_rating_state(user, "ACC") for user in (await session.scalars(select(User))).all()}
            stored = await session.get(Race, race.id)
        self.assertEqual(ratings[a1.id], (1000 + solo[1], 1))
        self.assertEqual(ratings[a2.id], (1000 + solo[1], 1))
        self.assertEqual(ratings[b1.id], (1000 + solo[2], 1))
        self.assertTrue(stored.rating_applied)
        self.assertEqual({row["crew_id"]: row["position"] for row in stored.results["rows"]}, {crew_a.id: 1, crew_b.id: 2})
        # A driver of a crew that is not theirs cannot be entered.
        bad = ManualCrewResultsUpload(rows=[{"crew_id": crew_b.id, "finish_ms": 1, "lap_count": 1, "drivers": [{"user_id": a1.id, "laps": 1}]}])
        await self.rejects(400, races.upload_manual_crew_results, race_id=race.id, payload=bad, user=self.admin)

    async def test_crews_of_a_championship_start_in_its_stages_and_score(self):
        start = now()
        async with self.Session() as session:
            championship = Championship(
                name="Crew Cup",
                classes=["GT3"],
                registration_start=start - timedelta(hours=1),
                registration_end=start + timedelta(days=1),
                championship_start=start + timedelta(days=2),
                championship_end=start + timedelta(days=30),
                is_crew_event=True,
                crew_max_pilots=2,
                is_published=True,
                creator_id=self.admin.id,
            )
            session.add(championship)
            await session.flush()
            stage = Race(
                name="Crew Cup R1", description="", server_link="", registration_start=start + timedelta(days=3),
                datetime_start=start + timedelta(days=3), datetime_end=start + timedelta(days=3, hours=2), max_pilots=500,
                car_class="GT3", track="Monza", status=RaceStatus.not_started, creator_id=self.admin.id, is_official=True,
                championship_id=championship.id, championship_round=1, is_crew_event=True, crew_max_pilots=2,
            )
            session.add(stage)
            await session.commit()
            cars = championships.cars_for_championship(championship, await get_race_assets(session))
        car = cars[0] if cars else CAR
        a1, a2, b1 = self.pilots[0], self.pilots[1], self.pilots[2]
        # Crews register in the championship, not in a stage.
        await self.rejects(400, crews.register_race_crew, race_id=stage.id, user=a1, payload=CrewCreate(name="Alpha", car_model=car, race_number=10))
        await self.call(crews.register_championship_crew, championship_id=championship.id, user=a1, payload=CrewCreate(name="Alpha", car_model=car, race_number=10, invite_user_ids=[a2.id]))
        await self.call(crews.register_championship_crew, championship_id=championship.id, user=b1, payload=CrewCreate(name="Bravo", car_model=car, race_number=20))
        crew_a, crew_b = await self.crew_of(a1), await self.crew_of(b1)
        for crew in (crew_a, crew_b):
            await self.call(crews.approve_crew, crew_id=crew.id, staff=self.moder)
        await self.call(crews.accept_crew_invitation, member_id=await self.invitation_id(crew_a.id, a2), user=a2)
        stage_listing = await self.call(crews.list_race_crews, race_id=stage.id, viewer=None)
        self.assertEqual(stage_listing["event"]["kind"], "championship")
        self.assertEqual(len(stage_listing["crews"]), 2)

        payload = ManualCrewResultsUpload(
            rows=[
                {"crew_id": crew_b.id, "finish_ms": 3_600_000, "lap_count": 40, "drivers": [{"user_id": b1.id, "laps": 40}]},
                {"crew_id": crew_a.id, "finish_ms": 3_700_000, "lap_count": 40, "drivers": [{"user_id": a1.id, "laps": 40}, {"user_id": a2.id, "laps": 0}]},
            ]
        )
        await self.call(races.upload_manual_crew_results, race_id=stage.id, payload=payload, user=self.admin)
        async with self.Session() as session:
            championship = await session.get(Championship, championship.id)
            data = await championships.serialize_championship(session, championship, None)
        self.assertEqual([(item["name"], item["points"]) for item in data["crew_standings"]], [("Bravo", 25), ("Alpha", 18)])
        pilots = {item["user_id"]: item["points"] for item in data["standings"]}
        # a2 did not drive this stage: no points for it.
        self.assertEqual(pilots, {b1.id: 25, a1.id: 18})

    async def make_ac(self, race: Race) -> Race:
        async with self.Session() as session:
            stored = await session.get(Race, race.id)
            stored.game = "AC"
            stored.allowed_cars = ["ks_bmw", "ks_audi"]
            await session.commit()
            return stored

    async def entry_list(self, race: Race) -> str:
        async with self.Session() as session:
            return await races.build_ac_entry_list(session, await session.get(Race, race.id))

    async def test_an_older_database_gets_the_livery_columns(self):
        tables = ("race_registrations", "championship_registrations", "team_race_registrations", "crews")
        async with self.engine.begin() as conn:
            for table in tables:
                await conn.execute(text(f"ALTER TABLE {table} DROP COLUMN livery"))
        await db.init_db()
        await db.init_db()
        async with self.engine.connect() as conn:
            found = (await conn.execute(text("SELECT table_name FROM information_schema.columns WHERE column_name = 'livery'"))).scalars().all()
        self.assertEqual(set(found), set(tables))

    async def test_a_solo_livery_goes_into_the_entry_list_and_results_come_from_acsm(self):
        race = await self.make_ac(await self.create_race(crew_max=None))
        first, second, third = self.pilots[:3]
        for user, livery in ((first, " 00_My  Skin "), (second, "")):
            await self.call(races.register_for_race, race_id=race.id, payload=RaceRegisterRequest(car_model="ks_bmw", pilot_number=500 + user.id, livery=livery), user=user)
        # Staff do not name a livery for a pilot.
        shown = await self.call(races.force_register_pilot_for_race, race_id=race.id, user_id=third.id, payload=RaceRegisterRequest(car_model="ks_audi", livery="x"), _=self.admin)
        self.assertEqual([item["livery"] for item in shown.registered_pilots], ["00_My  Skin", None, None])
        exported = await self.entry_list(race)
        self.assertEqual([line for line in exported.splitlines() if line.startswith("SKIN=")], ["SKIN=00_My  Skin", "SKIN=", "SKIN="])

        laps = [{"CarId": index, "DriverGuid": user.steam_id, "LapTime": 90_000 + index * 1000, "Sectors": [30_000, 30_000, 30_000 + index * 1000], "Cuts": 0} for index, user in enumerate((first, second)) for _ in range(5)]
        session_file = {"Type": "RACE", "TrackName": "monza", "Cars": [{"CarId": 0, "Model": "mod_a", "Driver": {}}, {"CarId": 1, "Model": "mod_a", "Driver": {}}], "Laps": laps, "Result": []}
        for _ in range(2):  # A second upload replaces the first.
            finished = await self.call(races.upload_acsm_results, race_id=race.id, payload=AcsmResultsUpload(race_results=session_file), user=self.moder)
        rows = finished.results["rows"]
        self.assertEqual([(row["position"], row["user_id"], row["race_number"], row["car_model"]) for row in rows], [(1, first.id, 500 + first.id, "ks_bmw"), (2, second.id, 500 + second.id, "ks_bmw")])
        async with self.Session() as session:
            self.assertEqual((await session.get(User, first.id)).game_ratings["AC"]["race_count"], 1)

    async def test_a_livery_is_kept_for_assetto_corsa_only(self):
        race = await self.create_race(crew_max=None)
        shown = await self.call(races.register_for_race, race_id=race.id, payload=RaceRegisterRequest(car_model=CAR, pilot_number=5, livery="skin"), user=self.pilots[0])
        self.assertIsNone(shown.registered_pilots[0]["livery"])
        with self.assertRaises(ValidationError):
            RaceRegisterRequest(car_model=CAR, pilot_number=5, livery="skins/one")

    async def test_a_team_race_exports_its_livery_and_takes_acsm_results(self):
        race = await self.make_ac(await self.create_race(crew_max=None, team=True))
        owner, mate = self.pilots[:2]
        async with self.Session() as session:
            team = Team(name="Alpha", abbreviation="ALP", description="", owner_id=owner.id)
            session.add(team)
            await session.flush()
            for user in (owner, mate):
                (await session.get(User, user.id)).team_id = team.id
            await session.commit()
        async with self.Session() as session:
            owner = await session.get(User, owner.id)

        def entry(livery):
            return TeamRaceRegisterRequest(car_model="ks_bmw", race_number=44, livery=livery, drivers=[{"user_id": owner.id}, {"user_id": mate.id}])

        await self.call(races.register_team_for_race, race_id=race.id, payload=entry("first"), user=owner)
        shown = await self.call(races.register_team_for_race, race_id=race.id, payload=entry("team_skin"), user=owner)
        self.assertEqual(shown.team_registrations[0]["livery"], "team_skin")
        self.assertIn("SKIN=team_skin\n", await self.entry_list(race))
        laps = [{"CarId": 0, "DriverGuid": guid, "LapTime": 90_000, "Sectors": [30_000] * 3, "Cuts": 0} for guid in [owner.steam_id] * 2 + [mate.steam_id] * 3]
        session_file = {"Type": "RACE", "TrackName": "monza", "Cars": [{"CarId": 0, "Model": "ks_bmw", "Driver": {}}], "Laps": laps, "Result": []}
        finished = await self.call(races.upload_acsm_results, race_id=race.id, payload=AcsmResultsUpload(race_results=session_file), user=self.moder)
        [row] = finished.results["rows"]
        self.assertEqual((row["team_name"], row["race_number"], row["user_id"], row["lap_count"]), ("Alpha", 44, mate.id, 5))

    async def test_a_crew_livery_can_be_changed_and_goes_with_the_car(self):
        race = await self.make_ac(await self.create_race(crew_max=2))
        creator = self.pilots[0]
        await self.call(crews.register_race_crew, race_id=race.id, payload=CrewCreate(name="Alpha", car_model="ks_bmw", race_number=9, livery="one"), user=creator)
        crew = await self.crew_of(creator)
        await self.call(crews.approve_crew, crew_id=crew.id, staff=self.moder)
        self.assertIn("SKIN=one\n", await self.entry_list(race))
        listing = await self.call(crews.update_crew, crew_id=crew.id, payload=CrewUpdate(livery="two"), user=creator)
        self.assertEqual((listing["crews"][0]["livery"], listing["crews"][0]["status"]), ("two", TeamApplicationStatus.approved))
        await self.call(crews.staff_update_crew, crew_id=crew.id, payload=CrewUpdate(name="Beta"), staff=self.moder)
        self.assertEqual((await self.crew_of(creator)).livery, "two")
        await self.call(crews.staff_update_crew, crew_id=crew.id, payload=CrewUpdate(car_model="ks_audi"), staff=self.moder)
        self.assertIsNone((await self.crew_of(creator)).livery)

    async def test_a_championship_livery_reaches_its_stages(self):
        pilot = self.pilots[0]
        async with self.Session() as session:
            championship = Championship(
                name="AC Cup", description="", game="AC", classes=[], is_published=True, car_change_allowed=True, creator_id=self.admin.id,
                registration_start=now() - timedelta(days=1), registration_end=now() + timedelta(days=1),
                championship_start=now() + timedelta(days=2), championship_end=now() + timedelta(days=9),
            )
            session.add(championship)
            await session.commit()
        stage = await self.make_ac(await self.create_race(crew_max=None))
        async with self.Session() as session:
            stored = await session.get(Race, stage.id)
            stored.championship_id, stored.championship_round = championship.id, 1
            await session.commit()
        with mock.patch.object(championships, "cars_for_championship", return_value=["ks_bmw", "ks_audi"]):
            shown = await self.call(championships.apply_to_championship, championship_id=championship.id, payload=ChampionshipApplyRequest(pilot_number=12, car_model="ks_bmw", livery="cup"), user=pilot)
            [mine] = shown["registrations"]
            self.assertEqual(ChampionshipRegistrationRead.model_validate(mine).livery, "cup")
            await self.call(championships.moderate_championship_registration, championship_id=championship.id, registration_id=mine["id"], payload=ChampionshipRegistrationModeration(status="approved", car_model="ks_bmw"), user=self.moder)
            self.assertIn("SKIN=cup\n", await self.entry_list(stage))
            change = lambda **data: self.call(championships.update_my_championship_car, championship_id=championship.id, payload=ChampionshipCarUpdate(**data), user=pilot)
            await change(car_model="ks_audi", livery="audi_skin")
            self.assertIn("SKIN=audi_skin\n", await self.entry_list(stage))
            await self.call(championships.update_championship_participant_car, championship_id=championship.id, user_id=pilot.id, payload=ChampionshipCarUpdate(car_model="ks_bmw"), user=self.moder)
            self.assertIn("SKIN=\n", await self.entry_list(stage))

    async def test_team_races_work_as_before_and_registrations_do_not_mix(self):
        crew_race = await self.create_race(crew_max=2)
        team_race = await self.create_race(crew_max=None, team=True)
        owner, member = self.pilots[0], self.pilots[1]
        async with self.Session() as session:
            team = Team(name="Old Team", abbreviation="OLD", owner_id=owner.id)
            session.add(team)
            await session.flush()
            for user in (owner, member):
                (await session.get(User, user.id)).team_id = team.id
            await session.commit()
            owner = await session.get(User, owner.id)
        payload = TeamRaceRegisterRequest(car_model=CAR, race_number=7, drivers=[{"user_id": owner.id}, {"user_id": member.id}])
        result = await self.call(races.register_team_for_race, race_id=team_race.id, payload=payload, user=owner)
        self.assertEqual([item["race_number"] for item in result.team_registrations], [7])
        # Crew registration is only for crew races; pilot and team registration not for crew races.
        await self.rejects(400, crews.register_race_crew, race_id=team_race.id, user=owner, payload=CrewCreate(name="X", car_model=CAR, race_number=8))
        await self.rejects(400, races.register_team_for_race, race_id=crew_race.id, payload=payload, user=owner)
        await self.rejects(400, races.register_for_race, race_id=crew_race.id, payload=RaceRegisterRequest(car_model=CAR, pilot_number=9), user=owner)
        with self.assertRaises(ValidationError):
            RaceCreate(
                name="Both", description="", server_link="", registration_start=now(), datetime_end=now(), datetime_start=now(),
                max_pilots=2, car_class="GT3", track="Monza", is_team_event=True, is_crew_event=True, crew_max_pilots=2,
            )
