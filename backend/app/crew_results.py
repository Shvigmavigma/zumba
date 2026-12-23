"""Results of crew races and the Assetto Corsa Server Manager (ACSM) import.

A crew result row describes one car: the crew's place, laps and race time,
plus ``drivers`` - who drove it, how many laps each and their own best lap.
The rating (app.services) gives every driver the crew's place in proportion
to how much they drove.

ACSM saves a session as the Assetto Corsa server's result JSON: ``Type``
(RACE / QUALIFY), ``TrackName``, ``Cars`` (CarId, Model, Driver), ``Laps``
(one per lap: DriverGuid, CarId, LapTime, Sectors, Cuts) and ``Result`` (per
entry: DriverGuid, CarId, BestLap, TotalTime, Disqualified). Laps carry the
driver of each lap, which is what a driver swap needs. Guid is the Steam ID.
"""

from __future__ import annotations

from collections.abc import Iterable

from fastapi import HTTPException

from app.crews import crew_driver_payload, member_for_user
from app.models import Crew, CrewMemberStatus, Race, User


SECTOR_COUNT = 3
ACSM_RACE_TYPES = {"RACE", "R"}
ACSM_QUALIFY_TYPES = {"QUALIFY", "QUALIFYING", "Q"}


# ---------------------------------------------------------------- shared


def normalize_steam_id(value) -> str:
    raw = str(value or "").strip()
    if raw.upper().startswith("S") and raw[1:].isdigit():
        return raw[1:]
    return raw


def crew_for_driver_ids(crews: Iterable[Crew], user_ids: Iterable[int]) -> Crew | None:
    """The crew most of these pilots belong to (any seat they ever held)."""
    counts: dict[int, tuple[int, Crew]] = {}
    for user_id in user_ids:
        for crew in crews:
            member = member_for_user(crew, user_id)
            if member is not None and member.status != CrewMemberStatus.queued:
                count, _ = counts.get(crew.id, (0, crew))
                counts[crew.id] = (count + 1, crew)
    if not counts:
        return None
    return max(counts.values(), key=lambda item: item[0])[1]


def crew_row_base(crew: Crew, names: dict[int, str], source: str) -> dict:
    name = names.get(crew.id, crew.name)
    return {
        "crew_id": crew.id,
        "crew_name": name,
        "driver_name": name,
        "race_number": crew.race_number,
        "car_model": crew.car_model,
        "source": source,
    }


def driver_entry(user: User | None, name: str | None, laps: int | None, drive_ms: int | None = None, best_lap_ms: int | None = None, best_sectors_ms=None, valid_laps=None) -> dict:
    entry = crew_driver_payload(user) if user is not None else {"user_id": None}
    entry.update(
        {
            "driver_name": name or (" ".join(filter(None, [user.first_name, user.last_name])) if user else None),
            "laps": laps,
            "drive_ms": drive_ms,
            "best_lap_ms": best_lap_ms,
        }
    )
    if best_sectors_ms is not None:
        entry["best_sectors_ms"] = best_sectors_ms
    if valid_laps is not None:
        entry["valid_laps"] = valid_laps
    return entry


def ensure_driver_in_crew(crew: Crew, user_id: int) -> None:
    member = member_for_user(crew, user_id)
    if member is None or member.status == CrewMemberStatus.queued:
        raise HTTPException(status_code=400, detail=f"Pilot is not in this crew: {user_id}")


# ---------------------------------------------------------------- manual


