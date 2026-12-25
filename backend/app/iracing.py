"""Reading an iRacing ``event_result`` export. Pure functions, no database.

A team file has a row per car (``team_id``) with its drivers in
``driver_results``, also when there is only one; a solo file has the driver's
``cust_id`` on the row itself. Times are in 1/10000 s, ``-1`` means no value,
positions start at zero. Only cars on the class leader's lap have an interval,
so every other race time is estimated from the average lap.
"""

from __future__ import annotations

import json
from itertools import accumulate, groupby

from app.errors import CodedError


MAX_NAME_LENGTH = 120
# Beyond any real value; keeps a broken file from reaching the database or float math.
MAX_NUMBER = 10**12
# Far above any event; an average lap times the laps must stay a number JSON can carry.
MAX_LAPS = 10_000
MAX_SESSIONS = 50
MAX_CARS = 500
MAX_DRIVERS = 2000
REASON_DISQUALIFIED = "disqualified"
MAX_IRATING = 100_000
# Four licence levels each: 1-4 rookie, 5-8 D ... 21-28 pro and pro/world championship.
LICENSE_CLASSES = "RDCBAPP"


def to_ms(value: int | None) -> int | None:
    return (value + 5) // 10 if value is not None and value > 0 else None


def invalid_field(path: str) -> CodedError:
    return CodedError(400, "iracing_invalid_field", f"iRacing result has no valid field: {path}", field=path)


def number(item: dict, key: str, path: str, required: bool = True, minimum: int = -MAX_NUMBER, maximum: int = MAX_NUMBER) -> int | None:
    value = item.get(key)
    if value is None and not required:
        return None
    if not isinstance(value, int) or isinstance(value, bool) or not minimum <= value <= maximum:
        raise invalid_field(f"{path}.{key}")
    return value


def words(item: dict, key: str) -> str | None:
    """A name from the file: printable, one line, of a sane length."""
    value = item.get(key)
    if not isinstance(value, str):
        return None
    return " ".join("".join(char if char.isprintable() else " " for char in value).split())[:MAX_NAME_LENGTH] or None


def items(item: dict, key: str, path: str, maximum: int = MAX_CARS) -> list[tuple[str, dict]]:
    value = item.get(key)
    if not isinstance(value, list) or len(value) > maximum:
        raise invalid_field(f"{path}.{key}")
    for index, child in enumerate(value):
        if not isinstance(child, dict):
            raise invalid_field(f"{path}.{key}[{index}]")
    return [(f"{path}.{key}[{index}]", child) for index, child in enumerate(value)]


def best_qualifying_lap(item: dict, path: str) -> int | None:
    laps = [to_ms(number(item, key, path, required=False)) for key in ("best_qual_lap_time", "best_lap_time")]
    return min((lap for lap in laps if lap is not None), default=None)


def car_row_id(row: dict, path: str) -> int:
    return number(row, "team_id" if isinstance(row.get("driver_results"), list) else "cust_id", path)


def car_drivers(row: dict, path: str) -> list[tuple[str, dict]]:
    return items(row, "driver_results", path) if isinstance(row.get("driver_results"), list) else [(path, row)]


