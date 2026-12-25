"""iRacing results: the preview of an exported file and its import into a race.

The file is read by app.iracing; here its drivers are matched to accounts, its
cars to crews, and the rows are built. The preview and the import do the same
work, so the import never trusts what a preview showed. The contract is in
docs/iracing-api.md.
"""

import re
from collections import Counter
from datetime import datetime

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.crew_results import crew_row_base, driver_entry
from app.crews import accepted_members, crew_display_names, load_event_crews, load_race_crews, pilot_brief
from app.db import get_session
from app.deps import require_moder_plus
from app.errors import CodedError
from app.iracing import parse_event_result
from app.iracing_ids import ensure_iracing_id_free, pending_iracing_id
from app.models import Crew, Race, User
from app.rate_limit import limiter
from app.routers.races import ensure_can_manage_race, finish_with_results, get_manual_result_pilots, get_registration_rows, update_time_based_status
from app.routers.users import add_moderation_history
from app.schemas import RaceRead


router = APIRouter()

MAX_FILE_MB = 10
DURATION_TOLERANCE_MINUTES = 15
# Words that say nothing about which track it is.
TRACK_FILLER = {"autodromo", "circuit", "international", "motor", "nazionale", "park", "race", "raceway", "racing", "ring", "speedway", "track"}


class PilotLink(BaseModel):
    cust_id: int
    user_id: int
    # The pilot drove under another ID: the link is for this race, the account stays as it is.
    race_only: bool = False


class CrewLink(BaseModel):
    row_id: int
    crew_id: int | None


class IracingLinks(BaseModel):
    pilots: list[PilotLink] = Field(default_factory=list, max_length=500)
    crews: list[CrewLink] = Field(default_factory=list, max_length=500)


def parse_links(value: str | None) -> IracingLinks:
    try:
        links = IracingLinks.model_validate_json(value) if value and value.strip() else IracingLinks()
    except ValidationError as exc:
        raise CodedError(400, "iracing_invalid_links", "The manual links are not valid") from exc
    for used in ([link.cust_id for link in links.pilots], [link.user_id for link in links.pilots], [link.row_id for link in links.crews]):
        if len(set(used)) != len(used):
            raise CodedError(400, "iracing_invalid_links", "The manual links are not valid")
    return links


async def read_file(file: UploadFile) -> bytes:
    content = await file.read(MAX_FILE_MB * 1024 * 1024 + 1)
    if len(content) > MAX_FILE_MB * 1024 * 1024:
        raise CodedError(413, "iracing_file_too_large", "The file is too large", max_mb=MAX_FILE_MB)
    return content


async def ensure_importable_race(session: AsyncSession, race_id: int, user: User, lock: bool = False) -> Race:
    stmt = select(Race).where(Race.id == race_id)
    race = await session.scalar(stmt.with_for_update() if lock else stmt)
    if race is None:
        raise HTTPException(status_code=404, detail="Race not found")
    ensure_can_manage_race(user, race, "upload simulator results to")
    update_time_based_status(race)
    if race.game != "iRacing":
        raise CodedError(400, "iracing_wrong_game", "iRacing results can only be uploaded for iRacing races")
    if race.championship_id is not None:
        raise CodedError(400, "iracing_championship_not_supported", "iRacing import does not support championship stages")
    if race.is_team_event:
        raise CodedError(400, "iracing_team_event_not_supported", "iRacing import does not support team races")
    return race