def build_manual_crew_results_payload(race: Race, rows, crews: list[Crew], names: dict[int, str], users: dict[int, User]) -> dict:
    crews_by_id = {crew.id: crew for crew in crews}
    qualification: dict[int, dict] = {}
    if race.has_qualification:
        values = [(index, row.crew_id, row.qualification_best_lap_ms) for index, row in enumerate(rows) if row.qualification_best_lap_ms is not None]
        for position, (_, crew_id, best) in enumerate(sorted(values, key=lambda item: (item[2], item[0])), start=1):
            qualification[crew_id] = {"position": position, "best_lap_ms": best}
    result_rows: list[dict] = []
    seen: set[int] = set()
    for row in rows:
        crew = crews_by_id.get(row.crew_id)
        if crew is None:
            raise HTTPException(status_code=400, detail=f"Crew is not registered for this race: {row.crew_id}")
        if row.crew_id in seen:
            raise HTTPException(status_code=400, detail=f"Duplicate crew in results: {row.crew_id}")
        seen.add(row.crew_id)
        drivers = []
        for driver in row.drivers:
            ensure_driver_in_crew(crew, driver.user_id)
            user = users.get(driver.user_id)
            if user is None:
                raise HTTPException(status_code=400, detail=f"Pilot is not found: {driver.user_id}")
            drivers.append(driver_entry(user, None, driver.laps, best_lap_ms=driver.best_lap_ms))
        result_rows.append(
            {
                **crew_row_base(crew, names, "crew_manual"),
                "finish_ms": row.finish_ms,
                "lap_count": row.lap_count,
                "best_lap_ms": row.best_lap_ms,
                "qualification_position": qualification.get(crew.id, {}).get("position"),
                "qualification_best_lap_ms": row.qualification_best_lap_ms,
                "drivers": drivers,
            }
        )
    return {
        "format": "crew_manual",
        "track": race.track,
        "qualification_enabled": race.has_qualification,
        "rows": result_rows,
    }


# ---------------------------------------------------------------- ACC


def acc_laps_by_driver(race_results: dict) -> dict[tuple[int, int], dict]:
    """(carId, driverIndex) -> laps driven and best valid lap, from the
    session's lap list."""
    by_driver: dict[tuple[int, int], dict] = {}
    for lap in race_results.get("laps") or []:
        if not isinstance(lap, dict):
            continue
        try:
            key = (int(lap.get("carId")), int(lap.get("driverIndex") or 0))
        except (TypeError, ValueError):
            continue
        item = by_driver.setdefault(key, {"laps": 0, "best_lap_ms": None})
        item["laps"] += 1
        laptime = lap.get("laptime")
        if lap.get("isValidForBest") and isinstance(laptime, (int, float)) and laptime > 0:
            item["best_lap_ms"] = int(laptime) if item["best_lap_ms"] is None else min(item["best_lap_ms"], int(laptime))
    return by_driver


def build_acc_crew_results_payload(
    race: Race,
    qualification_results: dict | None,
    race_results: dict,
    crews: list[Crew],
    names: dict[int, str],
    users_by_steam: dict[str, User],
) -> dict:
    from app.routers.races import acc_line_car_model, acc_line_has_activity, acc_line_race_number, acc_player_id, validate_acc_session

    if race.has_qualification and qualification_results is None:
        raise HTTPException(status_code=400, detail="Qualification results JSON is required for this race")
    if qualification_results is not None:
        validate_acc_session(qualification_results, "Q")
    validate_acc_session(race_results, "R")
    crews_by_number = {crew.race_number: crew for crew in crews if crew.race_number is not None}

    qualification_by_number: dict[int, dict] = {}
    if qualification_results is not None:
        lines = [line for line in qualification_results["sessionResult"]["leaderBoardLines"] if acc_line_has_activity(line)]
        for position, line in enumerate(lines, start=1):
            number = acc_line_race_number(line)
            if number is not None and number not in qualification_by_number:
                qualification_by_number[number] = {"position": position, "best_lap_ms": (line.get("timing") or {}).get("bestLap")}

    laps_by_driver = acc_laps_by_driver(race_results)
    rows: list[dict] = []
    for raw_position, line in enumerate(race_results["sessionResult"]["leaderBoardLines"], start=1):
        if not acc_line_has_activity(line):
            continue
        car = line.get("car") if isinstance(line.get("car"), dict) else {}
        car_id = car.get("carId")
        race_number = acc_line_race_number(line)
        timing = line.get("timing") or {}
        total_times = line.get("driverTotalTimes") if isinstance(line.get("driverTotalTimes"), list) else []
        drivers: list[dict] = []
        for index, driver in enumerate(car.get("drivers") or []):
            if not isinstance(driver, dict):
                continue
            player_id = normalize_steam_id(driver.get("playerId") or driver.get("playerID"))
            user = users_by_steam.get(player_id)
            lap_info = laps_by_driver.get((int(car_id), index)) if isinstance(car_id, int) else None
            drive_ms = total_times[index] if index < len(total_times) and isinstance(total_times[index], (int, float)) else None
            name = " ".join(str(driver.get(part) or "").strip() for part in ("firstName", "lastName")).strip()
            entry = driver_entry(user, name, lap_info["laps"] if lap_info else None, int(drive_ms) if drive_ms else None, lap_info["best_lap_ms"] if lap_info else None)
            entry["player_id"] = acc_player_id(player_id)
            drivers.append(entry)
        crew = crews_by_number.get(race_number) if race_number is not None else None
        if crew is None:
            crew = crew_for_driver_ids(crews, [driver["user_id"] for driver in drivers if driver.get("user_id")])
        finish_ms = timing.get("totalTime")
        base = crew_row_base(crew, names, "acc_crew") if crew is not None else {"crew_id": None, "crew_name": None, "driver_name": " / ".join(filter(None, (d.get("driver_name") for d in drivers))), "race_number": race_number, "source": "acc_crew"}
        qualification = qualification_by_number.get(race_number, {}) if race_number is not None else {}
        rows.append(
            {
                **base,
                "race_number": race_number if race_number is not None else base.get("race_number"),
                "car_model": acc_line_car_model(line),
                "finish_ms": int(finish_ms) if isinstance(finish_ms, (int, float)) else None,
                "lap_count": int(timing.get("lapCount") or 0),
                "best_lap_ms": timing.get("bestLap"),
                "qualification_position": qualification.get("position"),
                "qualification_best_lap_ms": qualification.get("best_lap_ms"),
                "raw_position": raw_position,
                "drivers": drivers,
            }
        )
    return {
        "format": "acc_crew",
        "track": race_results.get("trackName") or race.track,
        "qualification_enabled": race.has_qualification,
        "qualification": {"session_type": qualification_results.get("sessionType"), "raw": qualification_results} if qualification_results is not None else None,
        "race": {"session_type": race_results.get("sessionType"), "raw": race_results},
        "rows": rows,
    }


