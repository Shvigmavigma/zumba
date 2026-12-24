"""Several classes in one iRacing race: places, gaps, ratings and medals of each."""

import unittest

from app.routers import hall_of_fame, users
from app.services import recalculate_results
from tests.iracing_base import IracingImportTest
from tests.iracing_files import event, row


# The classes are mixed on the road; class 3 has one car.
RACE = event(
    row(1, 20, class_id=1),
    row(2, 19, class_id=1),
    row(4, 18, class_id=2),
    row(5, 18, interval=30_000, class_id=2),
    row(3, 17, class_id=1),
    row(6, 17, class_id=2),
    row(7, 10, class_id=3),
)


class IracingMulticlassTest(IracingImportTest):
    async def test_every_class_is_its_own_race(self):
        race = await self.create_race()
        await self.enter(race, *self.pilots)
        for index, rating in enumerate((1200, 1100, 1000, 1500, 900, 800, 1000)):
            await self.set_user(self.pilots[index], game_ratings={"iRacing": {"rating": rating, "race_count": 5}})
        preview = await self.preview(race, RACE)
        self.assertEqual([(item["class_id"], item["cars"]) for item in preview["classes"]], [(1, 3), (2, 3), (3, 1)])
        results = await self.apply(race, RACE)
        self.assertEqual(
            self.table(results, "class_id", "position", "overall_position", "laps_down"),
            [(0, 1, 1, 1, 0), (1, 1, 2, 2, 1), (2, 1, 3, 5, 3), (3, 2, 1, 3, 0), (4, 2, 2, 4, 0), (5, 2, 3, 6, 1), (6, 3, 1, 7, 0), (7, None, None, None, None)],
        )
        self.assertEqual(results["rows"][4]["gap_ms"], 3000)
        self.assertEqual([item["class_name"] for item in results["classes"]], ["Class 1", "Class 2", "Class 3"])
        rating = results["rating"]
        self.assertIsNone(rating["sof"])
        self.assertEqual([(item["class_id"], item["participants"]) for item in rating["classes"]], [(1, 3), (2, 3)])
        self.assertEqual([(self.index(change["user_id"]), change["position"]) for change in rating["changes"]], [(0, 1), (1, 2), (2, 3), (3, 1), (4, 2), (5, 3)])
        ratings = await self.ratings()
        # Alone in the class: no rating, but the race counts for SR.
        self.assertNotIn("rating_new", results["rows"][6])
        self.assertGreater(ratings[6][2], ratings[7][2])

        await self.recalculate()
        self.assertEqual((await self.results(race))["rows"][0]["position"], 1)
        recalculated = await self.ratings()
        self.assertEqual(await self.apply(race, RACE), await self.results(race))
        self.assertEqual(await self.ratings(), recalculated)

        # A penalty moves the pilot within the class only.
        await self.penalize(race, self.pilots[3], 5)
        self.assertEqual([index for index, in self.table(await self.results(race))], [0, 1, 2, 4, 3, 5, 6, 7])

        # Each class has its winner in the hall of fame and in the profiles.
        hall_of_fame._hall_of_fame_cache = None
        self.addCleanup(setattr, hall_of_fame, "_hall_of_fame_cache", None)
        hall = await self.call(hall_of_fame.hall_of_fame)
        self.assertEqual({self.index(pilot.id) for pilot in hall.pilots if pilot.gold}, {0, 4, 6})
        analytics = await self.call(users.get_user_analytics, user_id=self.pilots[6].id)
        self.assertEqual([(item["position"], item["class_name"], item["is_multiclass"]) for item in analytics["recent_results"]], [(1, "Class 3", True)])

    async def test_one_class_is_not_multiclass_in_the_profile(self):
        race = await self.create_race()
        await self.enter(race, *self.pilots[:2])
        await self.apply(race, event(row(1, 20), row(2, 19)))
        analytics = await self.call(users.get_user_analytics, user_id=self.pilots[0].id)
        self.assertEqual([(item["class_name"], item["is_multiclass"]) for item in analytics["recent_results"]], [("Class 1", False)])

    async def test_disqualified_driver_gets_no_medal(self):
        race = await self.create_race()
        await self.enter(race, *self.pilots[:3])
        await self.apply(race, event(row(1, 20), row(2, 5, reason="Disqualified"), row(3, 5, reason="Disqualified", class_id=2)))
        hall_of_fame._hall_of_fame_cache = None
        self.addCleanup(setattr, hall_of_fame, "_hall_of_fame_cache", None)
        hall = await self.call(hall_of_fame.hall_of_fame)
        self.assertEqual({self.index(pilot.id) for pilot in hall.pilots if pilot.podiums}, {0})


class OtherGamesTest(unittest.TestCase):
    def test_disqualified_and_classes_of_other_games_stay_as_they_were(self):
        rows = [
            {"source": "acsm", "user_id": 1, "finish_ms": 1000, "lap_count": 5, "class_id": 1},
            {"source": "acsm", "user_id": 2, "finish_ms": 1500, "lap_count": 5, "class_id": 2},
            {"source": "acsm", "user_id": 3, "finish_ms": None, "lap_count": 9, "disqualified": True},
        ]
        result = recalculate_results({"format": "acsm", "rows": rows}, [])["rows"]
        self.assertEqual([(item["user_id"], item["position"], item.get("gap_ms")) for item in result], [(1, 1, 0), (2, 2, 500), (3, 3, None)])
        self.assertNotIn("class_position", result[0])
