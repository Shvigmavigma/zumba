"""iRating and licence of the imported races in the pilot's profile."""

from datetime import timedelta

from app.routers import users
from app.schemas import ProfileAnalyticsRead
from tests.iracing_base import IracingImportTest, now
from tests.iracing_files import event, rated, row, team


class IracingProfileTest(IracingImportTest):
    async def profile(self, index: int) -> dict | None:
        analytics = await self.call(users.get_user_analytics, user_id=self.pilots[index].id)
        return ProfileAnalyticsRead.model_validate(analytics).model_dump()["iracing"]

    async def race(self, days: int, *rows: dict, links: dict | None = None, category: str = "Sports_Car", entered: int = 2):
        race = await self.create_race(name=f"Race {days}", datetime_start=now() + timedelta(days=days))
        await self.enter(race, *self.pilots[:entered])
        await self.apply(race, event(*rows, category=category), links)
        return race

    async def test_latest_values_and_history(self):
        self.assertIsNone(await self.profile(0))
        await self.race(1, row(1, 5), row(2, 5))
        self.assertIsNone(await self.profile(0))

        # Loaded out of order: the race's date decides.
        last = await self.race(5, rated(row(1, 5), -1, 17, 341), rated(row(2, 5), 900), category="Formula_Car")
        second = await self.race(3, rated(row(1, 5), 1600, 16, 250), row(2, 5))
        first = await self.race(2, rated(row(1, 5), 1500, 16, 200), row(2, 5))
        profile = await self.profile(0)
        self.assertEqual([(item["race_id"], item["race_name"], item["irating"], item["license_category"]) for item in profile.pop("history")], [(first.id, "Race 2", 1500, "Sports Car"), (second.id, "Race 3", 1600, "Sports Car")])
        self.assertEqual(profile, {"irating": None, "license_class": "A", "safety_rating": 3.41, "license_category": "Formula Car", "recorded_at": last.datetime_start})
        self.assertEqual((await self.profile(1))["license_class"], None)

        # A penalty and a full recalculation keep the values.
        await self.penalize(last, self.pilots[0], 5)
        await self.recalculate()
        self.assertEqual((await self.profile(0))["license_class"], "A")

    async def test_only_the_last_thirty(self):
        race = await self.race(0, rated(row(1, 5), 1000), row(2, 5))
        results = await self.results(race)
        for day in range(1, 32):
            rows = [{**item, "iracing": {**item["iracing"], "irating": 1000 + day}} if "iracing" in item else item for item in results["rows"]]
            await self.create_race(datetime_start=now() + timedelta(days=day), status="finished", results={**results, "rows": rows})
        self.assertEqual([item["irating"] for item in (await self.profile(0))["history"]], list(range(1002, 1032)))

    async def test_uncounted_and_foreign_values_are_not_shown(self):
        links = {"pilots": [{"cust_id": 777, "user_id": self.pilots[1].id, "race_only": True}]}
        race = await self.race(1, rated(row(1, 0), 1500), rated(row(777, 5), 2000), rated(row(3, 5), 2500), rated(row(888, 5), 3000), links=links)
        # No laps, another ID, not entered; the stranger's values are not even kept.
        for index in range(3):
            self.assertIsNone(await self.profile(index))
        kept = {self.index(item["user_id"]) for item in (await self.results(race))["rows"] if "iracing" in item}
        self.assertEqual(kept, {0, 2})

    async def test_each_driver_of_a_crew_has_their_own(self):
        race = await self.create_race(is_crew_event=True, crew_max_pilots=4)
        await self.create_crew(race, "Red", *self.pilots[:3])
        await self.apply(race, event(team(-1, rated(row(1, 5), 1500, 16, 200), rated(row(2, 4), 1700, 18, 300), rated(row(3, 0), 1900))))
        self.assertEqual([(item["irating"], item["license_class"]) for item in (await self.profile(0), await self.profile(1))], [(1500, "B"), (1700, "A")])
        self.assertIsNone(await self.profile(2))