# ---------------------------------------------------------------- ACSM


def validate_acsm_session(payload: dict, expected: set[str]) -> None:
    if not isinstance(payload, dict) or not isinstance(payload.get("Laps"), list) or not isinstance(payload.get("Cars"), list):
        raise HTTPException(status_code=400, detail="Invalid ACSM result JSON: Cars and Laps are required")
    session_type = str(payload.get("Type") or "").strip().upper()
    if session_type and session_type not in expected:
        kind = "race" if expected is ACSM_RACE_TYPES else "qualifying"
        raise HTTPException(status_code=400, detail=f"Expected an ACSM {kind} result JSON")


def _number(value) -> float | None:
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def acsm_valid_lap(lap: dict) -> bool:
    time = _number(lap.get("LapTime"))
    return bool(time and time > 0 and int(lap.get("Cuts") or 0) == 0)


def summarize_acsm_laps(laps: list[dict], race_session: bool) -> dict:
    valid = [lap for lap in laps if acsm_valid_lap(lap)]
    timed = [_number(lap.get("LapTime")) for lap in laps if (_number(lap.get("LapTime")) or 0) > 0]
    sectors = []
    for index in range(SECTOR_COUNT):
        values = [
            int(lap["Sectors"][index])
            for lap in valid
            if isinstance(lap.get("Sectors"), list) and len(lap["Sectors"]) == SECTOR_COUNT and (_number(lap["Sectors"][index]) or 0) > 0
        ]
        sectors.append(min(values) if values else None)
    return {
        "laps": len(laps),
        "total_ms": int(sum(timed)) if race_session and timed else None,
        "best_lap_ms": int(min(_number(lap["LapTime"]) for lap in valid)) if valid else None,
        "best_sectors_ms": sectors if any(value is not None for value in sectors) else None,
        "valid_laps": len(valid),
    }