class RaceImport:
    """A file put against a race: who drove what, and what came of it."""

    def __init__(self, race: Race, result: dict):
        self.race = race
        self.result = result
        self.cars: list[dict] = result["cars"]
        # Pilots entered in the race; in a crew race, the accepted members of its crews.
        self.entrants: dict[int, User] = {}
        self.race_numbers: dict[int, int] = {}
        self.crews: dict[int, Crew] = {}
        self.crew_names: dict[int, str] = {}
        self.accounts: dict[int, User] = {}
        # cust_id -> account, for the links a moderator made by hand
        self.linked: dict[int, User] = {}
        self.race_only: set[int] = set()
        self.car_crews: dict[int, int] = {}
        self.manual_cars: set[int] = set()
        self.warnings: list[dict] = []

    def warn(self, code: str, **params) -> None:
        self.warnings.append({"code": code, "params": params})

    def account(self, driver: dict) -> User | None:
        return self.linked.get(driver["cust_id"]) or self.accounts.get(driver["cust_id"])

    def standing(self, driver: dict) -> dict:
        """The driver's iRating and licence for the row of an account. Not of
        another ID (race_only) and not of a person the site does not know."""
        known = driver["standing"] and self.account(driver) and driver["cust_id"] not in self.race_only
        return {"iracing": driver["standing"]} if known else {}

    def solo_driver(self, car: dict) -> dict:
        return max(car["drivers"], key=lambda driver: driver["laps"])

    def shown_drivers(self, car: dict) -> list[dict]:
        return car["drivers"] if self.race.is_crew_event else [self.solo_driver(car)]

    def is_entered(self, car: dict, user: User) -> bool:
        """Entered in the race; in a crew race, in the crew of this very car."""
        if not self.race.is_crew_event:
            return user.id in self.entrants
        crew = self.crews.get(self.car_crews.get(car["row_id"]))
        return crew is not None and any(member.user_id == user.id for member in accepted_members(crew))

    def driver_unrated_reason(self, car: dict, driver: dict) -> str | None:
        user = self.account(driver)
        if user is None:
            return "not_linked"
        return None if self.is_entered(car, user) else "not_registered"

    def car_unrated_reason(self, car: dict) -> str | None:
        if not car["lap_count"]:
            return "no_laps"
        if self.race.is_crew_event:
            return None if car["row_id"] in self.car_crews else "no_crew"
        return self.driver_unrated_reason(car, self.solo_driver(car))

    def absent_ids(self) -> list[int]:
        """Entered pilots (or crews) the file does not have."""
        if self.race.is_crew_event:
            return [crew_id for crew_id in self.crews if crew_id not in self.car_crews.values()]
        present = {user.id for car in self.cars if (user := self.account(self.solo_driver(car)))}
        return [user_id for user_id in self.entrants if user_id not in present]


async def match_pilots(session: AsyncSession, plan: RaceImport, links: list[PilotLink]) -> None:
    cust_ids = {driver["cust_id"] for car in plan.cars for driver in car["drivers"]}
    # The entrants are loaded already: an ID approved since then must show in them too.
    stmt = select(User).where(User.iracing_id.in_([str(cust_id) for cust_id in cust_ids])).execution_options(populate_existing=True)
    accounts = (await session.scalars(stmt)).all()
    plan.accounts = {int(user.iracing_id): user for user in accounts}
    for link in links:
        if link.cust_id not in cust_ids or link.cust_id <= 0:
            raise CodedError(400, "iracing_link_unknown_driver", "The driver is not in the file", cust_id=link.cust_id)
        user = plan.entrants.get(link.user_id)
        if user is None:
            raise CodedError(400, "iracing_link_not_registered", "Pilot is not registered for this race", user_id=link.user_id)
        iracing_id = str(link.cust_id)
        if user.iracing_id == iracing_id:
            continue
        other = user.iracing_id or pending_iracing_id(user)
        if link.race_only:
            if user.id in {account.id for account in accounts}:
                raise CodedError(409, "iracing_pilot_twice", "The pilot is in the file under their own iRacing Customer ID", cust_id=link.cust_id, user_id=user.id, iracing_id=other)
            plan.race_only.add(link.cust_id)
        elif other not in (None, iracing_id):
            raise CodedError(409, "iracing_link_conflict", "The account has another iRacing Customer ID", cust_id=link.cust_id, user_id=user.id, iracing_id=other)
        # Nothing is saved for one race, so somebody's unconfirmed request does not matter.
        await ensure_iracing_id_free(session, iracing_id, user.id, include_pending=not link.race_only)
        plan.linked[link.cust_id] = user