def driver_standing(driver: dict) -> dict | None:
    """iRating and licence after the race. For show only: a value that is
    missing or makes no sense is left out and never refuses the file."""

    def known(key: str, low: int, high: int) -> int | None:
        value = driver.get(key)
        return value if isinstance(value, int) and not isinstance(value, bool) and low <= value <= high else None

    irating = known("newi_rating", 1, MAX_IRATING)
    level = known("new_license_level", 1, 4 * len(LICENSE_CLASSES))
    safety = known("new_sub_level", 0, 999)
    licensed = level is not None and safety is not None
    if irating is None and not licensed:
        return None
    return {
        "irating": irating,
        "license_class": LICENSE_CLASSES[(level - 1) // 4] if licensed else None,
        "safety_rating": safety / 100 if licensed else None,
    }


def parse_car(row: dict, path: str) -> dict:
    if row.get("driver_results") == []:
        raise invalid_field(f"{path}.driver_results")
    drivers = [
        {
            "cust_id": number(driver, "cust_id", driver_path),
            "name": words(driver, "display_name"),
            "laps": number(driver, "laps_complete", driver_path, minimum=0, maximum=MAX_LAPS),
            "best_lap_ms": to_ms(number(driver, "best_lap_time", driver_path, required=False)),
            "standing": driver_standing(driver),
        }
        for driver_path, driver in car_drivers(row, path)
    ]
    reason_out = words(row, "reason_out")
    if reason_out is None:
        raise invalid_field(f"{path}.reason_out")
    return {
        "row_id": car_row_id(row, path),
        "name": words(row, "display_name") or " / ".join(filter(None, (driver["name"] for driver in drivers))) or None,
        "car_model": words(row, "car_name"),
        "class_id": number(row, "car_class_id", path),
        "class_name": words(row, "car_class_name") or words(row, "car_class_short_name"),
        "finish_position": number(row, "finish_position", path, minimum=0),
        "lap_count": number(row, "laps_complete", path, minimum=0, maximum=MAX_LAPS),
        "average_lap": number(row, "average_lap", path),
        "class_interval": number(row, "class_interval" if "class_interval" in row else "interval", path),
        "best_lap_ms": to_ms(number(row, "best_lap_time", path)),
        "reason_out": reason_out,
        "disqualified": reason_out.casefold() == REASON_DISQUALIFIED,
        "drivers": drivers,
    }


def ordered_times(estimates: list[int]) -> list[int]:
    """The nearest strictly growing times: the largest shift is as small as it can be."""
    level = [value - index for index, value in enumerate(estimates)]
    highest_before = list(accumulate(level, max))
    lowest_after = list(accumulate(reversed(level), min))[::-1]
    return [(high + low) // 2 + index for index, (high, low) in enumerate(zip(highest_before, lowest_after))]


def estimate_times(cars: list[dict]) -> None:
    """Give the classified cars of one class, best first, a ``finish_ms`` that
    the site's order (more laps, then less time) sorts the way iRacing did."""
    if not cars:
        return

    def average_time(car: dict) -> int | None:
        lap = car["average_lap"] if car["average_lap"] > 0 else (car["best_lap_ms"] or 0) * 10
        return to_ms(lap * car["lap_count"])

    # iRacing sorts by laps itself; if a file does not, the row is sorted as if it had the laps of the car ahead.
    for car, laps in zip(cars, accumulate((car["lap_count"] for car in cars), min)):
        if laps != car["lap_count"]:
            car["order_laps"] = laps
    leader = cars[0]
    leader_time = average_time(leader) or 0
    for laps, group in groupby(cars, key=lambda car: car.get("order_laps", car["lap_count"])):
        group = list(group)
        estimates: list[int] = []
        for car in group:
            if car is leader:
                time = leader_time
            elif laps == leader["lap_count"]:
                # Intervals count from the first car of the class, which may be a disqualified one.
                interval = car["class_interval"] - max(0, leader["class_interval"]) if car["class_interval"] >= 0 else None
                time = leader_time + (max(0, interval) + 5) // 10 if interval is not None else None
            else:
                time = average_time(car)
            estimates.append(time if time is not None else (estimates[-1] if estimates else 0))
        for car, time in zip(group, ordered_times(estimates)):
            car["finish_ms"] = time


def parse_qualification(sessions: list[tuple[str, dict]], cars: list[dict]) -> bool:
    """Add the best qualifying laps to the race's cars and drivers, and the grid place in the class."""
    car_laps: dict[int, int] = {}
    driver_laps: dict[int, int] = {}

    def keep(laps: dict[int, int], key: int, lap: int | None) -> None:
        if lap is not None:
            laps[key] = min(lap, laps.get(key, lap))

    for path, session in sessions:
        for row_path, row in items(session, "results", path):
            keep(car_laps, car_row_id(row, row_path), best_qualifying_lap(row, row_path))
            for driver_path, driver in car_drivers(row, row_path):
                keep(driver_laps, number(driver, "cust_id", driver_path), best_qualifying_lap(driver, driver_path))
    places: dict[int, int] = {}
    for car in sorted(cars, key=lambda car: car_laps.get(car["row_id"], MAX_NUMBER)):
        lap = car_laps.get(car["row_id"])
        car["qualification_best_lap_ms"] = lap
        car["qualification_position"] = None
        if lap is not None:
            places[car["class_id"]] = car["qualification_position"] = places.get(car["class_id"], 0) + 1
        for driver in car["drivers"]:
            driver["qualification_best_lap_ms"] = driver_laps.get(driver["cust_id"])
    return bool(sessions)


def parse_event_result(content: bytes) -> dict:
    """The race of an export: its cars best first, with places in the class,
    race times in ms and the best laps. Raises a CodedError for a file that is
    not a single race."""
    try:
        payload = json.loads(content)
    except (ValueError, RecursionError) as exc:
        raise CodedError(400, "iracing_invalid_json", "The file is not valid JSON") from exc
    if not isinstance(payload, dict) or payload.get("type") != "event_result":
        raise CodedError(400, "iracing_wrong_type", "The file is not an iRacing event result")
    data = payload.get("data")
    if not isinstance(data, dict):
        raise invalid_field("data")

    sessions = items(data, "session_results", "data", MAX_SESSIONS)

    def session_type(session: dict) -> str:
        return f"{words(session, 'simsession_type_name') or ''} {words(session, 'simsession_name') or ''}".casefold()

    qualifying = [item for item in sessions if "qualif" in session_type(item[1])]
    race_sessions = [
        item
        for item in sessions
        if item not in qualifying and any(word in (words(item[1], "simsession_type_name") or "").casefold() for word in ("race", "heat"))
    ]
    if not race_sessions:
        raise CodedError(400, "iracing_no_race_session", "The iRacing result has no race session")
    if len(race_sessions) > 1:
        raise CodedError(400, "iracing_multiple_races", "Results with several races are not supported", count=len(race_sessions))

    path, race = race_sessions[0]
    cars = [parse_car(row, row_path) for row_path, row in items(race, "results", path)]
    if not cars:
        raise invalid_field(f"{path}.results")
    seen: set[int] = set()
    for driver in (driver for car in cars for driver in car["drivers"]):
        if driver["cust_id"] in seen:
            raise CodedError(400, "iracing_duplicate_driver", "A driver is in the results twice", cust_id=driver["cust_id"])
        seen.add(driver["cust_id"])
    if len(seen) > MAX_DRIVERS:
        raise invalid_field(f"{path}.results.driver_results")
    if len({car["row_id"] for car in cars}) != len(cars):
        raise invalid_field(f"{path}.results.team_id")

    cars.sort(key=lambda car: car["finish_position"])
    has_qualification = parse_qualification(qualifying, cars)
    # The classes in the order of their best car; in a class the cars that finished, those without a lap, the disqualified.
    classes = {car["class_id"]: car["class_name"] for car in cars}
    ordered: list[dict] = []
    for class_id in classes:
        members = [car for car in cars if car["class_id"] == class_id]
        classified = [car for car in members if car["lap_count"] and not car["disqualified"]]
        estimate_times(classified)
        disqualified = sorted((car for car in members if car["disqualified"]), key=lambda car: -car["lap_count"])
        members = [*classified, *(car for car in members if not car["lap_count"] and not car["disqualified"]), *disqualified]
        for place, car in enumerate(members, start=1):
            car["position"] = place
            car["overall_position"] = car["finish_position"] + 1
            car.setdefault("finish_ms", None)
        ordered += members

    track = data.get("track") if isinstance(data.get("track"), dict) else {}
    return {
        "subsession_id": number(data, "subsession_id", "data", required=False),
        "track": words(track, "track_name"),
        "track_config": words(track, "config_name"),
        "start_time": words(data, "start_time"),
        "license_category": (words(data, "license_category") or "").replace("_", " ") or None,
        "duration_ms": max((car["finish_ms"] or 0 for car in ordered if car["position"] == 1), default=0) or None,
        "has_qualification": has_qualification,
        "classes": [{"class_id": class_id, "class_name": name, "cars": sum(car["class_id"] == class_id for car in ordered)} for class_id, name in classes.items()],
        "cars": ordered,
    }