def parse_acsm_session(payload: dict, race_session: bool) -> dict[int, dict]:
    """CarId -> the car's model, its laps and each of its drivers' laps."""
    cars: dict[int, dict] = {}
    for car in payload.get("Cars") or []:
        if not isinstance(car, dict) or not isinstance(car.get("CarId"), int):
            continue
        driver = car.get("Driver") if isinstance(car.get("Driver"), dict) else {}
        cars[car["CarId"]] = {"model": car.get("Model"), "laps": [], "drivers": {}, "disqualified": False, "names": {}}
        guid = normalize_steam_id(driver.get("Guid"))
        if guid:
            cars[car["CarId"]]["names"][guid] = driver.get("Name")
    for lap in payload.get("Laps") or []:
        if not isinstance(lap, dict) or not isinstance(lap.get("CarId"), int):
            continue
        car = cars.setdefault(lap["CarId"], {"model": lap.get("CarModel"), "laps": [], "drivers": {}, "disqualified": False, "names": {}})
        car["laps"].append(lap)
        guid = normalize_steam_id(lap.get("DriverGuid"))
        if guid:
            car["drivers"].setdefault(guid, []).append(lap)
            car["names"].setdefault(guid, lap.get("DriverName"))
    for entry in payload.get("Result") or []:
        if not isinstance(entry, dict) or not isinstance(entry.get("CarId"), int) or entry["CarId"] not in cars:
            continue
        car = cars[entry["CarId"]]
        guid = normalize_steam_id(entry.get("DriverGuid"))
        if guid:
            car["names"].setdefault(guid, entry.get("DriverName"))
        if entry.get("Disqualified"):
            car["disqualified"] = True
    for car in cars.values():
        car["summary"] = summarize_acsm_laps(car["laps"], race_session)
        car["driver_summaries"] = {guid: summarize_acsm_laps(laps, race_session) for guid, laps in car["drivers"].items()}
    return cars


def acsm_steam_ids(*payloads: dict | None) -> set[str]:
    ids: set[str] = set()
    for payload in payloads:
        if not isinstance(payload, dict):
            continue
        for lap in payload.get("Laps") or []:
            if isinstance(lap, dict) and (guid := normalize_steam_id(lap.get("DriverGuid"))):
                ids.add(guid)
        for car in payload.get("Cars") or []:
            driver = car.get("Driver") if isinstance(car, dict) and isinstance(car.get("Driver"), dict) else {}
            if guid := normalize_steam_id(driver.get("Guid")):
                ids.add(guid)
    return ids


def acsm_session_meta(payload: dict | None) -> dict | None:
    if payload is None:
        return None
    return {"session_type": payload.get("Type"), "track": payload.get("TrackName"), "track_config": payload.get("TrackConfig")}


def acsm_qualification_by_driver(qualification_results: dict | None) -> dict[str, dict]:
    if qualification_results is None:
        return {}
    best: dict[str, int] = {}
    sectors: dict[str, list] = {}
    for car in parse_acsm_session(qualification_results, race_session=False).values():
        for guid, summary in car["driver_summaries"].items():
            if summary["best_lap_ms"] is not None and (guid not in best or summary["best_lap_ms"] < best[guid]):
                best[guid] = summary["best_lap_ms"]
                sectors[guid] = summary["best_sectors_ms"]
    ordered = sorted(best.items(), key=lambda item: item[1])
    return {guid: {"position": position, "best_lap_ms": lap, "best_sectors_ms": sectors.get(guid)} for position, (guid, lap) in enumerate(ordered, start=1)}


def acsm_drivers(payload: dict) -> list[dict]:
    """A solo race driver by driver, in the file's order: a pilot who came back
    in another slot is one result, two pilots who shared a slot are two."""
    drivers: dict[str, dict] = {}
    for car_id, car in parse_acsm_session(payload, race_session=True).items():
        owner = next(iter(car["names"]), "")
        for lap in car["laps"]:
            guid = normalize_steam_id(lap.get("DriverGuid")) or owner
            driver = drivers.setdefault(
                guid or f"car-{car_id}",
                {"guid": guid, "name": car["names"].get(guid) or lap.get("DriverName"), "model": car["model"], "laps": [], "cars": set()},
            )
            driver["cars"].add(car_id)
            driver["laps"].append(lap)
    disqualified: set[str] = set()
    for entry in payload.get("Result") or []:
        if not isinstance(entry, dict) or not entry.get("Disqualified"):
            continue
        guid = normalize_steam_id(entry.get("DriverGuid"))
        # An entry without a Steam ID names its slot only: everybody who drove it.
        disqualified.update([guid] if guid else [key for key, driver in drivers.items() if entry.get("CarId") in driver["cars"]])
    return [{**driver, "disqualified": key in disqualified, "summary": summarize_acsm_laps(driver["laps"], True)} for key, driver in drivers.items()]


