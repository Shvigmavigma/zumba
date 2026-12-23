"""Crew rules that need no database: names, numbering of equal names, how
much of a rating change each driver earns, and that a crew's place is rated
exactly like the same place in a solo race."""

import unittest
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from app.crew_results import build_acc_crew_results_payload, build_acsm_crew_results_payload, build_acsm_results_payload, build_acsm_team_results_payload
from app.ac_entrylist import EntryListError, clean_livery, livery_after_change, render_entry_list
from app.crews import CrewNameError, crew_competes, crew_display_names, crew_name_key, normalize_crew_name
from app.models import CrewMemberStatus, RaceStatus, TeamApplicationStatus, default_game_ratings
from app.routers.championships import build_crew_standings
from app.services import build_crew_rating_changes, build_rating_changes, driver_shares, pilot_result_rows, place_rating_change


def pilot(user_id: int, rating: int = 1000, exclude: bool = False):
    ratings = default_game_ratings()
    ratings["ACC"]["rating"] = rating
    return SimpleNamespace(id=user_id, rating=rating, rating_race_count=0, game_ratings=ratings, exclude_from_rer=exclude)


def crew_row(crew_id: int, position: int, drivers: list[tuple[int, int | None]], finish_ms: int | None = None) -> dict:
    return {
        "crew_id": crew_id,
        "crew_name": f"Crew {crew_id}",
        "position": position,
        "finish_ms": finish_ms if finish_ms is not None else 3_600_000 + position * 1000,
        "lap_count": 40,
        "drivers": [{"user_id": user_id, "laps": laps} for user_id, laps in drivers],
    }


def crew(crew_id: int, name: str, minutes: int):
    created = datetime(2026, 12, 1, tzinfo=timezone.utc) + timedelta(minutes=minutes)
    return SimpleNamespace(id=crew_id, name=name, name_key=crew_name_key(name), created_at=created)


class CrewNameTests(unittest.TestCase):
    def test_letters_of_both_alphabets_digits_and_spaces_are_allowed(self):
        for name in ("Viridian", "Ёжики 24", "Красная Машина", "Team 7 Ёлка", "a" * 24):
            self.assertEqual(normalize_crew_name(name), name)

    def test_name_is_trimmed_and_spaces_are_folded(self):
        self.assertEqual(normalize_crew_name("  Viridian    Racing  "), "Viridian Racing")

    def test_rejected_names(self):
        for name in ("", "   ", "a" * 25, "Viridian!", "Crew_1", "Crew-1", "Crew\tOne", "Équipe", "🚗"):
            with self.subTest(name=name), self.assertRaises(CrewNameError):
                normalize_crew_name(name)

    def test_the_limit_counts_only_the_typed_name(self):
        name = "a" * 24
        names = crew_display_names([crew(1, name, 0), crew(2, name, 1)])
        self.assertEqual(names[2], f"{name} #2")

    def test_equal_names_are_numbered_in_order_of_registration(self):
        crews = [crew(5, "Viridian", 2), crew(3, "Viridian", 1), crew(9, "Lime", 3)]
        names = crew_display_names(crews)
        self.assertEqual(names, {3: "Viridian #1", 5: "Viridian #2", 9: "Lime"})

    def test_names_differing_in_case_or_spacing_are_the_same_name(self):
        names = crew_display_names([crew(1, "Viridian", 0), crew(2, "VIRIDIAN", 1)])
        self.assertEqual(names, {1: "Viridian #1", 2: "VIRIDIAN #2"})

    def test_a_unique_name_has_no_number(self):
        self.assertEqual(crew_display_names([crew(1, "Viridian", 0)]), {1: "Viridian"})