def match_crews(plan: RaceImport, links: list[CrewLink]) -> None:
    """The crew of each car: the moderator's choice, or the crew most of the
    car's pilots are accepted in (then the one that drove more)."""
    crew_of = {member.user_id: crew.id for crew in plan.crews.values() for member in accepted_members(crew)}
    row_ids = {car["row_id"] for car in plan.cars}
    for link in links:
        if link.row_id not in row_ids:
            raise CodedError(400, "iracing_link_unknown_car", "The car is not in the file", row_id=link.row_id)
        plan.manual_cars.add(link.row_id)
        if link.crew_id is None:
            continue
        if link.crew_id not in plan.crews:
            raise CodedError(400, "iracing_link_unknown_crew", "The crew does not start in this race", crew_id=link.crew_id)
        if link.crew_id in plan.car_crews.values():
            raise CodedError(409, "iracing_crew_twice", "The crew is linked to two cars", crew_id=link.crew_id)
        plan.car_crews[link.row_id] = link.crew_id

    claims: dict[int, list[tuple[tuple[int, int], int]]] = {}
    for car in plan.cars:
        pilots, laps = Counter(), Counter()
        for driver in car["drivers"]:
            user = plan.account(driver)
            if user is not None and user.id in crew_of:
                pilots[crew_of[user.id]] += 1
                laps[crew_of[user.id]] += driver["laps"]
        if len(pilots) > 1:
            plan.warn("crew_conflict", row_id=car["row_id"], crew_ids=sorted(pilots))
        if pilots and car["row_id"] not in plan.manual_cars:
            best = max(pilots, key=lambda crew_id: (pilots[crew_id], laps[crew_id]))
            claims.setdefault(best, []).append(((pilots[best], laps[best]), car["row_id"]))
    for crew_id, cars in claims.items():
        manual_car = next((row_id for row_id, linked in plan.car_crews.items() if linked == crew_id), None)
        if len(cars) > 1 or manual_car is not None:
            plan.warn("crew_in_two_cars", crew_id=crew_id, row_ids=[*([manual_car] if manual_car is not None else []), *(row_id for _, row_id in cars)])
        if manual_car is None:
            plan.car_crews[max(cars, key=lambda claim: claim[0])[1]] = crew_id


def track_words(value: str | None) -> set[str]:
    return {word for word in re.findall(r"\w{4,}", (value or "").casefold()) if word not in TRACK_FILLER}