def acsm_result_row(car: dict, guid: str, name: str | None, pilot: dict, entry: dict, quali: dict, source: str) -> dict:
    """``entry``: what the registration says (number, car, team); it wins over
    the pilot's profile and over the file, which names cars by their folders."""
    summary = car["summary"]
    row = {
        **pilot,
        "driver_name": name or pilot.get("driver_name"),
        "player_id": guid,
        "car_model": car["model"],
        "finish_ms": None if car["disqualified"] else summary["total_ms"],
        "lap_count": summary["laps"],
        "best_lap_ms": summary["best_lap_ms"],
        "best_sectors_ms": summary["best_sectors_ms"],
        "valid_laps": summary["valid_laps"],
        "qualification_position": quali.get("position"),
        "qualification_best_lap_ms": quali.get("best_lap_ms"),
        "qualification_best_sectors_ms": quali.get("best_sectors_ms"),
        "disqualified": car["disqualified"] or None,
        "source": source,
        **{key: value for key, value in entry.items() if value is not None},
    }
    return {key: value for key, value in row.items() if value is not None or key in {"finish_ms", "user_id"}}


def build_acsm_results_payload(
    race: Race,
    qualification_results: dict | None,
    race_results: dict,
    users_by_steam: dict[str, User],
    pilot_data,
    entries: dict[int, dict] | None = None,
) -> dict:
    """Solo race: one row per driver. ``pilot_data(user)`` gives the pilot
    fields a result row carries (the races router's manual row data),
    ``entries`` the number and car each user registered with."""
    if qualification_results is not None:
        validate_acsm_session(qualification_results, ACSM_QUALIFY_TYPES)
    validate_acsm_session(race_results, ACSM_RACE_TYPES)
    qualification = acsm_qualification_by_driver(qualification_results)
    rows: list[dict] = []
    for driver in acsm_drivers(race_results):
        user = users_by_steam.get(driver["guid"])
        pilot = pilot_data(user) if user is not None else {"user_id": None}
        entry = (entries or {}).get(user.id, {}) if user is not None else {}
        rows.append(acsm_result_row(driver, driver["guid"], driver["name"], pilot, entry, qualification.get(driver["guid"], {}), "acsm"))
    return {
        "format": "acsm",
        "track": race_results.get("TrackName") or race.track,
        "qualification_enabled": qualification_results is not None,
        "qualification": acsm_session_meta(qualification_results),
        "race": acsm_session_meta(race_results),
        "rows": rows,
    }


def build_acsm_team_results_payload(
    race: Race,
    qualification_results: dict | None,
    race_results: dict,
    users_by_steam: dict[str, User],
    pilot_data,
    teams: list[dict],
) -> dict:
    """Team race: one row per car, as in an ACC team race. The row is the
    team's and names its entered driver who drove the most laps. ``teams``: what each
    team registered with (``entry``) and its drivers' Steam IDs (``guids``)."""
    if qualification_results is not None:
        validate_acsm_session(qualification_results, ACSM_QUALIFY_TYPES)
    validate_acsm_session(race_results, ACSM_RACE_TYPES)

    def team_of(guids: Iterable[str]) -> dict | None:
        guids = list(guids)
        best = max(teams, key=lambda team: sum(guid in team["guids"] for guid in guids), default=None)
        return best if best is not None and any(guid in best["guids"] for guid in guids) else None

    qualification: dict[int, dict] = {}
    if qualification_results is not None:
        for car in parse_acsm_session(qualification_results, race_session=False).values():
            team = team_of(car["drivers"])
            summary = car["summary"]
            if team is None or summary["best_lap_ms"] is None:
                continue
            known = qualification.get(team["entry"]["team_id"])
            if known is None or summary["best_lap_ms"] < known["best_lap_ms"]:
                qualification[team["entry"]["team_id"]] = {"best_lap_ms": summary["best_lap_ms"], "best_sectors_ms": summary["best_sectors_ms"]}
        for position, quali in enumerate(sorted(qualification.values(), key=lambda item: item["best_lap_ms"]), start=1):
            quali["position"] = position

    rows: list[dict] = []
    for car in parse_acsm_session(race_results, race_session=True).values():
        if not car["laps"]:
            continue
        team = team_of([*car["drivers"], *car["names"]])
        # Somebody outside the entry does not get the team's result, whatever they drove.
        drivers = {key: laps for key, laps in car["drivers"].items() if team is None or key in team["guids"]}
        guid = max(drivers, key=lambda key: len(drivers[key])) if drivers else next((key for key in car["names"] if team is None or key in team["guids"]), "")
        entry = team["entry"] if team is not None else {}
        user = users_by_steam.get(guid)
        pilot = pilot_data(user) if user is not None else {"user_id": None}
        rows.append(acsm_result_row(car, guid, car["names"].get(guid), pilot, entry, qualification.get(entry.get("team_id"), {}), "acsm_team"))
    return {
        "format": "acsm_team",
        "track": race_results.get("TrackName") or race.track,
        "qualification_enabled": qualification_results is not None,
        "qualification": acsm_session_meta(qualification_results),
        "race": acsm_session_meta(race_results),
        "rows": rows,
    }


