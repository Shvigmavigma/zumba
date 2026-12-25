"""Multiclass Assetto Corsa races: the class of a result is the class of its car."""

from datetime import timedelta

from sqlalchemy import text

from app import db
from app.models import AppSetting, Championship, Race, Team, TeamRaceRegistration
from app.race_assets import RACE_ASSETS_KEY
from app.routers import crews, hall_of_fame, penalties, races, users
from app.schemas import AcsmResultsUpload, CrewCreate, ManualCrewResultsUpload, ManualResultsUpload, PenaltyCreate, RaceCreate, RaceManageRead, RaceRead, RaceRegisterRequest, RaceUpdate, ResultsUpload
from app.services import recalculate_all_ratings
from tests.iracing_base import IracingDbTest, now, without_profile

GT3, GT4 = "BMW GT3", "BMW GT4"
CLASSES = [{"name": "GT3", "cars": [GT3, "Audi GT3"]}, {"name": "GT4", "cars": [GT4]}]


class AcMulticlassTest(IracingDbTest):
    async def asyncSetUp(self):
        await super().asyncSetUp()
        assets = {
            "tracks": ["Monza"],
            "classes": [{"name": "GT3", "cars": [GT3]}, {"name": "GT4", "cars": [GT4]}],
            "games": {"AC": {"tracks": ["Monza", "Spa"], "classes": [*CLASSES, {"name": "Mixed", "cars": [GT3, "Lada"]}]}},
            "ac_car_mods": {GT3: {"folder": "mod_gt3"}, GT4: {"folder": "mod_gt4"}},
        }
        async with self.Session() as session:
            await session.merge(AppSetting(key=RACE_ASSETS_KEY, value=assets))
            await session.commit()

    def payload(self, **values) -> dict:
        return {
            "name": "Multiclass", "description": "", "server_link": "", "game": "AC", "track": "Monza", "car_class": "GT3", "max_pilots": 30, "is_official": True,
            "registration_start": now() - timedelta(hours=1), "datetime_end": now() + timedelta(days=1), "datetime_start": now() + timedelta(days=2),
            "car_classes": [{"name": "GT3"}, {"name": "GT4"}], **values,
        }

    async def create(self, **values) -> Race:
        return await self.call(races.create_race, payload=RaceCreate(**self.payload(**values)), user=self.moder)

    async def patch(self, race: Race, **values) -> Race:
        return await self.call(races.update_race, race_id=race.id, payload=RaceUpdate(**values), user=self.moder)

    async def enter(self, race: Race, *cars: str) -> None:
        for index, car in enumerate(cars):
            await self.call(races.register_for_race, race_id=race.id, payload=RaceRegisterRequest(car_model=car, pilot_number=100 + index), user=self.pilots[index])

    def session_file(self, *cars: tuple, kind: str = "RACE", disqualified: tuple = ()) -> dict:
        """(folder, lap time, laps of each driver): the drivers are taken from the pilots in turn."""
        file, pilot = {"Type": kind, "TrackName": "monza", "Cars": [], "Laps": [], "Result": []}, 0
        for car_id, (model, lap_time, *drivers) in enumerate(cars):
            file["Cars"].append({"CarId": car_id, "Model": model, "Driver": {}})
            file["Result"].append({"CarId": car_id, "DriverGuid": "", "Disqualified": car_id in disqualified})
            for laps in drivers:
                file["Laps"] += [{"CarId": car_id, "DriverGuid": self.pilots[pilot].steam_id, "LapTime": lap_time, "Cuts": 0}] * laps
                pilot += 1
        return file

    async def upload(self, race: Race, *cars: tuple, qualification: dict | None = None, **options) -> dict:
        payload = AcsmResultsUpload(race_results=self.session_file(*cars, **options), qualification_results=qualification)
        return (await self.call(races.upload_acsm_results, race_id=race.id, payload=payload, user=self.moder)).results

    def table(self, results: dict, *keys: str) -> list[tuple]:
        return [tuple(row.get(key) for key in keys) for row in results["rows"]]

    async def test_creation_and_changes(self):
        race = await self.create()
        self.assertEqual((race.car_classes, race.car_class, race.allowed_cars), (CLASSES, "GT3", [GT3, "Audi GT3", GT4]))
        self.assertEqual([item.name for item in RaceRead.model_validate(race).car_classes], ["GT3", "GT4"])
        [listed] = await self.call(races.manage_races, _=self.moder)
        self.assertEqual([item.name for item in RaceManageRead.model_validate(listed).car_classes], ["GT3", "GT4"])
        await self.enter(race, GT4)
        await self.rejects(400, None, races.register_for_race, race_id=race.id, payload=RaceRegisterRequest(car_model="Lada", pilot_number=9), user=self.pilots[1])

        # A form that knows no classes sends the first one back.
        race = await self.patch(race, track="Spa", car_class="GT3", allowed_cars=[GT3])
        self.assertEqual((race.track, race.car_classes, race.allowed_cars), ("Spa", CLASSES, [GT3, "Audi GT3", GT4]))
        race = await self.patch(race, car_classes=[{"name": "GT4"}, {"name": "GT3", "cars": [GT3]}])
        self.assertEqual((race.car_class, race.allowed_cars), ("GT4", [GT4, GT3]))
        race = await self.patch(race, car_classes=[])
        self.assertEqual((race.car_classes, race.car_class, race.allowed_cars), ([], "GT4", [GT4]))

        race = await self.patch(race, car_classes=CLASSES)
        race = await self.patch(race, game="ACC", track="Monza")
        self.assertEqual((race.game, race.car_classes, race.allowed_cars), ("ACC", [], [GT3]))

    async def test_refused_classes(self):
        for code, values in {
            "multiclass_too_few_classes": {"car_classes": [{"name": "GT3"}]},
            "multiclass_duplicate_class": {"car_classes": [{"name": "GT3", "cars": [GT3]}, {"name": "gt3", "cars": ["Audi GT3"]}]},
            "multiclass_car_in_two_classes": {"car_classes": [{"name": "GT3"}, {"name": "Mixed"}]},
            "multiclass_ac_only": {"game": "ACC"},
        }.items():
            await self.rejects(400, code, races.create_race, payload=RaceCreate(**self.payload(**values)), user=self.moder)
        await self.rejects(400, None, races.create_race, payload=RaceCreate(**self.payload(car_classes=[{"name": "GT3"}, {"name": "LMP"}])), user=self.moder)
        race = await self.create(car_classes=[])
        async with self.Session() as session:
            championship = Championship(name="Cup", description="", game="AC", classes=["GT3"], creator_id=self.admin.id, registration_start=now(), registration_end=now(), championship_start=now(), championship_end=now())
            session.add(championship)
            await session.flush()
            (await session.get(Race, race.id)).championship_id = championship.id
            await session.commit()
        await self.rejects(400, "multiclass_championship_not_supported", races.update_race, race_id=race.id, payload=RaceUpdate(car_classes=CLASSES), user=self.moder)

    async def test_places_and_rating_are_counted_in_the_class(self):
        race = await self.create()
        await self.enter(race, GT4, GT3, GT4, GT3)
        qualification = self.session_file(("mod_gt4", 99_000, 1), ("mod_gt3", 90_000, 1), ("mod_gt4", 98_000, 1), ("mod_gt3", 91_000, 1), kind="QUALIFY")
        # The file's own cars do not matter for those who entered; the fifth driver did not.
        cars = [("x", 100_000, 9), ("x", 90_000, 10), ("x", 101_000, 9), ("x", 91_000, 10), ("mod_gt4", 110_000, 9), ("safety_car", 80_000, 12)]
        results = await self.upload(race, *cars, qualification=qualification)
        self.assertEqual(results["classes"], [{"class_id": 1, "class_name": "GT3"}, {"class_id": 2, "class_name": "GT4"}])
        ids = [pilot.id for pilot in self.pilots]
        self.assertEqual(
            self.table(results, "user_id", "class_name", "position", "class_position", "overall_position", "gap_ms", "laps_down", "qualification_position"),
            [
                (ids[1], "GT3", 1, 1, 2, 0, 0, 1),
                (ids[3], "GT3", 2, 2, 3, 10_000, 0, 2),
                (ids[0], "GT4", 1, 1, 4, 0, 0, 2),
                (ids[2], "GT4", 2, 2, 5, 9_000, 0, 1),
                (ids[4], "GT4", 3, 3, 6, 90_000, 0, None),
                (ids[5], None, None, None, 1, None, None, None),
            ],
        )
        self.assertEqual(results["rows"][-1]["unrated_reason"], "unknown_class")
        self.assertIsNone(results["rating"]["sof"])
        self.assertEqual([(item["class_name"], item["participants"]) for item in results["rating"]["classes"]], [("GT3", 2), ("GT4", 3)])
        changes = {item["user_id"]: item["delta"] for item in results["rating"]["changes"]}
        self.assertNotIn(ids[5], changes)
        self.assertGreater(changes[ids[0]], 0)
        self.assertLess(changes[ids[3]], 0)

        hall_of_fame._hall_of_fame_cache = None
        self.addCleanup(setattr, hall_of_fame, "_hall_of_fame_cache", None)
        hall = await self.call(hall_of_fame.hall_of_fame)
        self.assertEqual({pilot.id for pilot in hall.pilots if pilot.gold}, {ids[0], ids[1]})
        self.assertNotIn(ids[5], {pilot.id for pilot in hall.pilots if pilot.podiums})
        analytics = await self.call(users.get_user_analytics, user_id=ids[0])
        self.assertEqual([(item["position"], item["class_name"], item["is_multiclass"]) for item in analytics["recent_results"]], [(1, "GT4", True)])

        async with self.Session() as session:
            await recalculate_all_ratings(session)
            await session.commit()
            self.assertEqual(without_profile((await session.get(Race, race.id)).results), without_profile(results))
        self.assertEqual(without_profile(await self.upload(race, *cars, qualification=qualification)), without_profile(results))

        # A penalty moves the pilot among their class only.
        penalty = PenaltyCreate(race_id=race.id, target_id=ids[0], penalty_type="combined", penalty_value=20_000, time_penalty_ms=20_000, sr_penalty_value=0.5, description="Cut track")
        await self.call(penalties.create_penalty, payload=penalty, issuer=self.admin)
        async with self.Session() as session:
            results = (await session.get(Race, race.id)).results
        self.assertEqual([row[0] for row in self.table(results, "user_id")], [ids[1], ids[3], ids[2], ids[0], ids[4], ids[5]])
        self.assertEqual(results["rows"][3]["overall_position"], 4)

    async def test_no_car_fits_a_class(self):
        race = await self.create()
        results = await self.upload(race, ("x", 90_000, 5), ("y", 95_000, 5))
        self.assertEqual((results["classes"], self.table(results, "position", "class_id", "unrated_reason")), ([], [(None, None, "unknown_class")] * 2))
        self.assertNotIn("rating", results)

    async def test_disqualified_is_last_and_gets_no_medal(self):
        race = await self.create()
        await self.enter(race, GT3, GT4, GT4)
        results = await self.upload(race, ("x", 90_000, 5), ("x", 95_000, 5), ("x", 96_000, 5), disqualified=(1,))
        self.assertEqual(self.table(results, "user_id", "position"), [(self.pilots[0].id, 1), (self.pilots[2].id, 1), (self.pilots[1].id, 2)])
        hall_of_fame._hall_of_fame_cache = None
        self.addCleanup(setattr, hall_of_fame, "_hall_of_fame_cache", None)
        hall = await self.call(hall_of_fame.hall_of_fame)
        self.assertEqual({pilot.id for pilot in hall.pilots if pilot.podiums}, {self.pilots[0].id, self.pilots[2].id})

    async def test_crews(self):
        race = await self.create(is_crew_event=True, crew_max_pilots=2)
        listed = []
        for index, car in enumerate((GT3, GT4, GT4)):
            creator = self.pilots[index * 2]
            await self.call(crews.register_race_crew, race_id=race.id, payload=CrewCreate(name=f"Crew {index}", car_model=car, race_number=index + 1), user=creator)
            async with self.Session() as session:
                crew_id = await session.scalar(text("SELECT max(id) FROM crews"))
            await self.call(crews.approve_crew, crew_id=crew_id, staff=self.moder)
            listed.append(crew_id)
        # A folder without a setting: the class comes from the crew's entry.
        results = await self.upload(race, ("unset", 90_000, 5, 5), ("unset", 100_000, 4, 5), ("mod_gt4", 99_000, 4, 5))
        self.assertEqual(self.table(results, "crew_id", "class_name", "position"), [(listed[0], "GT3", 1), (listed[2], "GT4", 1), (listed[1], "GT4", 2)])
        self.assertEqual([(item["class_name"], item["participants"]) for item in results["rating"]["classes"]], [("GT4", 2)])

        rows = [{"crew_id": crew_id, "finish_ms": 1000 + index, "lap_count": 5, "drivers": [{"user_id": self.pilots[index * 2].id, "laps": 5}]} for index, crew_id in enumerate(listed)]
        finished = await self.call(races.upload_manual_crew_results, race_id=race.id, payload=ManualCrewResultsUpload(rows=rows), user=self.moder)
        self.assertEqual(self.table(finished.results, "crew_id", "class_name", "position"), [(listed[0], "GT3", 1), (listed[1], "GT4", 1), (listed[2], "GT4", 2)])

    async def test_teams(self):
        race = await self.create(is_team_event=True)
        async with self.Session() as session:
            for index, car in enumerate((GT4, GT3)):
                pilot = self.pilots[index]
                team = Team(name=f"Team {index}", abbreviation="AB"[index] * 3, description="", owner_id=pilot.id)
                session.add(team)
                await session.flush()
                session.add(TeamRaceRegistration(race_id=race.id, team_id=team.id, car_model=car, race_number=index + 1, drivers=[{"user_id": pilot.id, "steam_id": pilot.steam_id}]))
            await session.commit()
        results = await self.upload(race, ("unset", 100_000, 5), ("unset", 90_000, 5))
        self.assertEqual(self.table(results, "team_name", "class_name", "position"), [("Team 1", "GT3", 1), ("Team 0", "GT4", 1)])

    async def test_manual_and_raw_results(self):
        race = await self.create()
        await self.enter(race, GT4, GT3)
        rows = [{"user_id": self.pilots[index].id, "finish_ms": 1000 - index, "lap_count": 5} for index in range(2)]
        expected = [(self.pilots[1].id, "GT3", 1), (self.pilots[0].id, "GT4", 1)]
        finished = await self.call(races.upload_manual_results, race_id=race.id, payload=ManualResultsUpload(rows=rows), user=self.moder)
        self.assertEqual(self.table(finished.results, "user_id", "class_name", "position"), expected)
        raw = [{**row, "car_model": car} for row, car in zip(rows, (GT4, GT3))]
        finished = await self.call(races.upload_results, race_id=race.id, payload=ResultsUpload(results=raw), user=self.moder)
        self.assertEqual(self.table(finished.results, "user_id", "class_name", "position"), expected)
        finished = await self.patch(race, results={"rows": raw})
        self.assertEqual(self.table(finished.results, "user_id", "class_name", "position"), expected)

    async def test_a_race_of_one_class_has_no_classes_in_the_results(self):
        race = await self.create(car_classes=[])
        await self.enter(race, GT3, GT3)
        results = await self.upload(race, ("x", 90_000, 5), ("x", 95_000, 5))
        self.assertNotIn("classes", results)
        self.assertNotIn("classes", results["rating"])
        self.assertNotIn("class_id", results["rows"][0])

    async def test_races_of_an_older_database_get_no_classes(self):
        race = await self.create(car_classes=[])
        async with self.engine.begin() as conn:
            await conn.execute(text("ALTER TABLE races DROP COLUMN car_classes"))
        await db.init_db()
        async with self.Session() as session:
            self.assertEqual((await session.get(Race, race.id)).car_classes, [])
