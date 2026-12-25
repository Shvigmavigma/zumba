"""iRacing files of crew races: cars matched to crews, and the drivers' ratings."""

from app.models import Race
from app.routers import iracing, races
from app.schemas import RaceRead
from tests.iracing_base import IracingImportTest
from tests.iracing_files import event, row, team, team_event


class IracingCrewImportTest(IracingImportTest):
    async def crew_race(self) -> Race:
        return await self.create_race(is_crew_event=True, crew_max_pilots=4)

    def drivers(self, car: dict) -> list[tuple]:
        return [(self.index(driver["user_id"]), driver["laps"], driver.get("unrated_reason"), driver.get("status")) for driver in car["drivers"]]

    async def test_cars_become_crews(self):
        race = await self.crew_race()
        red = await self.create_crew(race, "Red", *self.pilots[:3])
        blue = await self.create_crew(race, "Blue", *self.pilots[3:5], invited=(self.pilots[6],))
        absent = await self.create_crew(race, "Absent", self.pilots[7])
        payload = event(
            team(-1, row(1, 30, best=880_000), row(2, 10)),
            # A guest with an account who is not in the crew, one invited only, and one without an account.
            team(-2, row(4, 20, interval=50_000), row(5, 5), row(6, 5), row(7, 5), row(90, 5, name="Guest")),
            team(-3, row(91, 39)),
        )
        preview = await self.preview(race, payload)
        self.assertEqual([(car["crew"] and car["crew"]["name"], car["crew_match"], car["unrated_reason"]) for car in preview["rows"]], [("Red", "auto", None), ("Blue", "auto", None), (None, None, "no_crew")])
        self.assertEqual([(item["crew_id"], item["name"]) for item in preview["missing"]], [(absent.id, "Absent")])
        self.assertEqual({item["crew_id"] for item in preview["crew_candidates"]}, {red.id, blue.id, absent.id})

        results = await self.apply(race, payload)
        first, second, stranger, missing = results["rows"]
        self.assertEqual(results["format"], "iracing_crew")
        self.assertEqual([(car["crew_name"], car["position"], car.get("unrated_reason"), car.get("status")) for car in results["rows"]], [("Red", 1, None, None), ("Blue", 2, None, None), (None, 3, "no_crew", None), ("Absent", None, None, "missing")])
        self.assertEqual((stranger["driver_name"], stranger["crew_id"]), ("Team -3", None))
        self.assertEqual(self.drivers(first), [(0, 30, None, None), (1, 10, None, None), (2, 0, None, "missing")])
        self.assertEqual(self.drivers(second), [(3, 20, None, None), (4, 5, None, None), (5, 5, "not_registered", None), (6, 5, "not_registered", None), (None, 5, "not_linked", None)])
        self.assertEqual(self.drivers(missing), [(7, 0, None, "missing")])
        self.assertEqual([driver["driver_name"] for driver in second["drivers"]][3:], ["Pilot 8", "Guest"])

        # Shares by laps: a fair half is 20 of 40, the second driver did half of that.
        shares = {self.index(change["user_id"]): (change["share"], change["position"]) for change in results["rating"]["changes"]}
        self.assertEqual(shares, {0: (1, 1), 1: (0.5, 1), 3: (1, 2), 4: (0.4, 2)})
        ratings = await self.ratings()
        self.assertEqual([ratings[index][1] for index in range(8)], [1, 1, 0, 1, 1, 0, 0, 0])
        self.assertEqual([index for index in ratings if ratings[index][2] > ratings[7][2]], [0, 1, 3, 4])
        async with self.Session() as session:
            self.assertEqual(races.race_result_user_ids(await session.get(Race, race.id)), {self.pilots[index].id for index in (0, 1, 3, 4)})
        await self.recalculate()
        self.assertEqual((await self.results(race), await self.ratings()), (results, ratings))
        self.assertEqual((await self.apply(race, payload), await self.ratings()), (results, ratings))

        # A penalty to one driver costs the car its time; cancelled, everything returns.
        await self.penalize(race, self.pilots[1], 10)
        self.assertEqual([car["crew_name"] for car in (await self.results(race))["rows"]][:2], ["Blue", "Red"])

    async def test_moderator_fixes_the_match(self):
        race = await self.crew_race()
        red = await self.create_crew(race, "Red", *self.pilots[:2])
        blue = await self.create_crew(race, "Blue", *self.pilots[2:4])
        # Both Red pilots in the first car; one of them mixed with a Blue one in the second.
        payload = event(team(-1, row(1, 20), row(2, 20)), team(-2, row(3, 30, interval=10_000), row(90, 5)), team(-3, row(4, 30)))
        preview = await self.preview(race, payload)
        self.assertEqual([car["crew"] and car["crew"]["id"] for car in preview["rows"]], [red.id, blue.id, None])
        self.assertIn({"code": "crew_in_two_cars", "params": {"crew_id": blue.id, "row_ids": [-2, -3]}}, preview["warnings"])
        mixed = await self.preview(race, event(team(-1, row(1, 20), row(3, 21))))
        self.assertIn({"code": "crew_conflict", "params": {"row_id": -1, "crew_ids": [red.id, blue.id]}}, mixed["warnings"])
        self.assertEqual(mixed["rows"][0]["crew"]["id"], blue.id)

        links = {"crews": [{"row_id": -1, "crew_id": None}, {"row_id": -3, "crew_id": blue.id}]}
        preview = await self.preview(race, payload, links)
        self.assertEqual([(car["crew"] and car["crew"]["id"], car["crew_match"]) for car in preview["rows"]], [(None, "manual"), (None, None), (blue.id, "manual")])
        results = await self.apply(race, payload, links)
        # Red is not in any car now; the pilot of the second car is a guest there.
        self.assertEqual([(car["crew_id"], car.get("status")) for car in results["rows"]], [(None, None), (None, None), (blue.id, None), (red.id, "missing")])
        self.assertEqual(self.drivers(results["rows"][2]), [(3, 30, None, None)])
        self.assertNotIn("rating", results)

        await self.rejects_file(400, "iracing_link_unknown_car", race, payload, {"crews": [{"row_id": -9, "crew_id": red.id}]})
        await self.rejects_file(400, "iracing_link_unknown_crew", race, payload, {"crews": [{"row_id": -1, "crew_id": 999}]})
        self.assertEqual(await self.rejects_file(409, "iracing_crew_twice", race, payload, {"crews": [{"row_id": -1, "crew_id": red.id}, {"row_id": -2, "crew_id": red.id}]}), {"crew_id": red.id})

    async def test_crew_that_did_not_drive_its_car_earns_nothing(self):
        race = await self.crew_race()
        red = await self.create_crew(race, "Red", *self.pilots[:2])
        await self.create_crew(race, "Blue", *self.pilots[2:4])
        await self.create_crew(race, "Green", self.pilots[4])
        # Red is linked by hand to a car of strangers; Blue sat in the car, a guest drove it.
        payload = event(team(-1, row(90, 20)), team(-2, row(3, 0, interval=10_000), row(91, 20), laps=20), team(-3, row(5, 19)))
        results = await self.apply(race, payload, {"crews": [{"row_id": -1, "crew_id": red.id}]})
        self.assertEqual([car["crew_name"] for car in results["rows"]], ["Red", "Blue", "Green"])
        self.assertNotIn("rating", results)
        self.assertEqual([races_run for _, races_run, _ in (await self.ratings()).values()], [0] * 8)
        self.assertEqual({change["user_id"] for change in results["sr_bonus"]["changes"]}, {self.pilots[4].id})

    async def test_steam_id_stays_private_in_a_car_without_a_crew(self):
        race = await self.crew_race()
        payload = event(team(-1, row(1, 20)))
        answer = await self.call(iracing.upload_iracing_results, race_id=race.id, **self.upload(payload, None))
        self.assertIn("steam_id", str(answer.results))
        public = str(RaceRead.model_validate(answer, from_attributes=True).model_dump()["results"])
        self.assertIn("user2", public)
        self.assertNotIn("steam_id", public)

    async def test_new_id_of_a_crew_member_matches_the_car(self):
        race = await self.crew_race()
        red = await self.create_crew(race, "Red", self.pilots[0])
        await self.set_user(self.pilots[0], iracing_id=None)
        payload = event(team(-1, row(70, 20)))
        preview = await self.preview(race, payload)
        self.assertEqual([(self.index(item["user_id"]), item["crew_id"]) for item in preview["pilot_candidates"]], [(0, red.id)])
        results = await self.apply(race, payload, {"pilots": [{"cust_id": 70, "user_id": self.pilots[0].id}]})
        self.assertEqual((results["rows"][0]["crew_id"], (await self.user(self.pilots[0])).iracing_id), (red.id, "70"))

    async def test_file_of_the_other_kind(self):
        solo = await self.create_race()
        await self.enter(solo, *self.pilots[:2])
        shared = event(team(-1, row(1, 20), row(2, 20)), team(-2, row(3, 30, interval=10_000), row(4, 0)))
        self.assertEqual(await self.rejects_file(400, "iracing_team_file_in_solo_race", solo, shared), {"row_ids": [-1]})
        # One driver to a car is a solo race, whoever sat in the pits.
        results = await self.apply(solo, event(team(-1, row(1, 20)), team(-2, row(2, 20, interval=10_000), row(4, 0))))
        self.assertEqual(self.table(results, "position"), [(0, 1), (1, 2)])
        # A file without driver_results in a crew race: every car has its one driver.
        race = await self.crew_race()
        await self.create_crew(race, "Red", self.pilots[0], self.pilots[1])
        await self.create_crew(race, "Blue", self.pilots[2])
        results = await self.apply(race, event(row(1, 20), row(3, 20, interval=10_000)))
        self.assertEqual([car["crew_name"] for car in results["rows"]], ["Red", "Blue"])
        self.assertEqual(len(results["rating"]["changes"]), 2)

    async def test_real_team_race(self):
        """The anonymised export: 59 cars, 73 drivers; three crews of the site among them."""
        payload = team_event()
        race = next(session for session in payload["data"]["session_results"] if session["simsession_type_name"] == "Race")
        cars = {car["finish_position"]: car for car in race["results"]}
        shared = [car for car in cars.values() if sum(driver["laps_complete"] > 0 for driver in car["driver_results"]) > 1 and car["reason_out"] != "Disqualified"][:2]
        disqualified = next(car for car in cars.values() if car["reason_out"] == "Disqualified" and car["laps_complete"] > 0)
        site_race, pilots, crews = await self.crew_race(), iter(self.pilots), []
        for number, car in enumerate([*shared, disqualified]):
            members = [next(pilots) for _ in car["driver_results"][:2]]
            for member, driver in zip(members, car["driver_results"]):
                await self.set_user(member, iracing_id=str(driver["cust_id"]))
            crews.append(await self.create_crew(site_race, f"Crew {number}", *members))
        preview = await self.preview(site_race, payload)
        self.assertEqual((len(preview["rows"]), sum(len(car["drivers"]) for car in preview["rows"]), preview["missing"]), (59, 73, []))
        results, ratings = await self.apply(site_race, payload), await self.ratings()
        self.assertEqual([car["position"] for car in results["rows"]], list(range(1, 60)))
        ours = [car for car in results["rows"] if car["crew_id"] is not None]
        self.assertEqual([car["crew_id"] for car in ours], [crew.id for crew in crews])
        self.assertTrue(ours[-1]["disqualified"])
        rated = {change["crew_id"]: change["position"] for change in results["rating"]["changes"]}
        self.assertEqual(rated, {crew.id: place for place, crew in enumerate(crews, start=1)})
        await self.recalculate()
        self.assertEqual((await self.results(site_race), await self.ratings()), (results, ratings))
        self.assertEqual((await self.apply(site_race, payload), await self.ratings()), (results, ratings))
