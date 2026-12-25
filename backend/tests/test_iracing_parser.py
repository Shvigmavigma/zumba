import copy
import json
import unittest

from app.errors import CodedError
from app.iracing import ordered_times, parse_event_result
from tests.iracing_files import TEAM_EVENT, dump, event, rated, row, team, team_event


def parse(payload: dict) -> dict:
    return parse_event_result(dump(payload))


class IracingParserTest(unittest.TestCase):
    def rejects(self, code: str, content: bytes | dict, **params) -> None:
        with self.assertRaises(CodedError) as caught:
            parse_event_result(content if isinstance(content, bytes) else dump(content))
        self.assertEqual((caught.exception.code, caught.exception.params), (code, params))

    def test_real_team_race(self):
        result = parse_event_result(TEAM_EVENT.read_bytes())
        cars = result["cars"]
        self.assertEqual((len(cars), sum(len(car["drivers"]) for car in cars)), (59, 73))
        self.assertEqual(result["classes"], [{"class_id": 2708, "class_name": "GT3 Class", "cars": 59}])
        classified = [car for car in cars if not car["disqualified"]]
        self.assertEqual([car["finish_position"] for car in classified], sorted(car["finish_position"] for car in classified))
        self.assertEqual([car["finish_position"] for car in cars[-4:]], [35, 40, 44, 46])
        # iRacing's order comes back from laps and time alone.
        timed = [car for car in classified if car["finish_ms"] is not None]
        self.assertEqual(len(timed), 49)
        self.assertEqual(sorted(timed, key=lambda car: (-car["lap_count"], car["finish_ms"])), timed)
        self.assertEqual(len({(car["lap_count"], car["finish_ms"]) for car in timed}), 49)
        # Exact gaps on the leader's lap; 1/10000 s became ms.
        self.assertEqual([car["finish_ms"] - cars[0]["finish_ms"] for car in cars[:3]], [0, 17242, 79530])
        self.assertEqual((cars[0]["finish_ms"], cars[0]["best_lap_ms"], cars[0]["drivers"][0]["laps"]), (10_873_245, 120_198, 88))
        # The car's laps are the car's, whatever its drivers did.
        self.assertEqual([(car["lap_count"], sum(d["laps"] for d in car["drivers"])) for car in cars if car["lap_count"] != sum(d["laps"] for d in car["drivers"])], [(0, 87), (0, 8)])
        grid = sorted((car["qualification_position"], car["qualification_best_lap_ms"]) for car in cars if car["qualification_position"])
        self.assertEqual((len(grid), grid[0]), (40, (1, 119_833)))

    def test_estimates_that_disagree_with_the_order_move_as_little_as_possible(self):
        self.assertEqual(ordered_times([10, 20, 30]), [10, 20, 30])
        self.assertEqual(ordered_times([100, 50, 200]), [74, 75, 200])
        self.assertEqual(ordered_times([5, 5, 5]), [4, 5, 6])
        cars = parse(event(row(1, 10), row(2, 9, 1_000_000), row(3, 9, 900_000), row(4, 9, 950_000), row(5, 8, 900_000), row(6, 8, 900_000)))["cars"]
        self.assertEqual(sorted(cars, key=lambda car: (-car["lap_count"], car["finish_ms"])), cars)
        self.assertEqual([car["drivers"][0]["cust_id"] for car in cars], [1, 2, 3, 4, 5, 6])

    def test_order_survives_laps_that_do_not_follow_it(self):
        cars = parse(event(row(1, 10), row(2, 8), row(3, 9)))["cars"]
        self.assertEqual([(car["lap_count"], car.get("order_laps")) for car in cars], [(10, None), (8, None), (9, 8)])
        self.assertLess(cars[1]["finish_ms"], cars[2]["finish_ms"])

    def test_gaps_when_the_first_car_is_disqualified(self):
        cars = parse(event(row(1, 10, interval=0, reason="Disqualified"), row(2, 10, 901_000, interval=10_000), row(3, 10, 902_000, interval=25_000)))["cars"]
        self.assertEqual([car["drivers"][0]["cust_id"] for car in cars], [2, 3, 1])
        self.assertEqual((cars[1]["finish_ms"] - cars[0]["finish_ms"], cars[2]["finish_ms"]), (1500, None))

    def test_solo_file_and_order_at_the_bottom(self):
        result = parse(event(row(1, 5, interval=0), row(2, 3, reason="Disqualified"), row(3, 4, reason="Disqualified"), row(4, 0, reason="Disconnected"), qualifying=[row(4, 2, best=880_000), row(1, 2, best=890_000)]))
        self.assertEqual([car["row_id"] for car in result["cars"]], [1, 4, 3, 2])
        self.assertEqual([car["position"] for car in result["cars"]], [1, 2, 3, 4])
        self.assertEqual([(car["qualification_position"], car["qualification_best_lap_ms"]) for car in result["cars"][:3]], [(2, 89_000), (1, 88_000), (None, None)])
        self.assertIsNone(result["cars"][1]["best_lap_ms"])

    def test_classes_have_their_own_places_times_and_grid(self):
        result = parse(event(
            row(1, 10, interval=0), row(2, 9, 990_000, interval=0, class_id=2), row(3, 9, 1_000_000), row(4, 9, 995_000, interval=30_000, class_id=2),
            qualifying=[row(4, 2, best=950_000), row(1, 2, best=890_000), row(2, 2, best=960_000)],
        ))
        self.assertEqual([(car["row_id"], car["class_id"], car["position"], car["overall_position"]) for car in result["cars"]], [(1, 1, 1, 1), (3, 1, 2, 3), (2, 2, 1, 2), (4, 2, 2, 4)])
        self.assertEqual(result["cars"][3]["finish_ms"] - result["cars"][2]["finish_ms"], 3000)
        self.assertEqual([car["qualification_position"] for car in result["cars"]], [1, None, 2, 1])

    def test_files_that_are_not_one_race(self):
        self.rejects("iracing_invalid_json", b"{")
        self.rejects("iracing_invalid_json", b"\xff\xfe\x00")
        self.rejects("iracing_invalid_json", b"[" * 200_000)
        self.rejects("iracing_wrong_type", b"[]")
        self.rejects("iracing_wrong_type", {"type": "season", "data": {}})
        self.rejects("iracing_multiple_races", event(row(1, 5), extra_races=1), count=2)
        practice = event(row(1, 5))
        practice["data"]["session_results"][0].update(simsession_name="PRACTICE", simsession_type_name="Open Practice")
        self.rejects("iracing_no_race_session", practice)
        self.rejects("iracing_duplicate_driver", event(team(1, row(7, 2)), team(2, row(7, 3))), cust_id=7)

    def test_a_missing_or_broken_field_is_named(self):
        self.rejects("iracing_invalid_field", {"type": "event_result"}, field="data")
        self.rejects("iracing_invalid_field", {"type": "event_result", "data": {}}, field="data.session_results")
        base = "data.session_results[0].results"
        self.rejects("iracing_invalid_field", event(), field=base)
        for key in ("cust_id", "laps_complete", "average_lap", "class_interval", "best_lap_time", "reason_out", "car_class_id"):
            for value in ("text", None, True, 1.5, 10**400):
                broken = row(1, 5)
                broken[key] = 5 if key == "reason_out" else value
                self.rejects("iracing_invalid_field", event(broken), field=f"{base}[0].{key}")
        broken = team(1, row(7, 2))
        del broken["driver_results"][0]["cust_id"]
        self.rejects("iracing_invalid_field", event(broken), field=f"{base}[0].driver_results[0].cust_id")

    def test_sizes_no_event_has_are_refused(self):
        results = "data.session_results[0].results"
        self.assertEqual(parse(event(row(1, 10_000)))["cars"][0]["lap_count"], 10_000)
        self.rejects("iracing_invalid_field", event(row(1, 10_001)), field=f"{results}[0].laps_complete")
        self.rejects("iracing_invalid_field", event(*(row(index, 1) for index in range(1, 502))), field=results)
        self.rejects("iracing_invalid_field", event(row(1, 1), extra_races=50), field="data.session_results")
        crowd = [team(-car, *(row(car * 100 + index, 1) for index in range(21))) for car in range(1, 101)]
        self.rejects("iracing_invalid_field", event(*crowd), field=f"{results}.driver_results")
        self.rejects("iracing_invalid_field", event({**team(-1, row(1, 1)), "driver_results": []}), field=f"{results}[0].driver_results")

    def test_irating_and_licence(self):
        def standing(*values) -> tuple | None:
            found = parse(event(rated(row(1, 5), *values)))["cars"][0]["drivers"][0]["standing"]
            return found and tuple(found.values())

        self.assertEqual(standing(1583, 16, 453), (1583, "B", 4.53))
        levels = {level: standing(1, level, 0)[1] for level in (1, 4, 5, 8, 9, 12, 13, 17, 20, 21, 24, 25, 28)}
        self.assertEqual("".join(levels.values()), "RRDDCCBAAPPPP")
        self.assertEqual(standing(-1, 5, 250), (None, "D", 2.5))
        # Licence and safety rating come together or not at all; nonsense never refuses the file.
        for level, safety in ((-1, 250), (0, 250), (29, 250), (5, -1), ("5", 250), (True, 250), (5, 10**30)):
            self.assertEqual(standing(1500, level, safety), (1500, None, None))
        self.assertIsNone(standing())
        self.assertIsNone(standing(0, None, "x"))
        self.assertIsNone(parse(event(row(1, 5)))["cars"][0]["drivers"][0]["standing"])
        self.assertEqual([parse(event(row(1, 5), category=category))["license_category"] for category in ("Sports_Car", None)], ["Sports Car", None])

    def test_unknown_fields_and_ugly_names_do_no_harm(self):
        payload = event({**row(1, 5, name="A\x00\nB " + "x" * 500), "new_field": {"deep": [1]}})
        self.assertEqual(parse(payload)["cars"][0]["name"][:4], "A B ")
        self.assertEqual(len(parse(payload)["cars"][0]["name"]), 120)

    def test_the_fixture_holds_no_real_identity(self):
        payload = copy.deepcopy(team_event())
        text = json.dumps(payload)
        for word in ("livery", "helmet", "suit", "irating", "license", "country"):
            self.assertNotIn(word, text.lower())
        names = {item["display_name"] for session in payload["data"]["session_results"] for car in session["results"] for item in (car, *car["driver_results"])}
        self.assertTrue(all(name.startswith(("Team ", "Pilot ")) for name in names))


if __name__ == "__main__":
    unittest.main()