class DriverShareTests(unittest.TestCase):
    def test_drivers_who_split_the_race_evenly_each_earn_in_full(self):
        self.assertEqual(driver_shares(crew_row(1, 1, [(1, 20), (2, 20)])), {1: 1.0, 2: 1.0})

    def test_a_driver_above_the_fair_share_earns_in_full_one_below_earns_part(self):
        shares = driver_shares(crew_row(1, 1, [(1, 36), (2, 4)]))
        self.assertEqual(shares[1], 1.0)
        self.assertAlmostEqual(shares[2], 4 / 20)

    def test_a_driver_without_a_lap_earns_nothing(self):
        self.assertEqual(driver_shares(crew_row(1, 1, [(1, 40), (2, 0)])), {1: 1.0, 2: 0.0})

    def test_without_lap_counts_every_listed_driver_counts_in_full(self):
        self.assertEqual(driver_shares(crew_row(1, 1, [(1, None), (2, None)])), {1: 1.0, 2: 1.0})

    def test_a_driver_without_a_lap_is_missing_from_their_own_results(self):
        rows = pilot_result_rows({"rows": [crew_row(1, 1, [(1, 40), (2, 0)])]})
        self.assertEqual([(row["user_id"], row.get("status")) for row in rows], [(1, None), (2, "missing")])
        self.assertTrue(all(row["position"] == 1 and row["crew_id"] == 1 for row in rows))


class CrewRatingTests(unittest.TestCase):
    def test_every_driver_of_the_winning_crew_gets_the_solo_winners_rating(self):
        # A crew of two 1000-rated pilots beats a crew of one 1000-rated pilot.
        crew_users = {1: pilot(1), 2: pilot(2), 3: pilot(3)}
        rows = [crew_row(10, 1, [(1, 20), (2, 20)]), crew_row(20, 2, [(3, 40)])]
        crew_changes, _ = build_crew_rating_changes(rows, crew_users, "ACC")

        # The same place in a solo race: a 1000-rated pilot beats a 1000-rated pilot.
        solo_users = {1: pilot(1), 3: pilot(3)}
        solo_rows = [{"user_id": 1, "position": 1, "finish_ms": 1}, {"user_id": 3, "position": 2, "finish_ms": 2}]
        solo_changes, _ = build_rating_changes(solo_rows, solo_users, "ACC")
        solo = {change["user_id"]: change["delta"] for change in solo_changes}

        deltas = {change["user_id"]: change["delta"] for change in crew_changes}
        self.assertGreater(solo[1], 0)
        self.assertEqual(deltas[1], solo[1])
        self.assertEqual(deltas[2], solo[1])
        self.assertEqual(deltas[3], solo[3])

    def test_each_driver_is_rated_from_their_own_rating_like_a_solo_pilot_in_that_place(self):
        users = {1: pilot(1, 1400), 2: pilot(2, 800), 3: pilot(3, 1100), 4: pilot(4, 950), 5: pilot(5, 1000)}
        rows = [
            crew_row(10, 2, [(1, 20), (2, 20)]),
            crew_row(20, 1, [(3, 40)]),
            crew_row(30, 3, [(4, 10), (5, 30)]),
        ]
        changes, sof = build_crew_rating_changes(rows, users, "ACC", 1.5)
        by_user = {change["user_id"]: change for change in changes}
        crew_rating = {10: (1400 + 800) / 2, 20: 1100, 30: (950 * 0.5 + 1000 * 1) / 1.5}
        self.assertAlmostEqual(sof, sum(crew_rating.values()) / 3)
        for user_id, crew_id, position in ((1, 10, 2), (2, 10, 2), (3, 20, 1), (5, 30, 3)):
            opponents = [rating for other, rating in crew_rating.items() if other != crew_id]
            expected = place_rating_change(users[user_id].game_ratings["ACC"]["rating"], position, opponents, 1.5)["delta"]
            self.assertEqual(by_user[user_id]["delta"], expected, user_id)
            self.assertEqual(by_user[user_id]["share"], 1.0)
        # Different ratings, same place: different changes, never split.
        self.assertNotEqual(by_user[1]["delta"], by_user[2]["delta"])

    def test_a_driver_who_drove_less_than_the_fair_share_earns_that_part(self):
        users = {1: pilot(1), 2: pilot(2), 3: pilot(3)}
        rows = [crew_row(10, 1, [(1, 30), (2, 10)]), crew_row(20, 2, [(3, 40)])]
        by_user = {change["user_id"]: change for change in build_crew_rating_changes(rows, users, "ACC")[0]}
        full = place_rating_change(1000, 1, [1000])
        self.assertEqual(by_user[1]["delta"], full["delta"])
        self.assertEqual(by_user[2]["share"], 0.5)
        self.assertEqual(by_user[2]["delta"], round(full["raw_delta"] * 0.5))

    def test_a_driver_without_a_lap_and_an_excluded_pilot_are_not_rated(self):
        users = {1: pilot(1), 2: pilot(2), 3: pilot(3, exclude=True), 4: pilot(4)}
        rows = [crew_row(10, 1, [(1, 40), (2, 0)]), crew_row(20, 2, [(3, 20), (4, 20)])]
        changes, _ = build_crew_rating_changes(rows, users, "ACC")
        self.assertEqual(sorted(change["user_id"] for change in changes), [1, 4])
        self.assertTrue(all(change["race_count_after"] == 1 for change in changes))

    def test_places_and_the_field_are_counted_in_crews(self):
        users = {index: pilot(index) for index in range(1, 7)}
        rows = [crew_row(10, 1, [(1, 20), (2, 20), (3, 20)]), crew_row(20, 2, [(4, 20), (5, 20), (6, 20)])]
        by_user = {change["user_id"]: change for change in build_crew_rating_changes(rows, users, "ACC")[0]}
        self.assertEqual({by_user[user]["position"] for user in (1, 2, 3)}, {1})
        self.assertEqual(by_user[1]["score"], 1.0)
        self.assertEqual(by_user[4]["score"], 0.0)

    def test_one_crew_alone_is_not_rated(self):
        users = {1: pilot(1), 2: pilot(2)}
        self.assertEqual(build_crew_rating_changes([crew_row(10, 1, [(1, 20), (2, 20)])], users, "ACC"), ([], 0))


