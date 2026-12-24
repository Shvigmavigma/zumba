"""Ratings set by hand in the admin panel must outlive a full recalculation.

Runs against a real PostgreSQL scratch database, like test_crews_flow (skipped
when PostgreSQL is not reachable).
"""

import unittest
import uuid
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest import mock

from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app import db
from app.models import Penalty, PenaltyStatus, PenaltyType, Race, RaceStatus, Role, User, UserStatus
from app.routers import users
from app.schemas import UserAdminUpdate
from app.services import recalculate_all_ratings


PILOTS = 8


class ManualRatingsFlowTest(unittest.IsolatedAsyncioTestCase):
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

        async def drop_database():
            async with admin_engine.connect() as conn:
                await conn.execute(text(f'DROP DATABASE IF EXISTS "{database_name}" WITH (FORCE)'))

        self.addAsyncCleanup(drop_database)
        self.engine = create_async_engine(url.set(database=database_name), poolclass=NullPool)
        self.addAsyncCleanup(self.engine.dispose)
        patcher = mock.patch.object(db, "engine", self.engine)
        patcher.start()
        self.addCleanup(patcher.stop)
        await db.init_db()
        self.Session = async_sessionmaker(self.engine, class_=AsyncSession, expire_on_commit=False)
        self.now = datetime.now(timezone.utc)
        async with self.Session() as session:
            self.admin = self.make_user(0, Role.admin)
            # The system administrator may edit every field of an account.
            self.admin.login = db.settings.admin_login
            pilots = [self.make_user(index, Role.pilot) for index in range(1, PILOTS + 1)]
            session.add_all([self.admin, *pilots])
            await session.commit()
            self.pilot_ids = [pilot.id for pilot in pilots]
        self.pilot_id = self.pilot_ids[-1]
        for day in range(10, 0, -1):
            await self.add_race(self.now - timedelta(days=day), shift=day)
        await self.recalculate()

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

    async def add_race(self, start: datetime, shift: int = 0) -> int:
        order = self.pilot_ids[shift % PILOTS:] + self.pilot_ids[: shift % PILOTS]
        async with self.Session() as session:
            race = Race(
                name="Sprint",
                description="",
                server_link="",
                datetime_start=start,
                datetime_end=start + timedelta(hours=1),
                max_pilots=30,
                car_class="GT3",
                track="Monza",
                game="ACC",
                is_official=True,
                is_passed=True,
                status=RaceStatus.finished,
                creator_id=self.admin.id,
                results={"rows": [{"user_id": user_id, "finish_ms": 3_600_000 + place * 1000, "lap_count": 30} for place, user_id in enumerate(order)]},
            )
            session.add(race)
            await session.commit()
            return race.id

    async def recalculate(self) -> None:
        async with self.Session() as session:
            await recalculate_all_ratings(session)
            await session.commit()

    async def patch(self, user_id: int | None = None, **fields):
        function = getattr(users.update_user_profile, "__wrapped__", users.update_user_profile)
        async with self.Session() as session:
            return await function(
                user_id=user_id or self.pilot_id,
                request=SimpleNamespace(),
                payload=UserAdminUpdate(**fields),
                admin=self.admin,
                session=session,
            )

    async def load(self, user_id: int | None = None) -> User:
        async with self.Session() as session:
            return await session.get(User, user_id or self.pilot_id)

    async def state(self, user_id: int | None = None) -> tuple[int, float]:
        user = await self.load(user_id)
        return user.game_ratings["ACC"]["rating"], float(user.sr)

    async def test_values_set_by_hand_survive_every_recalculation(self):
        others = {user_id: await self.state(user_id) for user_id in self.pilot_ids[:-1]}
        await self.patch(game_ratings={"ACC": 2000}, sr=25)
        self.assertEqual(await self.state(), (2000, 25.0))
        for _ in range(2):
            await self.recalculate()
            self.assertEqual(await self.state(), (2000, 25.0))
        self.assertEqual(float((await self.load()).rating), 2000)
        self.assertEqual({user_id: await self.state(user_id) for user_id in others}, others)

    async def test_values_can_be_lowered_and_set_again(self):
        await self.patch(game_ratings={"ACC": 2000}, sr=25)
        await self.patch(game_ratings={"ACC": 700}, sr=1.5)
        await self.recalculate()
        self.assertEqual(await self.state(), (700, 1.5))

    async def test_later_races_count_from_the_value_set_by_hand(self):
        await self.patch(game_ratings={"ACC": 2000}, sr=25)
        race_id = await self.add_race(self.now + timedelta(days=1))
        await self.recalculate()
        async with self.Session() as session:
            race = await session.get(Race, race_id)
            row = next(row for row in race.results["rows"] if row["user_id"] == self.pilot_id)
        self.assertEqual(row["rating_old"], 2000)
        self.assertEqual(await self.state(), (row["rating_new"], 25.3))

    async def test_results_uploaded_later_for_an_earlier_race_still_count(self):
        before, _ = await self.state()
        await self.patch(game_ratings={"ACC": before + 500}, sr=20)
        await self.add_race(self.now - timedelta(hours=1))
        await self.recalculate()
        rating, sr = await self.state()
        self.assertEqual(sr, 20.3)
        self.assertNotEqual(rating, before + 500)
        self.assertLess(abs(rating - before - 500), 250)

    async def test_a_race_closed_before_its_start_counts_as_already_run(self):
        await self.add_race(self.now + timedelta(days=5))
        await self.recalculate()
        await self.patch(game_ratings={"ACC": 2000}, sr=25)
        await self.recalculate()
        self.assertEqual(await self.state(), (2000, 25.0))

    async def test_a_cancelled_penalty_gives_back_only_its_own_sr(self):
        async with self.Session() as session:
            race_id = await self.add_race(self.now - timedelta(hours=2))
            penalty = Penalty(
                race_id=race_id, target_id=self.pilot_id, issuer_id=self.admin.id, penalty_type=PenaltyType.sr,
                penalty_value=2, sr_penalty_value=2, description="Contact", status=PenaltyStatus.active, is_applied=False,
            )
            session.add(penalty)
            await session.commit()
            await self.recalculate()
            await self.patch(sr=15)
            penalty.status = PenaltyStatus.canceled
            await session.commit()
        await self.recalculate()
        self.assertEqual((await self.state())[1], 17.0)

    async def test_a_value_the_replay_does_not_know_is_replaced_exactly(self):
        # Left over from before manual values were dated: shown, but not replayed.
        async with self.Session() as session:
            user = await session.get(User, self.pilot_id)
            user.sr = 28
            user.game_ratings = {**user.game_ratings, "ACC": {**user.game_ratings["ACC"], "rating": 1900}}
            await session.commit()
        await self.patch(game_ratings={"ACC": 2000}, sr=25)
        await self.recalculate()
        self.assertEqual(await self.state(), (2000, 25.0))

    async def test_a_pilot_excluded_from_rer_keeps_the_value_without_piling_up(self):
        await self.patch(exclude_from_rer=True)
        await self.patch(game_ratings={"ACC": 2000}, sr=25)
        for _ in range(2):
            await self.recalculate()
            self.assertEqual(await self.state(), (2000, 25.0))

    async def test_rating_set_while_returning_a_pilot_to_rer(self):
        await self.patch(exclude_from_rer=True)
        await self.add_race(self.now - timedelta(hours=1))
        await self.recalculate()
        count = (await self.load()).game_ratings["ACC"]["race_count"]
        # The form always sends the counts it shows; they must not undo the recount.
        await self.patch(exclude_from_rer=False, game_ratings={"ACC": 2000}, rating_race_count=count, game_rating_race_counts={"ACC": count})
        user = await self.load()
        self.assertEqual(user.game_ratings["ACC"], {"rating": 2000, "race_count": 11})
        await self.recalculate()
        self.assertEqual((await self.state())[0], 2000)

    async def test_an_edit_with_unchanged_ratings_records_nothing(self):
        user = await self.load()
        await self.patch(
            nickname="Renamed",
            sr=float(user.sr),
            rating=int(user.rating),
            game_ratings={game: item["rating"] for game, item in user.game_ratings.items()},
        )
        changed = await self.load()
        self.assertEqual((changed.nickname, changed.manual_adjustments), ("Renamed", []))

    async def test_an_older_database_gets_the_column(self):
        async with self.engine.begin() as conn:
            await conn.execute(text("ALTER TABLE users DROP COLUMN manual_adjustments"))
        await db.init_db()
        await self.patch(sr=25)
        await self.recalculate()
        self.assertEqual((await self.state())[1], 25.0)


if __name__ == "__main__":
    unittest.main()