def build_acsm_crew_results_payload(
    race: Race,
    qualification_results: dict | None,
    race_results: dict,
    crews: list[Crew],
    names: dict[int, str],
    users_by_steam: dict[str, User],
) -> dict:
    """Crew race: one row per car, the drivers and their laps from the lap list."""
    if qualification_results is not None:
        validate_acsm_session(qualification_results, ACSM_QUALIFY_TYPES)
    validate_acsm_session(race_results, ACSM_RACE_TYPES)
    qualification_cars: dict[int, dict] = {}
    if qualification_results is not None:
        for car in parse_acsm_session(qualification_results, race_session=False).values():
            user_ids = [users_by_steam[guid].id for guid in car["drivers"] if guid in users_by_steam]
            crew = crew_for_driver_ids(crews, user_ids)
            best = car["summary"]["best_lap_ms"]
            if crew is not None and best is not None and (crew.id not in qualification_cars or best < qualification_cars[crew.id]["best_lap_ms"]):
                qualification_cars[crew.id] = {"best_lap_ms": best}
        for position, crew_id in enumerate(sorted(qualification_cars, key=lambda key: qualification_cars[key]["best_lap_ms"]), start=1):
            qualification_cars[crew_id]["position"] = position

    rows: list[dict] = []
    for car_id, car in parse_acsm_session(race_results, race_session=True).items():
        if not car["laps"]:
            continue
        drivers = []
        for guid, summary in car["driver_summaries"].items():
            user = users_by_steam.get(guid)
            entry = driver_entry(user, car["names"].get(guid), summary["laps"], summary["total_ms"], summary["best_lap_ms"], summary["best_sectors_ms"], summary["valid_laps"])
            entry["player_id"] = guid
            drivers.append(entry)
        crew = crew_for_driver_ids(crews, [driver["user_id"] for driver in drivers if driver.get("user_id")])
        summary = car["summary"]
        base = (
            crew_row_base(crew, names, "acsm_crew")
            if crew is not None
            else {"crew_id": None, "crew_name": None, "driver_name": " / ".join(filter(None, (d.get("driver_name") for d in drivers))), "source": "acsm_crew"}
        )
        quali = qualification_cars.get(crew.id, {}) if crew is not None else {}
        rows.append(
            {
                **base,
                "car_model": car["model"] or base.get("car_model"),
                "finish_ms": None if car["disqualified"] else summary["total_ms"],
                "lap_count": summary["laps"],
                "best_lap_ms": summary["best_lap_ms"],
                "qualification_position": quali.get("position"),
                "qualification_best_lap_ms": quali.get("best_lap_ms"),
                "disqualified": car["disqualified"] or None,
                "drivers": drivers,
            }
        )
    return {
        "format": "acsm_crew",
        "track": race_results.get("TrackName") or race.track,
        "qualification_enabled": qualification_results is not None,
        "qualification": acsm_session_meta(qualification_results),
        "race": acsm_session_meta(race_results),
        "rows": rows,
    }
