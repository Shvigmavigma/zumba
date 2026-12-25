"""Preview and import of an iRacing file into a solo race, and the penalties after it."""

import asyncio
from datetime import time
from unittest import mock

from fastapi.exceptions import RequestValidationError
from sqlalchemy import func, select, text

from app.models import ModerationHistory, PenaltyStatus, Race
from app.routers import hall_of_fame, iracing, penalties, races, users
from app.schemas import ManualResultsUpload, PenaltyCreate, RaceUpdate, ResultsUpload
from tests.iracing_base import IracingImportTest
from tests.iracing_files import event, row


# Three on the lead lap, one a lap down, one without a lap, one disqualified.
RACE = event(
    row(1, 10),
    row(2, 10, interval=50_000),
    row(3, 10, interval=90_000),
    row(4, 9, average=950_000),
    row(5, 0),
    row(6, 7, reason="Disqualified"),
)


class IracingSoloImportTest(IracingImportTest):
    async def full_race(self, **values) -> Race:
        race = await self.create_race(**values)
        await self.enter(race, *self.pilots[:7])
        return race

    async def test_import_rates_the_race(self):
        race = await self.full_race()
        results = await self.apply(race, RACE)
        self.assertEqual((results["format"], results["track"], results["iracing"]), ("iracing", "Sebring", {"subsession_id": 500, "license_category": None}))
        self.assertEqual(
            self.table(results, "position", "class_position", "lap_count", "laps_down", "gap_ms", "unrated_reason", "disqualified", "status"),
            [
                (0, 1, 1, 10, 0, 0, None, None, None),
                (1, 2, 2, 10, 0, 5000, None, None, None),
                (2, 3, 3, 10, 0, 9000, None, None, None),
                (3, 4, 4, 9, 1, None, None, None, None),
                (4, 5, 5, 0, None, None, "no_laps", None, None),
                (5, 6, 6, 7, None, None, None, True, None),
                (6, None, None, 0, None, None, None, None, "missing"),
            ],
        )
        first = results["rows"][0]
        self.assertEqual((first["driver_name"], first["car_model"], first["race_number"], first["time_estimated"]), ("Pilot 2", "Car 1", 100, True))
        self.assertNotIn("cust_id", str(results))
        rated = {self.index(change["user_id"]): change["position"] for change in results["rating"]["changes"]}
        # The disqualified pilot is rated, last.
        self.assertEqual(rated, {0: 1, 1: 2, 2: 3, 3: 4, 5: 5})
        self.assertEqual((results["rating"]["sof"], [item["participants"] for item in results["rating"]["classes"]]), (results["rating"]["classes"][0]["sof"], [5]))
        ratings = await self.ratings()
        self.assertGreater(ratings[0][0], ratings[1][0])
        self.assertLess(ratings[5][0], ratings[3][0])
        base_sr = ratings[7][2]
        self.assertEqual([ratings[index][1] for index in range(8)], [1, 1, 1, 1, 0, 1, 0, 0])
        self.assertEqual([ratings[index][2] > base_sr for index in range(8)], [True, True, True, True, False, True, False, False])
        async with self.Session() as session:
            self.assertEqual(races.race_result_user_ids(await session.get(Race, race.id)), {self.pilots[index].id for index in (0, 1, 2, 3, 5)})

    async def test_upload_recalculation_and_second_upload_agree(self):
        race = await self.full_race()
        first, ratings = await self.apply(race, RACE), await self.ratings()
        await self.recalculate()
        self.assertEqual((await self.results(race), await self.ratings()), (first, ratings))
        self.assertEqual((await self.apply(race, RACE), await self.ratings()), (first, ratings))
        # Another file replaces the results.
        await self.apply(race, event(row(2, 10), row(1, 10, interval=50_000)))
        again = await self.ratings()
        self.assertEqual([again[index][1] for index in range(4)], [1, 1, 0, 0])
        self.assertGreater(again[1][0], again[0][0])

    async def test_preview_writes_nothing(self):
        race = await self.create_race(track="Monza", race_session_start_time=time(20), race_session_end_time=time(22))
        await self.enter(race, *self.pilots[:2])
        newcomer = self.pilots[7]
        await self.set_user(newcomer, iracing_id=None)
        await self.enter(race, newcomer)
        payload = event(row(1, 10), row(3, 10, interval=50_000), row(77, 9))
        preview = await self.preview(race, payload, {"pilots": [{"cust_id": 77, "user_id": newcomer.id}]})
        drivers = [car["drivers"][0] for car in preview["rows"]]
        self.assertEqual(
            [(item["cust_id"], item["match"], item["registered"], item["unrated_reason"], self.index(item["user"]["id"])) for item in drivers],
            [(1, "iracing_id", True, None, 0), (3, "iracing_id", False, "not_registered", 2), (77, "manual", True, None, 7)],
        )
        self.assertEqual([self.index(item["user_id"]) for item in preview["missing"]], [1])
        self.assertEqual([(self.index(item["user_id"]), item["iracing_id"]) for item in preview["pilot_candidates"]], [(1, "2")])
        self.assertEqual(preview["crew_candidates"], [])
        self.assertEqual([item["code"] for item in preview["warnings"]], ["driver_not_registered", "track_mismatch", "duration_mismatch"])
        self.assertIsNone(await self.results(race))
        self.assertIsNone((await self.user(newcomer)).iracing_id)
        async with self.Session() as session:
            self.assertEqual(await session.scalar(select(func.count(ModerationHistory.id))), 0)
        # Without the link the newcomer is offered for one, next to the absent pilot who has another ID.
        preview = await self.preview(race, payload)
        self.assertEqual([self.index(item["user_id"]) for item in preview["pilot_candidates"]], [1, 7])
        self.assertIn("driver_not_linked", [item["code"] for item in preview["warnings"]])

    async def test_drivers_outside_the_race_keep_their_place_unrated(self):
        race = await self.create_race()
        await self.enter(race, self.pilots[1], self.pilots[2])
        results = await self.apply(race, event(row(99, 10, name="Name From File"), row(1, 10, interval=10_000), row(2, 10, interval=20_000), row(3, 9)))
        self.assertEqual(
            self.table(results, "position", "unrated_reason"),
            [(None, 1, "not_linked"), (0, 2, "not_registered"), (1, 3, None), (2, 4, None)],
        )
        self.assertEqual((results["rows"][0]["driver_name"], results["rows"][0]["user_id"]), ("Name From File", None))
        # Rated among themselves: first and second of two.
        self.assertEqual([change["position"] for change in results["rating"]["changes"]], [1, 2])
        ratings = await self.ratings()
        self.assertEqual(ratings[0], ratings[7])
        # No medals either, but the laps are the pilot's own.
        hall_of_fame._hall_of_fame_cache = None
        hall = await self.call(hall_of_fame.hall_of_fame)
        self.addCleanup(setattr, hall_of_fame, "_hall_of_fame_cache", None)
        medals = {self.index(pilot.id): (pilot.gold, pilot.silver, pilot.bronze) for pilot in hall.pilots}
        self.assertEqual((medals.get(0, (0, 0, 0)), medals[1]), ((0, 0, 0), (0, 0, 1)))
        analytics = await self.call(users.get_user_analytics, user_id=self.pilots[0].id)
        self.assertEqual([lap["best_lap_ms"] for lap in analytics["best_laps"]], [89_000])

    async def test_manual_link_confirms_the_id(self):
        race = await self.create_race()
        waiting, plain, other = self.pilots[:3]
        await self.set_user(waiting, iracing_id=None, pending_profile_changes={"iracing_id": "50", "nickname": "Fresh"})
        await self.set_user(plain, iracing_id=None)
        await self.enter(race, waiting, plain, other)
        payload = event(row(50, 10), row(51, 10, interval=10_000))

        def links(*pairs):
            return {"pilots": [{"cust_id": cust_id, "user_id": user.id} for cust_id, user in pairs]}

        results = await self.apply(race, payload, links((50, waiting), (51, plain)))
        self.assertEqual(self.table(results, "unrated_reason"), [(0, None), (1, None), (2, None)])
        user = await self.user(waiting)
        self.assertEqual((user.iracing_id, user.pending_profile_changes), ("50", {"nickname": "Fresh"}))
        self.assertEqual((await self.user(plain)).iracing_id, "51")
        history = await self.call(users.moderation_history, moderator=self.moder)
        self.assertEqual({item["request_snapshot"]["iracing_id"] for item in history}, {"50", "51"})
        # The IDs are the accounts' now: no links for the next upload.
        self.assertEqual(await self.apply(race, payload), results)

        self.assertEqual(await self.rejects_file(409, "iracing_link_conflict", race, payload, links((50, plain))), {"cust_id": 50, "user_id": plain.id, "iracing_id": "51"})
        await self.rejects_file(400, "iracing_link_unknown_driver", race, payload, links((52, plain)))
        await self.rejects_file(400, "iracing_link_not_registered", race, payload, links((50, self.pilots[5])))
        await self.set_user(plain, iracing_id=None)
        self.assertEqual(await self.rejects_file(409, "iracing_id_taken", race, payload, links((50, plain))), {"iracing_id": "50"})
        await self.set_user(plain, pending_profile_changes={"iracing_id": "60"})
        await self.rejects_file(409, "iracing_link_conflict", race, payload, links((51, plain)))
        await self.rejects_file(400, "iracing_invalid_links", race, payload, links((50, plain), (51, plain)))
        await self.rejects_file(400, "iracing_invalid_links", race, payload, {"pilots": "x"})

    async def test_link_for_one_race_leaves_the_account_alone(self):
        race = await self.create_race()
        driver, other, waiting = self.pilots[:3]
        await self.set_user(waiting, iracing_id=None, pending_profile_changes={"iracing_id": "61"})
        await self.enter(race, driver, other, waiting)
        # The first pilot has the ID 1 and drove as 60; the third asked for 61 and drove as 62.
        payload = event(row(60, 10), row(2, 10, interval=10_000), row(62, 10, interval=20_000))

        def links(*pairs, race_only=True):
            return {"pilots": [{"cust_id": cust_id, "user_id": user.id, "race_only": race_only} for cust_id, user in pairs]}

        candidates = (await self.preview(race, payload))["pilot_candidates"]
        self.assertEqual([(self.index(item["user_id"]), item["iracing_id"]) for item in candidates], [(0, "1"), (2, "61")])
        await self.rejects_file(409, "iracing_link_conflict", race, payload, links((60, driver), race_only=False))
        both = links((60, driver), (62, waiting))
        preview = await self.preview(race, payload, both)
        self.assertEqual([(item["drivers"][0]["match"], item["unrated_reason"]) for item in preview["rows"]], [("manual", None), ("iracing_id", None), ("manual", None)])

        results = await self.apply(race, payload, both)
        self.assertEqual(self.table(results, "position", "unrated_reason"), [(0, 1, None), (1, 2, None), (2, 3, None)])
        self.assertEqual((await self.user(driver)).iracing_id, "1")
        user = await self.user(waiting)
        self.assertEqual((user.iracing_id, user.pending_profile_changes), (None, {"iracing_id": "61"}))
        self.assertEqual(await self.call(users.moderation_history, moderator=self.moder), [])
        ratings = await self.ratings()
        await self.recalculate()
        self.assertEqual(await self.ratings(), ratings)
        self.assertEqual(await self.apply(race, payload, both), await self.results(race))
        self.assertEqual(await self.ratings(), ratings)

        # Somebody's request for the ID is no obstacle, a confirmed ID is.
        await self.apply(race, event(row(61, 10), row(2, 10, interval=10_000)), links((61, driver)))
        self.assertEqual(await self.rejects_file(409, "iracing_id_taken", race, event(row(4, 10)), links((4, driver))), {"iracing_id": "4"})
        # One pilot, one row.
        twice = event(row(60, 10), row(1, 10, interval=10_000))
        self.assertEqual(await self.rejects_file(409, "iracing_pilot_twice", race, twice, links((60, driver))), {"cust_id": 60, "user_id": driver.id, "iracing_id": "1"})

    async def test_refused_races_and_files(self):
        race = await self.full_race()
        await self.rejects_file(400, "iracing_wrong_game", await self.create_race(game="AC"), RACE)
        await self.rejects_file(400, "iracing_team_event_not_supported", await self.create_race(is_team_event=True), RACE)
        await self.rejects_file(400, "iracing_invalid_json", race, b"{")
        await self.rejects_file(400, "iracing_wrong_type", race, {"type": "league_season", "data": {}})
        self.assertEqual(await self.rejects_file(400, "iracing_multiple_races", race, event(row(1, 5), extra_races=1)), {"count": 2})
        self.assertEqual(await self.rejects_file(413, "iracing_file_too_large", race, b" " * (iracing.MAX_FILE_MB * 1024 * 1024 + 1)), {"max_mb": 10})
        self.assertIsNone(await self.results(race))
        await self.rejects(404, None, iracing.preview_iracing_results, race_id=999, **self.upload(RACE, None))
        await self.apply(race, RACE)
        other = await self.create_race(name="Other")
        preview = await self.preview(other, RACE)
        self.assertIn({"code": "subsession_already_loaded", "params": {"race_id": race.id, "race_name": race.name}}, preview["warnings"])

    async def test_id_approved_during_the_import_is_seen(self):
        await self.set_user(self.pilots[0], iracing_id=None, pending_profile_changes={"iracing_id": "1"})
        race = await self.create_race()
        await self.enter(race, *self.pilots[:2])
        match_pilots = iracing.match_pilots

        async def approve_then_match(*args):
            await self.call(users.approve_user, user_id=self.pilots[0].id, moderator=self.moder)
            await match_pilots(*args)

        with mock.patch.object(iracing, "match_pilots", approve_then_match):
            results = await self.apply(race, event(row(1, 5), row(2, 5)))
        self.assertEqual(self.table(results, "position", "unrated_reason"), [(0, 1, None), (1, 2, None)])

    async def test_approval_and_import_lock_in_the_same_order(self):
        pilot = self.pilots[0]
        await self.set_user(pilot, iracing_id=None, pending_profile_changes={"iracing_id": "777", "email": "new@example.com"})
        async with self.Session() as session:
            # What an import does with a link made by hand, stopped half way.
            await iracing.ensure_iracing_id_free(session, "777", pilot.id)
            approval = asyncio.create_task(self.call(users.approve_user, user_id=pilot.id, moderator=self.moder))
            async with self.Session() as other:
                while not await other.scalar(text("SELECT count(*) FROM pg_locks WHERE locktype = 'advisory' AND NOT granted AND database = (SELECT oid FROM pg_database WHERE datname = current_database())")):
                    await asyncio.sleep(0.02)
            await session.execute(text("UPDATE users SET iracing_id = '777' WHERE id = :id"), {"id": pilot.id})
            await session.commit()
        await approval
        self.assertEqual((await self.user(pilot)).email, "new@example.com")

    async def test_numbers_a_response_cannot_carry_are_refused(self):
        race = await self.create_race(game="AC")
        await self.enter(race, self.pilots[0])
        user_id = self.pilots[0].id
        manual = ManualResultsUpload(rows=[{"user_id": user_id, "finish_ms": 10**20}])
        await self.rejects(400, None, races.upload_manual_results, race_id=race.id, payload=manual, user=self.moder)
        for value in (2**63, -(2**63), 1e300, float("nan")):
            results = {"rows": [{"user_id": user_id, "drivers": [{"laps": value}]}]}
            await self.rejects(400, None, races.upload_results, race_id=race.id, payload=ResultsUpload(results=results), user=self.moder)
            await self.rejects(400, None, races.update_race, race_id=race.id, payload=RaceUpdate(results=results), user=self.moder)
        self.assertIsNone(await self.results(race))

    async def test_penalties_cost_time_only(self):
        race = await self.full_race()
        clean, ratings = await self.apply(race, RACE), await self.ratings()
        # On the lead lap: 7 s drop the winner behind the second, not behind the third.
        penalty = await self.penalize(race, self.pilots[0], 7)
        self.assertEqual((penalty.penalty_type.value, penalty.sr_penalty_value), ("time", 0))
        results = await self.results(race)
        self.assertEqual(self.table(results, "position", "gap_ms", "overall_position")[:3], [(1, 1, 0, 2), (0, 2, 2000, 1), (2, 3, 4000, 3)])
        after = await self.ratings()
        self.assertLess(after[0][0], ratings[0][0])
        self.assertEqual([value[2] for value in after.values()], [value[2] for value in ratings.values()])
        # Reading them back does not ask for SR, and a second upload keeps the penalty.
        listed = await self.call(penalties.list_penalties, user=self.admin, race_id=race.id)
        self.assertEqual([item.status for item in listed], [PenaltyStatus.active])
        self.assertEqual(await self.apply(race, RACE), results)
        await self.recalculate()
        self.assertEqual((await self.results(race), await self.ratings()), (results, after))

        # An hour does not put the winner behind the lapped pilot, nor the lapped one behind a car without a lap.
        await self.penalize(race, self.pilots[0], 3600)
        await self.penalize(race, self.pilots[3], 3600)
        self.assertEqual([index for index, in self.table(await self.results(race))], [1, 2, 0, 3, 4, 5, 6])
        for item in await self.call(penalties.list_penalties, user=self.admin, race_id=race.id):
            await self.call(penalties.cancel_penalty, penalty_id=item.id, _=self.admin)
        self.assertEqual((await self.results(race), await self.ratings()), (clean, ratings))

    async def test_penalty_kinds_by_game(self):
        race, other = await self.full_race(), await self.create_race(game="ACC")

        def payload(race, **values):
            return PenaltyCreate(race_id=race.id, target_id=self.pilots[0].id, penalty_type="combined", penalty_value=5, description="x", **values)

        for values in ({"time_penalty_ms": 5000, "sr_penalty_value": 1}, {"time_penalty_ms": 0, "sr_penalty_value": 1}):
            await self.rejects(400, "iracing_time_penalty_only", penalties.create_penalty, payload=payload(race, **values), issuer=self.admin)
        for values in ({"time_penalty_ms": 5000}, {"sr_penalty_value": 1}):
            with self.assertRaises(RequestValidationError):
                await self.call(penalties.create_penalty, payload=payload(other, **values), issuer=self.admin)
        created = await self.call(penalties.create_penalty, payload=payload(other, time_penalty_ms=5000, sr_penalty_value=1), issuer=self.admin)
        self.assertEqual((created.penalty_type.value, created.penalty_value, created.sr_penalty_value), ("combined", 5000, 1))
