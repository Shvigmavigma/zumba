"""Shared base of the iRacing tests: a scratch PostgreSQL database per test, as
in test_crews_flow, and the endpoints called directly, one session per request."""

import io
import json
import unittest
import uuid
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest import mock

from fastapi import HTTPException, UploadFile
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app import db
from app.models import Crew, CrewMember, CrewMemberStatus, Penalty, Race, RaceRegistration, RaceStatus, Role, TeamApplicationStatus, User, UserStatus
from app.routers import iracing, penalties
from app.schemas import PenaltyCreate
from app.services import recalculate_all_ratings, user_game_rating_state
from tests.iracing_files import dump


def now() -> datetime:
    return datetime.now(timezone.utc)


class IracingDbTest(unittest.IsolatedAsyncioTestCase):
    PILOTS = 8

    async def asyncSetUp(self):
        url = make_url(db.settings.database_url)
        name = f"bmrl_test_{uuid.uuid4().hex[:12]}"
        admin_engine = create_async_engine(url, isolation_level="AUTOCOMMIT", poolclass=NullPool)
        self.addAsyncCleanup(admin_engine.dispose)
        try:
            async with admin_engine.connect() as conn:
                await conn.execute(text(f'CREATE DATABASE "{name}"'))
        except OSError as error:
            self.skipTest(f"PostgreSQL is not reachable: {error}")

        async def drop_database():
            async with admin_engine.connect() as conn:
                await conn.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))

        self.addAsyncCleanup(drop_database)
        self.engine = create_async_engine(url.set(database=name), poolclass=NullPool)
        self.addAsyncCleanup(self.engine.dispose)
        patcher = mock.patch.object(db, "engine", self.engine)
        patcher.start()
        self.addCleanup(patcher.stop)
        await db.init_db()
        self.Session = async_sessionmaker(self.engine, class_=AsyncSession, expire_on_commit=False)
        self.admin = self.make_user(0, Role.admin)
        self.moder = self.make_user(1, Role.moder)
        self.pilots = [self.make_user(index, Role.pilot) for index in range(2, 2 + self.PILOTS)]
        async with self.Session() as session:
            session.add_all([self.admin, self.moder, *self.pilots])
            await session.commit()

    def make_user(self, index: int, role: Role) -> User:
        return User(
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

    async def call(self, function, **kwargs):
        # The rate limiter wraps the handlers; call the functions under it. A
        # user loaded by another request is loaded again, as the token does.
        function = getattr(function, "__wrapped__", function)
        async with self.Session() as session:
            kwargs = {key: await session.get(User, value.id) if isinstance(value, User) else value for key, value in kwargs.items()}
            return await function(request=SimpleNamespace(), session=session, **kwargs)

    async def rejects(self, status_code: int, code: str | None, function, **kwargs) -> dict:
        with self.assertRaises(HTTPException) as caught:
            await self.call(function, **kwargs)
        error = caught.exception
        self.assertEqual((error.status_code, getattr(error, "code", None)), (status_code, code), error.detail)
        return getattr(error, "params", {})

    async def user(self, user: User) -> User:
        async with self.Session() as session:
            return await session.get(User, user.id)

    async def set_user(self, user: User, **values) -> None:
        async with self.Session() as session:
            row = await session.get(User, user.id)
            for field, value in values.items():
                setattr(row, field, value)
            await session.commit()

    async def create_race(self, **values) -> Race:
        race = Race(
            **{
                "name": "iRacing race",
                "description": "",
                "server_link": "",
                "registration_start": now() - timedelta(hours=1),
                "datetime_end": now() + timedelta(days=1),
                "datetime_start": now() + timedelta(days=2),
                "max_pilots": 60,
                "car_class": "GT3",
                "track": "Sebring",
                "game": "iRacing",
                "status": RaceStatus.registration_open,
                "is_official": True,
                "creator_id": self.moder.id,
                **values,
            }
        )
        async with self.Session() as session:
            session.add(race)
            await session.commit()
        return race


def without_profile(results: dict | None) -> dict | None:
    """Rows and drivers also carry the pilot's rating and SR as they were at the upload, for show, in every game."""

    def clean(item: dict) -> dict:
        item = {key: value for key, value in item.items() if key not in ("rating", "game_ratings", "sr")}
        return {**item, "drivers": [clean(driver) for driver in item["drivers"]]} if "drivers" in item else item

    return results and {**results, "rows": [clean(row) for row in results["rows"]]}


class IracingImportTest(IracingDbTest):
    """Pilots with the iRacing IDs 1, 2, 3... and shortcuts for the import and the ratings."""

    async def asyncSetUp(self):
        await super().asyncSetUp()
        for index, pilot in enumerate(self.pilots, start=1):
            await self.set_user(pilot, iracing_id=str(index))

    async def enter(self, race: Race, *pilots: User) -> None:
        async with self.Session() as session:
            session.add_all(RaceRegistration(race_id=race.id, user_id=pilot.id, car_model="Entered car", pilot_number=100 + self.index(pilot.id)) for pilot in pilots)
            await session.commit()

    async def create_crew(self, race: Race, name: str, *pilots: User, invited: tuple = ()) -> Crew:
        async with self.Session() as session:
            crew = Crew(race_id=race.id, creator_id=pilots[0].id, name=name, name_key=name.lower(), status=TeamApplicationStatus.approved, ever_approved=True)
            session.add(crew)
            await session.flush()
            for pilot, status in [*((pilot, CrewMemberStatus.accepted) for pilot in pilots), *((pilot, CrewMemberStatus.invited) for pilot in invited)]:
                session.add(CrewMember(crew_id=crew.id, race_id=race.id, user_id=pilot.id, status=status))
            await session.commit()
        return crew

    def upload(self, payload, links) -> dict:
        content = payload if isinstance(payload, bytes) else dump(payload)
        return {"file": UploadFile(io.BytesIO(content)), "links": json.dumps(links) if links is not None else None, "user": self.moder}

    async def preview(self, race: Race, payload, links: dict | None = None) -> dict:
        return await self.call(iracing.preview_iracing_results, race_id=race.id, **self.upload(payload, links))

    async def apply(self, race: Race, payload, links: dict | None = None) -> dict:
        return without_profile((await self.call(iracing.upload_iracing_results, race_id=race.id, **self.upload(payload, links))).results)

    async def rejects_file(self, status_code: int, code: str, race: Race, payload, links: dict | None = None) -> dict:
        """Refused by the preview and by the import alike."""
        params = await self.rejects(status_code, code, iracing.preview_iracing_results, race_id=race.id, **self.upload(payload, links))
        self.assertEqual(await self.rejects(status_code, code, iracing.upload_iracing_results, race_id=race.id, **self.upload(payload, links)), params)
        return params

    async def results(self, race: Race) -> dict:
        async with self.Session() as session:
            return without_profile((await session.get(Race, race.id)).results)

    async def ratings(self) -> dict[int, tuple]:
        """Index of the pilot -> (rating in iRacing, races, SR)."""
        async with self.Session() as session:
            users = [await session.get(User, pilot.id) for pilot in self.pilots]
            return {index: (*user_game_rating_state(user, "iRacing"), user.sr) for index, user in enumerate(users)}

    async def recalculate(self) -> None:
        async with self.Session() as session:
            await recalculate_all_ratings(session)
            await session.commit()

    async def penalize(self, race: Race, pilot: User, seconds: float) -> Penalty:
        payload = PenaltyCreate(race_id=race.id, target_id=pilot.id, penalty_type="time", penalty_value=seconds * 1000, description="Cut track")
        return await self.call(penalties.create_penalty, payload=payload, issuer=self.admin)

    def index(self, user_id: int | None) -> int | None:
        return next((index for index, pilot in enumerate(self.pilots) if pilot.id == user_id), None)

    def table(self, results: dict, *keys: str) -> list[tuple]:
        """(index of the pilot, *keys) of each solo row."""
        return [(self.index(row.get("user_id")), *(row.get(key) for key in keys)) for row in results["rows"]]
