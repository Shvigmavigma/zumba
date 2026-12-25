"""iRacing files for the tests: the anonymised export of a real team race and a builder of small made-up ones."""

import json
from pathlib import Path


TEAM_EVENT = Path(__file__).with_name("fixtures") / "iracing_team_event.json"


def team_event() -> dict:
    return json.loads(TEAM_EVENT.read_text(encoding="utf-8"))


def row(cust_id: int, laps: int, average: int = 900_000, interval: int = -1, reason: str = "Running", class_id: int = 1, best: int | None = None, name: str | None = None) -> dict:
    """A row of a solo file; ``average``, ``interval`` and ``best`` in 1/10000 s."""
    return {
        "cust_id": cust_id,
        "display_name": name or f"Driver {cust_id}",
        "laps_complete": laps,
        "average_lap": average if laps else 0,
        "interval": interval,
        "class_interval": interval,
        "best_lap_time": (best or average - 10_000) if laps else -1,
        "reason_out": reason,
        "car_class_id": class_id,
        "car_class_name": f"Class {class_id}",
        "car_name": f"Car {class_id}",
    }


def rated(driver: dict, irating: int = -1, level: int = -1, safety: int = -1) -> dict:
    """The driver with the iRating and the licence of after the race; ``-1`` as iRacing writes no value."""
    return {**driver, "newi_rating": irating, "new_license_level": level, "new_sub_level": safety}


def team(team_id: int, *drivers: dict, **changes) -> dict:
    """A row of a team file: the car's laps are its drivers' unless given."""
    laps = changes.pop("laps", sum(driver["laps_complete"] for driver in drivers))
    first = drivers[0]
    car = row(0, laps, max(driver["average_lap"] for driver in drivers), first["interval"], first["reason_out"], first["car_class_id"], name=f"Team {team_id}")
    del car["cust_id"]
    return {**car, "team_id": team_id, **changes, "driver_results": [{**driver, "team_id": team_id} for driver in drivers]}


def event(*rows: dict, qualifying: list[dict] | None = None, subsession_id: int = 500, extra_races: int = 0, category: str | None = None) -> dict:
    """The rows best first."""
    results = [{**item, "finish_position": index} for index, item in enumerate(rows)]
    sessions = [{"simsession_number": 0, "simsession_name": "RACE", "simsession_type_name": "Race", "results": results}] * (1 + extra_races)
    if qualifying is not None:
        sessions.insert(0, {"simsession_number": -1, "simsession_name": "QUALIFY", "simsession_type_name": "Lone Qualifying", "results": qualifying})
    return {
        "type": "event_result",
        "data": {
            "subsession_id": subsession_id,
            "license_category": category,
            "track": {"track_name": "Sebring International Raceway", "config_name": "International"},
            "session_results": sessions,
        },
    }


def dump(payload: dict) -> bytes:
    return json.dumps(payload).encode()
