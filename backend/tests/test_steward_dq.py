"""A disqualification by the stewards: last place, no medal, no points; canceling it leaves no trace."""

import unittest
from types import SimpleNamespace

from sqlalchemy import select

from app.models import ChampionshipScoringSystem, Penalty, PenaltyStatus, PenaltyType, RaceStatus, TeamApplicationStatus, User
from app.routers import hall_of_fame, penalties, races, users
from app.routers.championships import build_crew_standings, build_standings
from app.schemas import ManualResultsUpload, PenaltyCreate, PenaltyRead
from app.services import recalculate_results
from tests.iracing_base import IracingImportTest
from tests.iracing_files import event, row as file_row
from tests.test_championships_and_rating import pilot


def dq(user_id: int, status: PenaltyStatus = PenaltyStatus.active) -> Penalty:
    return Penalty(target_id=user_id, penalty_type=PenaltyType.dq, penalty_value=0, time_penalty_ms=0, sr_penalty_value=0, status=status)


def row(user_id: int, finish_ms: int | None, **extra) -> dict:
    return {"user_id": user_id, "finish_ms": finish_ms, "lap_count": 10, **extra}


def table(results: dict) -> list[tuple]:
    return [(item.get("user_id") or item.get("crew_id"), item["position"], item["gap_ms"]) for item in results["rows"]]


class StewardDqTest(unittest.TestCase):
    def test_winner_drops_to_last_and_comes_back(self):
        clean = recalculate_results({"rows": [row(1, 1000), row(2, 1500), row(3, 2500)]}, [])
        results = recalculate_results(clean, [dq(1)])
        self.assertEqual(table(results), [(2, 1, 0), (3, 2, 1000), (1, 3, None)])
        # An appeal under review keeps the decision; a canceled one gives everything back.
        self.assertEqual(recalculate_results(results, [dq(1, PenaltyStatus.appealed)]), results)
        self.assertEqual(recalculate_results(results, [dq(1, PenaltyStatus.canceled)]), clean)

    def test_place_in_the_class_and_the_flag_of_the_file(self):
        rows = [row(1, 1000, class_id=1), row(2, 1500, class_id=1), row(3, None, class_id=1, disqualified=True), row(4, 1200, class_id=2)]
        clean = recalculate_results({"classes": [], "rows": rows}, [])
        results = recalculate_results(clean, [dq(1), dq(3)])
        self.assertEqual([(item["user_id"], item["position"], item["laps_down"]) for item in results["rows"]], [(2, 1, 0), (1, 2, None), (3, 3, None), (4, 1, 0)])
        self.assertEqual(recalculate_results(results, []), clean)

    def test_a_driver_costs_the_crew_its_result(self):
        rows = [{"crew_id": crew_id, "finish_ms": crew_id * 1000, "lap_count": 10, "drivers": [{"user_id": crew_id * 10, "laps": 5}, {"user_id": crew_id * 10 + 1, "laps": 5}]} for crew_id in (1, 2)]
        self.assertEqual(table(recalculate_results({"rows": rows}, [dq(11)])), [(2, 1, 0), (1, 2, None)])

    def stage(self, rows: list[dict], target: int) -> SimpleNamespace:
        return SimpleNamespace(
            status=RaceStatus.finished, scoring_system=ChampionshipScoringSystem.fia, pole_bonus_enabled=True, results=recalculate_results({"rows": rows}, [dq(target)])
        )

    def test_no_championship_points(self):
        pilots = [pilot(1, 1), pilot(2, 2)]
        registrations = [(SimpleNamespace(user_id=item.id, status=TeamApplicationStatus.approved, pilot_number=item.pilot_number), item, None, None) for item in pilots]
        stage = self.stage([row(1, 1000, qualification_position=1), row(2, 1500, qualification_position=2)], 1)
        first, second = build_standings(SimpleNamespace(), [stage], registrations)
        self.assertEqual((first["user_id"], first["wins"]), (2, 1))
        self.assertEqual([second[key] for key in ("points", "pole_points", "starts", "second_places", "best_finish")], [0, 0, 1, 0, None])


