"""Shared base of the iRacing tests: a scratch PostgreSQL database per test, as
in test_crews_flow, and the endpoints called directly, one session per request."""

import unittest
import uuid
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest import mock

from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app import db
from app.models import Race, RaceStatus, Role, User, UserStatus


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