def result_user(user_id: int, steam_id: str):
    return SimpleNamespace(
        id=user_id, login=f"u{user_id}", nickname=f"P{user_id}", first_name="P", last_name=str(user_id), pilot_number=user_id,
        steam_id=steam_id, country=None, avatar_color="#000000", avatar_url=None, pilot_roles=[], show_pilot_roles=True,
        exclude_from_rer=False, rating=1000, game_ratings={}, sr=5.0, team_id=None,
    )


def result_crew(crew_id: int, number: int, user_ids: list[int]):
    members = [SimpleNamespace(user_id=user_id, status=CrewMemberStatus.accepted) for user_id in user_ids]
    return SimpleNamespace(id=crew_id, name=f"Crew {crew_id}", race_number=number, car_model="ks_ferrari", members=members)


def acsm_lap(car_id: int, guid: str, time: int, cuts: int = 0) -> dict:
    return {"CarId": car_id, "DriverGuid": guid, "DriverName": guid, "LapTime": time, "Sectors": [time // 3, time // 3, time - 2 * (time // 3)], "Cuts": cuts}


class AcsmImportTests(unittest.TestCase):
    def setUp(self):
        self.users = {"111": result_user(1, "111"), "222": result_user(2, "S222"), "333": result_user(3, "333")}
        self.race = SimpleNamespace(track="Monza", has_qualification=False)
        laps = [acsm_lap(0, "111", 90_000) for _ in range(6)] + [acsm_lap(0, "222", 91_000) for _ in range(4)]
        laps += [acsm_lap(1, "333", 92_000) for _ in range(9)] + [acsm_lap(1, "333", 89_000, cuts=2)]
        self.payload = {
            "Type": "RACE",
            "TrackName": "monza",
            "Cars": [
                {"CarId": 0, "Model": "ks_ferrari", "Driver": {"Guid": "222", "Name": "Two"}},
                {"CarId": 1, "Model": "ks_bmw", "Driver": {"Guid": "333", "Name": "Three"}},
            ],
            "Laps": laps,
            "Result": [{"CarId": 0, "DriverGuid": "222"}, {"CarId": 1, "DriverGuid": "333"}],
        }

    def test_a_driver_swap_is_read_lap_by_lap(self):
        crews = [result_crew(10, 7, [1, 2]), result_crew(20, 8, [3])]
        result = build_acsm_crew_results_payload(self.race, None, self.payload, crews, {10: "Alpha", 20: "Bravo"}, self.users)
        rows = {row["crew_id"]: row for row in result["rows"]}
        self.assertEqual(rows[10]["lap_count"], 10)
        self.assertEqual(rows[10]["finish_ms"], 6 * 90_000 + 4 * 91_000)
        self.assertEqual({driver["user_id"]: driver["laps"] for driver in rows[10]["drivers"]}, {1: 6, 2: 4})
        # A cut lap does not count as a best lap.
        self.assertEqual(rows[20]["best_lap_ms"], 92_000)
        self.assertEqual(rows[10]["crew_name"], "Alpha")
        shares = driver_shares(rows[10])
        self.assertEqual(shares[1], 1.0)
        self.assertAlmostEqual(shares[2], 0.8)

    def test_a_solo_race_gets_one_row_per_car(self):
        payload = dict(self.payload, Laps=[lap for lap in self.payload["Laps"] if lap["DriverGuid"] != "222"])
        result = build_acsm_results_payload(self.race, None, payload, self.users, lambda user: {"user_id": user.id, "nickname": user.nickname})
        rows = {row["user_id"]: row for row in result["rows"]}
        self.assertEqual(set(rows), {1, 3})
        self.assertEqual(rows[3]["lap_count"], 10)
        self.assertEqual(rows[3]["valid_laps"], 9)
        self.assertEqual(result["format"], "acsm")

    def test_a_solo_row_takes_the_number_and_car_of_the_registration(self):
        entries = {3: {"race_number": 77, "pilot_number": 77, "car_model": "BMW M4 GT3"}, 1: {"race_number": 5, "pilot_number": 5, "car_model": None}}
        result = build_acsm_results_payload(self.race, None, self.payload, self.users, lambda user: {"user_id": user.id, "race_number": 900}, entries)
        rows = {row["user_id"]: row for row in result["rows"]}
        self.assertEqual((rows[3]["race_number"], rows[3]["car_model"]), (77, "BMW M4 GT3"))
        # Without a car in the registration the file's one stays.
        self.assertEqual((rows[1]["race_number"], rows[1]["car_model"]), (5, "ks_ferrari"))

    def test_a_solo_race_is_counted_by_driver_not_by_slot(self):
        payload = dict(self.payload, Laps=[*self.payload["Laps"], acsm_lap(1, "111", 90_000)], Result=[{"CarId": 0, "DriverGuid": "222", "Disqualified": True}])
        result = build_acsm_results_payload(self.race, None, payload, self.users, lambda user: {"user_id": user.id})
        rows = {row["user_id"]: row for row in result["rows"]}
        self.assertEqual(len(result["rows"]), 3)
        self.assertEqual({user_id: row["lap_count"] for user_id, row in rows.items()}, {1: 7, 2: 4, 3: 10})
        self.assertIsNone(rows[2]["finish_ms"])
        self.assertEqual(rows[1]["finish_ms"], 7 * 90_000)
        by_slot = dict(self.payload, Result=[{"CarId": 1, "Disqualified": True}])
        rows = {row["user_id"]: row for row in build_acsm_results_payload(self.race, None, by_slot, self.users, lambda user: {"user_id": user.id})["rows"]}
        self.assertIsNone(rows[3]["finish_ms"])
        self.assertIsNotNone(rows[1]["finish_ms"])

    def test_a_team_race_gets_one_row_per_team_car(self):
        def team(team_id, number, guids):
            return {"entry": {"team_id": team_id, "team_name": f"Team {team_id}", "race_number": number, "car_model": "BMW M4 GT3"}, "guids": guids}

        qualification = dict(self.payload, Type="QUALIFY", Laps=[acsm_lap(0, "222", 88_000), acsm_lap(1, "333", 87_000)])
        stranger = [acsm_lap(2, "999", 95_000)]
        payload = dict(self.payload, Laps=[*self.payload["Laps"], *stranger])
        teams = [team(10, 7, {"111", "222"}), team(20, 8, {"333"})]
        result = build_acsm_team_results_payload(self.race, qualification, payload, self.users, lambda user: {"user_id": user.id, "team_id": 99, "race_number": 900}, teams)
        rows = {row.get("team_id"): row for row in result["rows"]}
        self.assertEqual(set(rows), {10, 20, None})
        self.assertEqual((rows[10]["lap_count"], rows[10]["user_id"], rows[10]["race_number"], rows[10]["team_name"]), (10, 1, 7, "Team 10"))
        self.assertEqual((rows[10]["qualification_position"], rows[20]["qualification_position"]), (2, 1))
        self.assertIsNone(rows[None]["user_id"])
        self.assertNotIn("crew_id", rows[10])

    def test_a_team_result_goes_to_a_driver_of_its_entry(self):
        team = {"entry": {"team_id": 10, "team_name": "Team 10", "race_number": 7}, "guids": {"222"}}
        # 111 drove more laps: first with an account but outside the entry, then unknown to the site.
        for users in (self.users, {"222": self.users["222"]}):
            result = build_acsm_team_results_payload(self.race, None, self.payload, users, lambda user: {"user_id": user.id}, [team])
            [row] = [row for row in result["rows"] if row.get("team_id") == 10]
            self.assertEqual((row["user_id"], row["player_id"], row["lap_count"]), (2, "222", 10))

    def test_a_qualifying_file_is_not_a_race(self):
        from fastapi import HTTPException

        with self.assertRaises(HTTPException):
            build_acsm_results_payload(self.race, None, dict(self.payload, Type="QUALIFY"), self.users, lambda user: {})


class LiveryTests(unittest.TestCase):
    def test_the_folder_name_is_kept_letter_for_letter(self):
        self.assertEqual(clean_livery("  00_My  Skin #46 "), "00_My  Skin #46")
        self.assertEqual(clean_livery("Красная линия"), "Красная линия")
        for empty in (None, "", "   "):
            self.assertIsNone(clean_livery(empty))

    def test_a_path_or_a_broken_name_is_refused(self):
        for value in ("skins\\my", "a/b", "a;b", "a\nb", 'a"b', "..", "x" * 161):
            with self.assertRaises(ValueError):
                clean_livery(value)

    def test_another_car_drops_the_old_livery(self):
        entry = SimpleNamespace(livery="old")
        self.assertEqual(livery_after_change(entry, {}, False), "old")
        self.assertIsNone(livery_after_change(entry, {}, True))
        self.assertEqual(livery_after_change(entry, {"livery": "new"}, True), "new")
        self.assertIsNone(livery_after_change(entry, {"livery": None}, False))

    def test_the_export_writes_it_as_the_skin(self):
        drivers = [{"steam_id": "1", "nickname": "A"}]
        text = render_entry_list([{"number": 1, "car": "ks_bmw", "livery": "My  Skin", "drivers": drivers}, {"number": 2, "car": "ks_bmw", "drivers": drivers}], {})
        self.assertIn("SKIN=My  Skin\n", text)
        self.assertIn("SKIN=\n", text)


class CrewStandingsTests(unittest.IsolatedAsyncioTestCase):
    async def test_a_once_approved_crew_stays_in_the_table_while_its_change_is_checked(self):
        def crew(crew_id, status, ever_approved):
            return SimpleNamespace(
                id=crew_id, name=f"Crew {crew_id}", name_key=None, race_number=crew_id, car_model=None,
                status=status, ever_approved=ever_approved, created_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
            )

        crews = [
            crew(1, TeamApplicationStatus.approved, True),
            crew(2, TeamApplicationStatus.pending, True),
            crew(3, TeamApplicationStatus.rejected, True),
            crew(4, TeamApplicationStatus.pending, False),
            crew(5, TeamApplicationStatus.rejected, True),
        ]
        stage = SimpleNamespace(
            status=RaceStatus.finished, scoring_system="f1", pole_bonus_enabled=False,
            results={"rows": [{"crew_id": 3, "position": 1, "drivers": []}]},
        )

        table, _ = await build_crew_standings(None, crews, [stage])

        # 3 scored before it was rejected; 5 never did, so it is not a table row.
        self.assertEqual(sorted(row["crew_id"] for row in table), [1, 2, 3])


class CompetingCrewTests(unittest.TestCase):
    def test_a_once_approved_crew_competes_while_its_change_is_checked(self):
        cases = [
            (TeamApplicationStatus.approved, True, True),
            (TeamApplicationStatus.pending, True, True),
            (TeamApplicationStatus.pending, False, False),
            (TeamApplicationStatus.rejected, True, False),
        ]
        for status, ever_approved, expected in cases:
            self.assertEqual(crew_competes(SimpleNamespace(status=status, ever_approved=ever_approved)), expected, (status, ever_approved))


class AcEntryListTests(unittest.TestCase):
    def test_a_crew_is_one_car_with_its_drivers_joined(self):
        drivers = [
            {"first_name": "Ann", "last_name": "One", "steam_id": "76561198000000001"},
            {"first_name": "Bob", "last_name": "Two;x", "steam_id": "76561198000000002"},
        ]
        text = render_entry_list(
            [{"name": "Viridian", "number": 10, "car": "BMW M4 GT3", "drivers": drivers}, {"name": None, "number": 28, "car": "ks_bmw_m4", "drivers": drivers[:1]}],
            {"bmw m4 gt3": SimpleNamespace(folder="lmgt3_bmw_m4_gt3")},
        )
        first, second = text.split("\n\n")
        self.assertEqual(first.splitlines(), [
            "[CAR_0]",
            "DRIVERNAME=Ann One;Bob Two x",
            "TEAM=Viridian 010",
            "GUID=76561198000000001;76561198000000002",
            "MODEL=lmgt3_bmw_m4_gt3",
            "SKIN=",
            "BALLAST=0",
            "SPECTATOR_MODE=0",
            "RESTRICTOR=0",
            "FIXED_SETUP=",
        ])
        self.assertIn("[CAR_1]\nDRIVERNAME=Ann One\nTEAM=028\n", second)
        self.assertIn("MODEL=ks_bmw_m4\n", second)

    def test_a_car_without_a_mod_folder_is_named_instead_of_exported_broken(self):
        with self.assertRaisesRegex(EntryListError, "BMW M4 GT3"):
            render_entry_list([{"name": None, "number": 1, "car": "BMW M4 GT3", "drivers": [{"steam_id": "1"}]}], {})


class AccCrewImportTests(unittest.TestCase):
    def test_laps_of_each_driver_come_from_the_lap_list(self):
        users = {"111": result_user(1, "111"), "222": result_user(2, "222")}
        race = SimpleNamespace(track="Monza", has_qualification=False)
        payload = {
            "sessionType": "R",
            "trackName": "monza",
            "sessionResult": {
                "leaderBoardLines": [
                    {
                        "car": {"carId": 1001, "raceNumber": 7, "carModel": 30, "drivers": [{"firstName": "A", "lastName": "One", "playerId": "S111"}, {"firstName": "B", "lastName": "Two", "playerId": "S222"}]},
                        "timing": {"totalTime": 1_000_000, "lapCount": 10, "bestLap": 99_000},
                        "driverTotalTimes": [700_000, 300_000],
                    }
                ]
            },
            "laps": [{"carId": 1001, "driverIndex": 0, "laptime": 100_000, "isValidForBest": True} for _ in range(7)]
            + [{"carId": 1001, "driverIndex": 1, "laptime": 99_000, "isValidForBest": True} for _ in range(3)],
        }
        result = build_acc_crew_results_payload(race, None, payload, [result_crew(10, 7, [1, 2])], {10: "Alpha"}, users)
        [row] = result["rows"]
        self.assertEqual(row["crew_id"], 10)
        self.assertEqual({driver["user_id"]: (driver["laps"], driver["best_lap_ms"]) for driver in row["drivers"]}, {1: (7, 100_000), 2: (3, 99_000)})