class CrewPointsTest(unittest.IsolatedAsyncioTestCase):
    async def test_no_points_for_the_crew_and_its_drivers(self):
        rows = [{"crew_id": crew_id, "finish_ms": crew_id * 1000, "lap_count": 10, "qualification_position": crew_id, "drivers": [{"user_id": crew_id * 10, "laps": 10}]} for crew_id in (1, 2)]
        stage = StewardDqTest().stage(rows, 10)
        crews = [SimpleNamespace(id=crew_id, name=f"Crew {crew_id}", name_key=None, race_number=crew_id, car_model=None, status=TeamApplicationStatus.approved, ever_approved=True, created_at=None) for crew_id in (1, 2)]

        class Session:
            async def execute(self, _):
                return SimpleNamespace(all=lambda: [(User(id=user_id, login=f"pilot{user_id}", rating=1000, sr=5, exclude_from_rer=False), None, None) for user_id in (10, 20)])

        crew_table, pilot_table = await build_crew_standings(Session(), crews, [stage])
        self.assertEqual([(item["crew_id"], item["points"] > 0, item["starts"]) for item in crew_table], [(2, True, 1), (1, False, 1)])
        self.assertEqual([(item["user_id"], item["points"] > 0, item["starts"]) for item in pilot_table], [(20, True, 1), (10, False, 1)])


class StewardDqFlowTest(IracingImportTest):
    async def disqualify(self, race, user, **values) -> Penalty:
        payload = PenaltyCreate(race_id=race.id, target_id=user.id, penalty_type="dq", penalty_value=0, description="Contact", **values)
        return await self.call(penalties.create_penalty, payload=payload, issuer=self.admin)

    async def test_issue_read_and_cancel(self):
        race = await self.create_race(game="LMU")
        await self.enter(race, *self.pilots[:4])
        rows = [{"user_id": user.id, "finish_ms": 1_000_000 + index * 1000, "lap_count": 10} for index, user in enumerate(self.pilots[:4])]
        await self.call(races.upload_manual_results, race_id=race.id, payload=ManualResultsUpload(rows=rows), user=self.moder)
        clean = await self.results(race)
        winner = self.pilots[0]
        sr = float((await self.user(winner)).sr)

        # The time sent with a disqualification is not used.
        penalty = await self.disqualify(race, winner, time_penalty_ms=5000, sr_penalty_value=0.3)
        self.assertEqual((penalty.penalty_type.value, penalty.time_penalty_ms), ("dq", 0))
        listed = await self.call(penalties.list_penalties, user=self.admin, race_id=race.id)
        self.assertEqual([PenaltyRead.model_validate(item).penalty_type.value for item in listed], ["dq"])
        last = (await self.results(race))["rows"][-1]
        self.assertEqual((last["user_id"], last["position"], last["steward_dq"]), (winner.id, 4, True))
        # Rated as the last one, not left out of the rating.
        self.assertLess(last["rating_delta"], 0)
        self.assertLess(float((await self.user(winner)).sr), sr)
        hall_of_fame._hall_of_fame_cache = None
        self.addCleanup(setattr, hall_of_fame, "_hall_of_fame_cache", None)
        hall = await self.call(hall_of_fame.hall_of_fame)
        self.assertEqual({self.index(item.id) for item in hall.pilots if item.podiums}, {1, 2, 3})
        analytics = await self.call(users.get_user_analytics, user_id=winner.id)
        self.assertTrue(analytics["recent_results"][0]["disqualified"])

        await self.call(penalties.cancel_penalty, penalty_id=penalty.id, _=self.admin)
        self.assertEqual(await self.results(race), clean)
        self.assertEqual(float((await self.user(winner)).sr), sr)

    async def test_iracing_takes_no_sr(self):
        race = await self.create_race()
        await self.enter(race, *self.pilots[:3])
        await self.apply(race, event(file_row(1, 10), file_row(2, 10, interval=20_000), file_row(3, 9)))
        await self.rejects(400, "iracing_time_penalty_only", self.disqualify_handler, race=race, user=self.pilots[0])
        await self.disqualify(race, self.pilots[0])
        self.assertEqual([index for index, in self.table(await self.results(race))], [1, 2, 0])
        async with self.Session() as session:
            self.assertEqual(len((await session.scalars(select(Penalty))).all()), 1)

    async def disqualify_handler(self, request, session, race, user):
        payload = PenaltyCreate(race_id=race.id, target_id=user.id, penalty_type="dq", penalty_value=0, sr_penalty_value=1, description="x")
        return await penalties.create_penalty.__wrapped__(request=request, session=session, payload=payload, issuer=self.admin)