async def add_warnings(session: AsyncSession, plan: RaceImport) -> None:
    race, result = plan.race, plan.result
    for car in plan.cars:
        for driver in plan.shown_drivers(car):
            user = plan.account(driver)
            if user is None:
                plan.warn("driver_not_linked", row_id=car["row_id"], cust_id=driver["cust_id"], name=driver["name"])
            elif not plan.is_entered(car, user):
                plan.warn("driver_not_registered", row_id=car["row_id"], cust_id=driver["cust_id"], user_id=user.id)
    if result["track"] and not track_words(race.track) & track_words(f"{result['track']} {result['track_config'] or ''}"):
        plan.warn("track_mismatch", file_track=result["track"], race_track=race.track)
    if race.race_session_start_time and race.race_session_end_time and result["duration_ms"]:
        start, end = (datetime.combine(datetime.min, value) for value in (race.race_session_start_time, race.race_session_end_time))
        race_minutes = int((end - start).total_seconds() // 60) % (24 * 60)
        file_minutes = round(result["duration_ms"] / 60_000)
        if abs(race_minutes - file_minutes) > DURATION_TOLERANCE_MINUTES:
            plan.warn("duration_mismatch", file_minutes=file_minutes, race_minutes=race_minutes)
    if result["subsession_id"] is not None:
        loaded = await session.execute(
            select(Race.id, Race.name).where(Race.id != race.id, Race.results["iracing"]["subsession_id"].astext == str(result["subsession_id"]))
        )
        for race_id, race_name in loaded.all():
            plan.warn("subsession_already_loaded", race_id=race_id, race_name=race_name)


async def plan_import(session: AsyncSession, race: Race, content: bytes, links: IracingLinks) -> RaceImport:
    plan = RaceImport(race, parse_event_result(content))
    if race.is_crew_event:
        plan.crews = {crew.id: crew for crew in await load_race_crews(session, race)}
        plan.crew_names = crew_display_names(await load_event_crews(session, race.id))
        plan.entrants = {member.user_id: member.user for crew in plan.crews.values() for member in accepted_members(crew) if member.user}
    else:
        shared = [car["row_id"] for car in plan.cars if sum(driver["laps"] > 0 for driver in car["drivers"]) > 1]
        if shared:
            raise CodedError(400, "iracing_team_file_in_solo_race", "Several drivers shared a car: this needs a crew race", row_ids=shared)
        for registration, user in await get_registration_rows(session, race.id):
            plan.entrants[user.id] = user
            plan.race_numbers[user.id] = registration.pilot_number
    await match_pilots(session, plan, links.pilots)
    if race.is_crew_event:
        match_crews(plan, links.crews)
    elif links.crews:
        raise CodedError(400, "iracing_invalid_links", "The manual links are not valid")
    await add_warnings(session, plan)
    return plan


def entrant_name(user: User) -> str:
    return " ".join(filter(None, [user.first_name, user.last_name])) or user.nickname


def preview_payload(plan: RaceImport) -> dict:
    result, crew_event = plan.result, plan.race.is_crew_event
    present = {user.id for car in plan.cars for driver in car["drivers"] if (user := plan.account(driver))}

    def driver_payload(car: dict, driver: dict) -> dict:
        user = plan.account(driver)
        return {
            **{key: driver[key] for key in ("cust_id", "name", "laps", "best_lap_ms")},
            "user": pilot_brief(user),
            "match": None if user is None else "manual" if driver["cust_id"] in plan.linked else "iracing_id",
            "registered": user is not None and plan.is_entered(car, user),
            "unrated_reason": plan.driver_unrated_reason(car, driver),
        }

    def car_payload(car: dict) -> dict:
        crew_id = plan.car_crews.get(car["row_id"])
        keys = ("row_id", "name", "car_model", "class_id", "class_name", "position", "overall_position", "lap_count", "finish_ms", "best_lap_ms", "reason_out", "disqualified")
        return {
            **{key: car[key] for key in keys},
            "unrated_reason": plan.car_unrated_reason(car),
            "crew": {"id": crew_id, "name": plan.crew_names.get(crew_id)} if crew_id is not None else None,
            "crew_match": "manual" if car["row_id"] in plan.manual_cars else "auto" if crew_id is not None else None,
            "drivers": [driver_payload(car, driver) for driver in plan.shown_drivers(car)],
        }

    crew_of = {member.user_id: crew.id for crew in plan.crews.values() for member in accepted_members(crew)}
    return {
        **{key: result[key] for key in ("subsession_id", "track", "track_config", "start_time", "duration_ms", "classes")},
        "is_crew_event": crew_event,
        "rows": [car_payload(car) for car in plan.cars],
        "missing": [
            {
                "user_id": None if crew_event else absent,
                "crew_id": absent if crew_event else None,
                "name": plan.crew_names.get(absent) if crew_event else entrant_name(plan.entrants[absent]),
            }
            for absent in plan.absent_ids()
        ],
        "pilot_candidates": [
            {"user_id": user.id, "name": entrant_name(user), "crew_id": crew_of.get(user.id), "iracing_id": user.iracing_id or pending_iracing_id(user)}
            for user in plan.entrants.values()
            if user.id not in present
        ],
        "crew_candidates": [{"crew_id": crew_id, "name": plan.crew_names.get(crew_id)} for crew_id in plan.crews],
        "warnings": plan.warnings,
    }


def crew_drivers(plan: RaceImport, car: dict) -> list[dict]:
    drivers = []
    for driver in car["drivers"]:
        user = plan.account(driver)
        entry = driver_entry(user, None if user else driver["name"], driver["laps"], best_lap_ms=driver["best_lap_ms"])
        entry["qualification_best_lap_ms"] = driver["qualification_best_lap_ms"]
        entry.update(plan.standing(driver))
        if reason := plan.driver_unrated_reason(car, driver):
            entry["unrated_reason"] = reason
        drivers.append(entry)
    crew = plan.crews.get(plan.car_crews.get(car["row_id"]))
    # A member who drove another car is listed there only: a penalty costs one car its time.
    drove = {user.id for other in plan.cars for driver in other["drivers"] if (user := plan.account(driver))}
    absent = [member.user for member in accepted_members(crew) if member.user_id not in drove] if crew is not None else []
    return drivers + [{**driver_entry(user, None, 0), "status": "missing"} for user in absent]


async def build_results(session: AsyncSession, plan: RaceImport) -> dict:
    race, crew_event = plan.race, plan.race.is_crew_event
    source = "iracing_crew" if crew_event else "iracing"
    matched = {user.id for car in plan.cars if not crew_event and (user := plan.account(plan.solo_driver(car)))}
    pilots = {} if crew_event else await get_manual_result_pilots(session, matched | set(plan.entrants))

    def pilot_row(user_id: int) -> dict:
        number = plan.race_numbers.get(user_id)
        return {**pilots[user_id], **({"pilot_number": number, "race_number": number} if number is not None else {})}

    def owner(car: dict) -> dict:
        """Whose row it is: a crew, a pilot, or a name from the file."""
        if crew_event:
            crew = plan.crews.get(plan.car_crews.get(car["row_id"]))
            base = crew_row_base(crew, plan.crew_names, source) if crew else {"crew_id": None, "crew_name": None, "driver_name": car["name"]}
            return {**base, "drivers": crew_drivers(plan, car)}
        driver = plan.solo_driver(car)
        user = plan.account(driver)
        return {**pilot_row(user.id), **plan.standing(driver)} if user is not None else {"user_id": None, "driver_name": driver["name"] or car["name"]}

    rows = []
    for car in plan.cars:
        row = owner(car)
        row.update({key: car[key] for key in ("class_id", "class_name", "overall_position", "finish_ms", "lap_count", "best_lap_ms", "qualification_position", "qualification_best_lap_ms")})
        row["car_model"] = car["car_model"] or row.get("car_model")
        row["source"] = source
        row["time_estimated"] = car["finish_ms"] is not None
        if "order_laps" in car:
            row["order_laps"] = car["order_laps"]
        if car["disqualified"]:
            row["disqualified"] = True
        if reason := plan.car_unrated_reason(car):
            row["unrated_reason"] = reason
        rows.append(row)
    for absent in plan.absent_ids():
        if crew_event:
            crew = plan.crews[absent]
            row = {**crew_row_base(crew, plan.crew_names, source), "drivers": [{**driver_entry(member.user, None, 0), "status": "missing"} for member in accepted_members(crew)]}
        else:
            row = {**pilot_row(absent), "source": source}
        rows.append({**row, "class_id": None, "class_name": None, "finish_ms": None, "lap_count": 0, "status": "missing"})
    return {
        "format": source,
        # The site's own track name: the file's leaves out the layout, and the track records go by it.
        "track": race.track,
        "qualification_enabled": plan.result["has_qualification"],
        "iracing": {key: plan.result[key] for key in ("subsession_id", "license_category")},
        "classes": [{"class_id": item["class_id"], "class_name": item["class_name"]} for item in plan.result["classes"]],
        "rows": rows,
    }


def save_links(session: AsyncSession, plan: RaceImport, moderator: User) -> None:
    """A link made by hand confirms the ID, as approving the pilot's request would."""
    for cust_id, user in plan.linked.items():
        if cust_id in plan.race_only:
            continue
        add_moderation_history(session, user, "profile", "approved", moderator.id, snapshot={"iracing_id": str(cust_id)})
        user.iracing_id = str(cust_id)
        waiting = {field: value for field, value in (user.pending_profile_changes or {}).items() if field != "iracing_id"}
        user.pending_profile_changes = waiting or None


@router.post("/{race_id}/results/iracing/preview")
@limiter.limit("20/minute")
async def preview_iracing_results(
    race_id: int,
    request: Request,
    file: UploadFile = File(...),
    links: str | None = Form(default=None),
    user: User = Depends(require_moder_plus),
    session: AsyncSession = Depends(get_session),
):
    race = await ensure_importable_race(session, race_id, user)
    plan = await plan_import(session, race, await read_file(file), parse_links(links))
    payload = preview_payload(plan)
    await session.rollback()
    return payload


@router.post("/{race_id}/results/iracing", response_model=RaceRead)
@limiter.limit("10/minute")
async def upload_iracing_results(
    race_id: int,
    request: Request,
    file: UploadFile = File(...),
    links: str | None = Form(default=None),
    user: User = Depends(require_moder_plus),
    session: AsyncSession = Depends(get_session),
):
    race = await ensure_importable_race(session, race_id, user, lock=True)
    plan = await plan_import(session, race, await read_file(file), parse_links(links))
    save_links(session, plan, user)
    return await finish_with_results(session, race, await build_results(session, plan))
