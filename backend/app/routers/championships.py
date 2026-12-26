from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from sqlalchemy.orm.attributes import set_committed_value

from app.ac_entrylist import livery_after_change
from app.db import get_session
from app.deps import get_optional_user, require_moder_plus, require_pilot_plus
from app.models import (
    Championship,
    ChampionshipRegistration,
    ChampionshipScoringSystem,
    RACE_GAMES,
    Race,
    RaceRegistration,
    RaceStatus,
    Role,
    Team,
    TeamApplicationStatus,
    TeamRaceRegistration,
    User,
    UserStatus,
)
from app.pilot_numbers import allocate_profile_numbers, apply_pilot_number_assignments
from app.rate_limit import limiter
from app.race_assets import RACE_ASSET_GAMES, asset_track_id, assets_for_game, get_race_assets
from app.race_videos import remove_race_video_file
from app.pilot_roles import pilot_roles_payload
from app.schemas import (
    validate_event_format,
    ChampionshipApplyRequest,
    ChampionshipCarUpdate,
    ChampionshipCreate,
    ChampionshipParticipantAdd,
    ChampionshipRead,
    ChampionshipRegistrationModeration,
    ChampionshipStageAdd,
    ChampionshipStageUpdate,
    ChampionshipUpdate,
)
from app.services import has_classes, is_disqualified, pilot_result_rows, result_rows
from app.crews import crew_competes, crew_display_names, load_event_crews


router = APIRouter()

FIA_POINTS = {1: 25, 2: 18, 3: 15, 4: 12, 5: 10, 6: 8, 7: 6, 8: 4, 9: 2, 10: 1}
ENDURANCE_POINTS = {1: 38, 2: 27, 3: 23, 4: 18, 5: 15, 6: 12, 7: 9, 8: 6, 9: 3, 10: 2}


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def championship_status(championship: Championship, current_time: datetime | None = None) -> str:
    if not championship.is_published:
        return "draft"
    current = current_time or now_utc()
    registration_start = as_utc(championship.registration_start)
    registration_end = as_utc(championship.registration_end)
    championship_start = as_utc(championship.championship_start)
    championship_end = as_utc(championship.championship_end)
    if registration_start <= current <= registration_end:
        return "registration_open"
    if championship_start <= current <= championship_end:
        return "active"
    if current > championship_end:
        return "finished"
    return "upcoming"


def update_stage_time_status(stage: Race) -> bool:
    if stage.status == RaceStatus.not_started and as_utc(stage.datetime_start) <= now_utc():
        stage.status = RaceStatus.ongoing
        return True
    return False


def can_manage_championship(user: User | None) -> bool:
    return user is not None and user.role in {Role.admin, Role.moder} and user.status == UserStatus.active


def score_for_position(system: ChampionshipScoringSystem, position: int, participant_count: int) -> int:
    if system == ChampionshipScoringSystem.fia:
        return FIA_POINTS.get(position, 0)
    if system == ChampionshipScoringSystem.endurance:
        return ENDURANCE_POINTS.get(position, 0)
    return max(0, participant_count - position + 2)


def user_payload(user: User, team_name: str | None = None, team_abbreviation: str | None = None) -> dict:
    return {
        "id": user.id,
        "login": user.login,
        "nickname": user.nickname,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "pilot_number": user.pilot_number,
        "country": user.country,
        "sr": float(user.sr),
        "rating": int(round(float(user.rating))),
        "rating_race_count": int(user.rating_race_count or 0),
        "game_ratings": user.game_ratings or {},
        "team_id": user.team_id,
        "team_name": team_name,
        "team_abbreviation": team_abbreviation,
        "avatar_color": user.avatar_color,
        "avatar_url": user.avatar_url,
        "exclude_from_rer": user.exclude_from_rer,
        "games": user.games or [],
        "pilot_roles": pilot_roles_payload(user),
        "created_at": user.created_at,
    }


def race_registration_payload(registration: RaceRegistration, user: User, team_name: str | None = None, team_abbreviation: str | None = None) -> dict:
    data = user_payload(user, team_name, team_abbreviation)
    data.update(
        {
            "user_id": registration.user_id,
            "car_model": registration.car_model,
            "pilot_number": registration.pilot_number,
            "registered_at": registration.registered_at.isoformat(),
        }
    )
    return data


def public_team_registration_payload(registration: TeamRaceRegistration) -> dict:
    """Serialize team registrations without exposing driver Steam IDs."""
    data = {
        "id": registration.id,
        "race_id": registration.race_id,
        "team_id": registration.team_id,
        "team_name": registration.team.name if registration.team else None,
        "team_abbreviation": registration.team.abbreviation if registration.team else None,
        "team_avatar_color": registration.team.avatar_color if registration.team else None,
        "team_avatar_url": registration.team.avatar_url if registration.team else None,
        "car_model": registration.car_model,
        "race_number": registration.race_number,
        "drivers": [
            {key: value for key, value in driver.items() if key != "steam_id"}
            for driver in registration.drivers or []
        ],
        "registered_by": registration.registered_by,
        "registered_at": registration.registered_at,
        "updated_at": registration.updated_at,
    }
    return data


async def attach_registered_pilots(session: AsyncSession, races: list[Race]) -> None:
    race_ids = [race.id for race in races]
    if not race_ids:
        return
    grouped: dict[int, list[dict]] = {race_id: [] for race_id in race_ids}
    rows = (
        await session.execute(
            select(RaceRegistration, User, Team.name, Team.abbreviation)
            .join(User, User.id == RaceRegistration.user_id)
            .outerjoin(Team, Team.id == User.team_id)
            .where(RaceRegistration.race_id.in_(race_ids))
            .order_by(RaceRegistration.race_id, RaceRegistration.registered_at, RaceRegistration.id)
        )
    ).all()
    for registration, user, team_name, team_abbreviation in rows:
        grouped.setdefault(registration.race_id, []).append(race_registration_payload(registration, user, team_name, team_abbreviation))
    for race in races:
        set_committed_value(race, "registered_pilots", grouped.get(race.id, []))

    team_grouped: dict[int, list[dict]] = {race_id: [] for race_id in race_ids}
    team_rows = (
        await session.execute(
            select(TeamRaceRegistration)
            .options(selectinload(TeamRaceRegistration.team))
            .where(TeamRaceRegistration.race_id.in_(race_ids))
            .order_by(TeamRaceRegistration.race_id, TeamRaceRegistration.registered_at, TeamRaceRegistration.id)
        )
    ).scalars().all()
    for registration in team_rows:
        team_grouped.setdefault(registration.race_id, []).append(public_team_registration_payload(registration))
    for race in races:
        set_committed_value(race, "team_registrations", team_grouped.get(race.id, []))


async def championship_registration_rows(session: AsyncSession, championship_id: int) -> list[tuple[ChampionshipRegistration, User, str | None, str | None]]:
    return (
        await session.execute(
            select(ChampionshipRegistration, User, Team.name, Team.abbreviation)
            .join(User, User.id == ChampionshipRegistration.user_id)
            .outerjoin(Team, Team.id == User.team_id)
            .where(ChampionshipRegistration.championship_id == championship_id)
            .order_by(ChampionshipRegistration.created_at, ChampionshipRegistration.id)
        )
    ).all()


def result_position(row: dict, fallback: int) -> int:
    value = row.get("position")
    try:
        position = int(value)
    except (TypeError, ValueError):
        return fallback
    return position if position > 0 else fallback


def build_standings(championship: Championship, stages: list[Race], registration_rows: list[tuple[ChampionshipRegistration, User, str | None, str | None]]) -> list[dict]:
    approved_users: dict[int, tuple[ChampionshipRegistration, User, str | None, str | None]] = {
        registration.user_id: (registration, user, team_name, team_abbreviation)
        for registration, user, team_name, team_abbreviation in registration_rows
        if registration.status == TeamApplicationStatus.approved
    }
    standings: dict[int, dict] = {}
    for user_id, (registration, user, team_name, team_abbreviation) in approved_users.items():
        standings[user_id] = {
            "user_id": user.id,
            "login": user.login,
            "first_name": user.first_name,
            "last_name": user.last_name,
            "nickname": user.nickname,
            "pilot_number": registration.pilot_number,
            "team_id": user.team_id,
            "team_name": team_name,
            "team_abbreviation": team_abbreviation,
            "avatar_color": user.avatar_color,
            "avatar_url": user.avatar_url,
            "exclude_from_rer": user.exclude_from_rer,
            "pilot_roles": pilot_roles_payload(user),
            "rating": int(round(float(user.rating))),
            "game_ratings": user.game_ratings or {},
            "sr": float(user.sr),
            "points": 0,
            "pole_points": 0,
            "starts": 0,
            "wins": 0,
            "second_places": 0,
            "third_places": 0,
            "best_finish": None,
        }

    for stage in stages:
        if stage.status != RaceStatus.finished or stage.results is None:
            continue
        rows = [row for row in result_rows(stage.results) if row.get("user_id") in approved_users and row.get("status") != "missing"]
        rows.sort(key=lambda row: result_position(row, 9999))
        participant_count = len(rows)
        for fallback, row in enumerate(rows, start=1):
            user_id = int(row["user_id"])
            item = standings.get(user_id)
            if item is None:
                continue
            if is_disqualified(row, has_classes(stage.results)):
                item["starts"] += 1
                continue
            position = result_position(row, fallback)
            item["points"] += score_for_position(stage.scoring_system, position, participant_count)
            item["starts"] += 1
            if position == 1:
                item["wins"] += 1
            elif position == 2:
                item["second_places"] += 1
            elif position == 3:
                item["third_places"] += 1
            item["best_finish"] = position if item["best_finish"] is None else min(item["best_finish"], position)
            if stage.pole_bonus_enabled and row.get("qualification_position") == 1:
                item["points"] += 1
                item["pole_points"] += 1

    return sorted(
        standings.values(),
        key=lambda item: (
            -item["points"],
            -item["wins"],
            -item["second_places"],
            -item["third_places"],
            -item["pole_points"],
            item["best_finish"] or 9999,
            item["user_id"],
        ),
    )


def empty_standing_stats() -> dict:
    return {"points": 0, "pole_points": 0, "starts": 0, "wins": 0, "second_places": 0, "third_places": 0, "best_finish": None}


def add_standing_result(item: dict, stage: Race, row: dict, position: int, participant_count: int) -> None:
    if is_disqualified(row, has_classes(stage.results)):
        item["starts"] += 1
        return
    item["points"] += score_for_position(stage.scoring_system, position, participant_count)
    item["starts"] += 1
    if position == 1:
        item["wins"] += 1
    elif position == 2:
        item["second_places"] += 1
    elif position == 3:
        item["third_places"] += 1
    item["best_finish"] = position if item["best_finish"] is None else min(item["best_finish"], position)
    if stage.pole_bonus_enabled and row.get("qualification_position") == 1:
        item["points"] += 1
        item["pole_points"] += 1


def standing_sort_key(item: dict, tie_break) -> tuple:
    return (
        -item["points"],
        -item["wins"],
        -item["second_places"],
        -item["third_places"],
        -item["pole_points"],
        item["best_finish"] or 9999,
        tie_break,
    )


async def build_crew_standings(session: AsyncSession, crews: list, stages: list[Race]) -> tuple[list[dict], list[dict]]:
    """Crew championship: the crews' table, and the pilots' table where a pilot
    scores the crew's points of every stage they drove in."""
    names = crew_display_names(crews)
    crew_items: dict[int, dict] = {
        crew.id: {"crew_id": crew.id, "name": names.get(crew.id, crew.name), "race_number": crew.race_number, "car_model": crew.car_model, **empty_standing_stats()}
        for crew in crews
        # A change sends an approved crew back to moderation: its points must not leave the table meanwhile.
        if crew.status == TeamApplicationStatus.approved or crew.ever_approved
    }
    pilot_items: dict[int, dict] = {}
    for stage in stages:
        if stage.status != RaceStatus.finished or stage.results is None:
            continue
        rows = [row for row in result_rows(stage.results) if row.get("crew_id") is not None and row.get("status") != "missing"]
        rows.sort(key=lambda row: result_position(row, 9999))
        participant_count = len(rows)
        positions = {int(row["crew_id"]): result_position(row, fallback) for fallback, row in enumerate(rows, start=1)}
        for row in rows:
            item = crew_items.get(int(row["crew_id"]))
            if item is not None:
                add_standing_result(item, stage, row, positions[int(row["crew_id"])], participant_count)
        for row in pilot_result_rows(stage.results):
            if row.get("crew_id") is None or row.get("user_id") is None or row.get("status") == "missing":
                continue
            item = pilot_items.setdefault(int(row["user_id"]), empty_standing_stats())
            add_standing_result(item, stage, row, positions.get(int(row["crew_id"]), 9999), participant_count)
    users = {
        user.id: (user, team_name, team_abbreviation)
        for user, team_name, team_abbreviation in (
            await session.execute(
                select(User, Team.name, Team.abbreviation).outerjoin(Team, Team.id == User.team_id).where(User.id.in_(set(pilot_items)))
            )
        ).all()
    } if pilot_items else {}
    pilot_rows = []
    for user_id, stats in pilot_items.items():
        if user_id not in users:
            continue
        user, team_name, team_abbreviation = users[user_id]
        pilot_rows.append({**user_payload(user, team_name, team_abbreviation), "user_id": user.id, "exclude_from_rer": user.exclude_from_rer, **stats})
    rejected = {crew.id for crew in crews if crew.status == TeamApplicationStatus.rejected}
    return (
        sorted(
            (item for item in crew_items.values() if item["starts"] or item["crew_id"] not in rejected),
            key=lambda item: standing_sort_key(item, item["crew_id"]),
        ),
        sorted(pilot_rows, key=lambda item: standing_sort_key(item, item["user_id"])),
    )


async def ensure_championship_pilot_number_available(
    session: AsyncSession,
    championship_id: int,
    pilot_number: int,
    exclude_registration_id: int | None = None,
) -> None:
    stmt = select(ChampionshipRegistration.id).where(
        ChampionshipRegistration.championship_id == championship_id,
        ChampionshipRegistration.pilot_number == pilot_number,
        ChampionshipRegistration.status != TeamApplicationStatus.rejected,
    )
    if exclude_registration_id is not None:
        stmt = stmt.where(ChampionshipRegistration.id != exclude_registration_id)
    if await session.scalar(stmt):
        raise HTTPException(status_code=409, detail="Pilot number is already taken in this championship")


def cars_for_championship(championship: Championship, race_assets) -> list[str]:
    if championship.game not in RACE_ASSET_GAMES:
        return []
    class_names = {item.lower() for item in championship.classes}
    cars: list[str] = []
    seen: set[str] = set()
    for asset_class in assets_for_game(race_assets, championship.game).classes:
        if asset_class.name.lower() not in class_names:
            continue
        for car in asset_class.cars:
            key = car.lower()
            if key not in seen:
                seen.add(key)
                cars.append(car)
    return cars


def validate_championship_car(car_model: str | None, allowed_cars: list[str]) -> str:
    car = (car_model or "").strip()
    if not car:
        raise HTTPException(status_code=400, detail="Car is required")
    if allowed_cars and car.lower() not in {item.lower() for item in allowed_cars}:
        raise HTTPException(status_code=400, detail="Car is not allowed")
    return car


def set_registration_car(registration: ChampionshipRegistration, car_model: str, data: dict | None = None) -> None:
    registration.livery = livery_after_change(registration, data or {}, car_model != registration.car_model)
    registration.car_model = car_model


async def auto_register_to_stage(
    session: AsyncSession,
    stage: Race,
    user_id: int,
    car_model: str,
    pilot_number: int,
    update_number: bool = True,
) -> None:
    existing = await session.scalar(select(RaceRegistration).where(RaceRegistration.race_id == stage.id, RaceRegistration.user_id == user_id))
    if existing is not None:
        existing.car_model = car_model
        if update_number:
            existing.pilot_number = pilot_number
        return
    count = await session.scalar(select(func.count()).select_from(RaceRegistration).where(RaceRegistration.race_id == stage.id))
    if (count or 0) >= stage.max_pilots:
        raise HTTPException(status_code=409, detail=f"Stage {stage.name} is full")
    session.add(RaceRegistration(race_id=stage.id, user_id=user_id, car_model=car_model, pilot_number=pilot_number, registered_at=now_utc()))


async def sync_approved_participant(session: AsyncSession, championship: Championship, registration: ChampionshipRegistration) -> None:
    stages = list(
        (
            await session.scalars(
                select(Race).where(Race.championship_id == championship.id).order_by(Race.championship_round.asc(), Race.datetime_start.asc())
            )
        ).all()
    )
    car_model = (registration.car_model or "TBD").strip() or "TBD"
    registration.car_model = car_model
    for stage in stages:
        await auto_register_to_stage(session, stage, registration.user_id, car_model, registration.pilot_number)


async def remove_participant_from_stages(session: AsyncSession, championship_id: int, user_id: int) -> None:
    stage_ids = list((await session.scalars(select(Race.id).where(Race.championship_id == championship_id))).all())
    if not stage_ids:
        return
    registrations = (
        await session.scalars(
            select(RaceRegistration).where(RaceRegistration.race_id.in_(stage_ids), RaceRegistration.user_id == user_id)
        )
    ).all()
    for registration in registrations:
        await session.delete(registration)


def create_stage(
    championship: Championship,
    payload: ChampionshipStageAdd | None,
    round_number: int,
    creator_id: int,
    race_assets,
    allowed_cars: list[str] | None = None,
) -> Race:
    start = payload.datetime_start if payload else championship.championship_start
    name = (payload.name or f"{championship.name} R{round_number}").strip() if payload else f"{championship.name} R{round_number}"
    track = (payload.track or "TBA").strip() if payload else "TBA"
    server_link = (payload.server_link or "").strip() if payload else ""
    lmu_results_at = payload.lmu_results_at if payload else None
    if championship.game == "LMU" and lmu_results_at is None:
        lmu_results_at = start + timedelta(hours=2)
    primary_class = championship.classes[0] if championship.classes else "Championship"
    stage_class = (payload.car_class or primary_class).strip() if payload else primary_class
    track_id = asset_track_id(assets_for_game(race_assets, championship.game), track)
    return Race(
        name=name,
        description=championship.description,
        server_link=server_link,
        lmu_results_at=lmu_results_at,
        registration_start=start,
        datetime_start=start,
        datetime_end=start + timedelta(hours=2),
        max_pilots=500,
        car_class=stage_class or primary_class,
        track=track,
        track_id=track_id,
        mods_pack=[],
        allowed_cars=allowed_cars or [],
        status=RaceStatus.not_started,
        is_passed=False,
        results=None,
        rating_applied=False,
        video_url=None,
        video_filename=None,
        fan_vote_options=[],
        game=championship.game,
        has_qualification=payload.has_qualification if payload else True,
        scoring_system=payload.scoring_system if payload else championship.scoring_system,
        pole_bonus_enabled=payload.pole_bonus_enabled if payload else championship.pole_bonus_enabled,
        is_team_event=False if championship.is_crew_event else championship.is_team_event if payload is None or payload.is_team_event is None else payload.is_team_event,
        # A crew championship's stages take its crews; the format is set on the championship.
        is_crew_event=championship.is_crew_event,
        crew_max_pilots=championship.crew_max_pilots,
        championship_id=championship.id,
        championship_round=round_number,
        creator_id=creator_id,
        is_official=True,
        registered_pilots=[],
    )


async def sync_championship_settings_to_stages(session: AsyncSession, championship: Championship) -> None:
    stages = list((await session.scalars(select(Race).where(Race.championship_id == championship.id))).all())
    primary_class = championship.classes[0] if championship.classes else "Championship"
    race_assets = await get_race_assets(session)
    allowed_cars = cars_for_championship(championship, race_assets)
    for stage in stages:
        stage.description = championship.description
        stage.game = championship.game
        stage.is_crew_event = championship.is_crew_event
        stage.crew_max_pilots = championship.crew_max_pilots
        if championship.is_crew_event:
            stage.is_team_event = False
        stage.track_id = asset_track_id(assets_for_game(race_assets, championship.game), stage.track)
        if championship.game == "LMU":
            stage.car_class = stage.car_class or primary_class
            stage.allowed_cars = []
        else:
            stage.car_class = primary_class
            stage.allowed_cars = allowed_cars
        if championship.game == "LMU":
            stage.lmu_results_at = stage.lmu_results_at or stage.datetime_start
        else:
            stage.lmu_results_at = None
    registrations = (
        await session.scalars(
            select(ChampionshipRegistration).where(
                ChampionshipRegistration.championship_id == championship.id,
                ChampionshipRegistration.status == TeamApplicationStatus.approved,
            )
        )
    ).all()
    for registration in registrations:
        car_model = (registration.car_model or "TBD").strip() or "TBD"
        for stage in stages:
            await auto_register_to_stage(session, stage, registration.user_id, car_model, registration.pilot_number, update_number=False)


def validate_championship_dates(championship: Championship) -> None:
    if championship.registration_end <= championship.registration_start:
        raise HTTPException(status_code=400, detail="Registration end must be after registration start")
    if championship.registration_end >= championship.championship_start:
        raise HTTPException(status_code=400, detail="Registration must end before the championship starts")
    if championship.championship_end <= championship.championship_start:
        raise HTTPException(status_code=400, detail="Championship end must be after championship start")
    if championship.registration_end > championship.championship_end:
        raise HTTPException(status_code=400, detail="Registration must end before the championship ends")


async def serialize_championship(session: AsyncSession, championship: Championship, current_user: User | None = None) -> dict:
    stages = list(
        (
            await session.scalars(
                select(Race).where(Race.championship_id == championship.id).order_by(Race.championship_round.asc(), Race.datetime_start.asc())
            )
        ).all()
    )
    changed = False
    for stage in stages:
        changed = update_stage_time_status(stage) or changed
    if changed:
        await session.commit()
    await attach_registered_pilots(session, stages)
    registrations = await championship_registration_rows(session, championship.id)
    current_status = championship_status(championship)
    crew_standings: list[dict] = []
    crew_pilot_standings: list[dict] | None = None
    crew_count = 0
    if championship.is_crew_event:
        crews = await load_event_crews(session, None, championship.id)
        crew_count = sum(1 for crew in crews if crew_competes(crew))
        crew_standings, crew_pilot_standings = await build_crew_standings(session, crews, stages)
    my_registration = next((registration for registration, _, _, _ in registrations if registration.user_id == current_user.id), None) if current_user else None
    participant_count = sum(1 for registration, _, _, _ in registrations if registration.status == TeamApplicationStatus.approved)
    pending_count = sum(1 for registration, _, _, _ in registrations if registration.status == TeamApplicationStatus.pending)
    public_registrations = [
        {
            "id": registration.id,
            "championship_id": registration.championship_id,
            "user_id": registration.user_id,
            "status": registration.status,
            "car_model": registration.car_model,
            "livery": registration.livery,
            "pilot_number": registration.pilot_number,
            "created_at": registration.created_at,
            "updated_at": registration.updated_at,
            "resolved_at": registration.resolved_at,
            "resolved_by": registration.resolved_by,
            "user": user_payload(user, team_name, team_abbreviation),
        }
        for registration, user, team_name, team_abbreviation in registrations
        if can_manage_championship(current_user) or registration.status == TeamApplicationStatus.approved or registration.user_id == getattr(current_user, "id", None)
    ]
    return {
        "id": championship.id,
        "name": championship.name,
        "description": championship.description,
        "classes": championship.classes or [],
        "registration_start": championship.registration_start,
        "registration_end": championship.registration_end,
        "championship_start": championship.championship_start,
        "championship_end": championship.championship_end,
        "video_url": championship.video_url,
        "game": championship.game,
        "car_change_allowed": championship.car_change_allowed,
        "scoring_system": championship.scoring_system,
        "pole_bonus_enabled": championship.pole_bonus_enabled,
        "is_team_event": championship.is_team_event,
        "is_crew_event": championship.is_crew_event,
        "crew_max_pilots": championship.crew_max_pilots,
        "is_published": championship.is_published,
        "creator_id": championship.creator_id,
        "status": current_status,
        "can_apply": bool(
            current_user
            and current_user.status == UserStatus.active
            and current_status == "registration_open"
            and my_registration is None
            and not championship.is_team_event
            and not championship.is_crew_event
        ),
        "my_registration_status": my_registration.status if my_registration else None,
        "participant_count": crew_count if championship.is_crew_event else participant_count,
        "pending_count": pending_count,
        "stages": stages,
        "registrations": public_registrations,
        "standings": crew_pilot_standings if crew_pilot_standings is not None else build_standings(championship, stages, registrations),
        "crew_standings": crew_standings,
        "created_at": championship.created_at,
        "updated_at": championship.updated_at,
    }


async def ensure_championship(session: AsyncSession, championship_id: int) -> Championship:
    championship = await session.get(Championship, championship_id)
    if championship is None:
        raise HTTPException(status_code=404, detail="Championship not found")
    return championship


@router.get("", response_model=list[ChampionshipRead])
@limiter.limit("600/minute")
async def list_championships(
    request: Request,
    status_filter: str = "all",
    offset: int = 0,
    limit: int = 50,
    user: User | None = Depends(get_optional_user),
    session: AsyncSession = Depends(get_session),
):
    limit = min(limit, 100)
    current = now_utc()
    stmt = select(Championship)
    if not can_manage_championship(user):
        stmt = stmt.where(Championship.is_published.is_(True))
    if status_filter == "registration_open":
        stmt = stmt.where(
            Championship.is_published.is_(True),
            Championship.registration_start <= current,
            Championship.registration_end >= current,
        )
    elif status_filter == "active":
        stmt = stmt.where(
            Championship.is_published.is_(True),
            Championship.registration_start <= current,
            Championship.championship_end >= current,
        )
    elif status_filter == "inactive":
        stmt = stmt.where(
            or_(
                Championship.is_published.is_(False),
                Championship.registration_start > current,
                Championship.championship_end < current,
            )
        )
    stmt = stmt.order_by(Championship.registration_start.desc(), Championship.id.desc()).offset(offset).limit(limit)
    championships = list((await session.scalars(stmt)).all())
    return [await serialize_championship(session, championship, user) for championship in championships]


@router.post("", response_model=ChampionshipRead, status_code=status.HTTP_201_CREATED)
@limiter.limit("3/minute")
async def create_championship(
    payload: ChampionshipCreate,
    request: Request,
    user: User = Depends(require_moder_plus),
    session: AsyncSession = Depends(get_session),
):
    if payload.game not in RACE_GAMES:
        raise HTTPException(status_code=400, detail="Unknown simulator")
    championship = Championship(
        name=payload.name,
        description=payload.description,
        classes=payload.classes,
        registration_start=payload.registration_start,
        registration_end=payload.registration_end,
        championship_start=payload.championship_start,
        championship_end=payload.championship_end,
        video_url=payload.video_url,
        game=payload.game,
        car_change_allowed=payload.car_change_allowed,
        default_car=None,
        scoring_system=payload.scoring_system,
        pole_bonus_enabled=payload.pole_bonus_enabled,
        is_team_event=payload.is_team_event,
        is_crew_event=payload.is_crew_event,
        crew_max_pilots=payload.crew_max_pilots if payload.is_crew_event else None,
        is_published=payload.is_published,
        creator_id=user.id,
    )
    session.add(championship)
    await session.flush()
    race_assets = await get_race_assets(session)
    allowed_cars = cars_for_championship(championship, race_assets)
    for index, stage_payload in enumerate(payload.stages, start=1):
        session.add(create_stage(championship, stage_payload, index, user.id, race_assets, allowed_cars))
    await session.commit()
    await session.refresh(championship)
    return await serialize_championship(session, championship, user)


async def ensure_championship_format_change_allowed(session: AsyncSession, championship: Championship, data: dict) -> None:
    is_team = data.get("is_team_event", championship.is_team_event)
    is_crew = data.get("is_crew_event", championship.is_crew_event)
    crew_max = data.get("crew_max_pilots", championship.crew_max_pilots)
    try:
        validate_event_format(is_team, is_crew, crew_max)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not championship.is_crew_event:
        return
    crews = await load_event_crews(session, None, championship.id)
    if crews and not is_crew:
        raise HTTPException(status_code=400, detail="Remove the crews before changing the championship format")
    seats = {"queued", "invited", "accepted"}
    if crews and crew_max is not None and any(sum(1 for member in crew.members if member.status in seats) > crew_max for crew in crews):
        raise HTTPException(status_code=400, detail="A crew already has more pilots than the new limit")


@router.patch("/{championship_id}", response_model=ChampionshipRead)
@limiter.limit("10/minute")
async def update_championship(
    championship_id: int,
    payload: ChampionshipUpdate,
    request: Request,
    user: User = Depends(require_moder_plus),
    session: AsyncSession = Depends(get_session),
):
    championship = await ensure_championship(session, championship_id)
    data = payload.model_dump(exclude_unset=True)
    if "game" in data and data["game"] not in RACE_GAMES:
        raise HTTPException(status_code=400, detail="Unknown simulator")
    data.pop("default_car", None)
    await ensure_championship_format_change_allowed(session, championship, data)
    for field, value in data.items():
        setattr(championship, field, value)
    if not championship.is_crew_event:
        championship.crew_max_pilots = None
    championship.default_car = None
    validate_championship_dates(championship)
    await sync_championship_settings_to_stages(session, championship)
    await session.commit()
    await session.refresh(championship)
    return await serialize_championship(session, championship, user)


@router.post("/{championship_id}/registrations/assign-profile-numbers", response_model=ChampionshipRead)
@limiter.limit("20/minute")
async def assign_championship_profile_numbers(
    championship_id: int,
    request: Request,
    user: User = Depends(require_moder_plus),
    session: AsyncSession = Depends(get_session),
):
    championship = await ensure_championship(session, championship_id)
    if championship.is_team_event:
        raise HTTPException(status_code=400, detail="Team championships use team numbers")
    registrations = list(
        (
            await session.scalars(
                select(ChampionshipRegistration)
                .where(
                    ChampionshipRegistration.championship_id == championship.id,
                    ChampionshipRegistration.status == TeamApplicationStatus.approved,
                )
                .order_by(ChampionshipRegistration.created_at, ChampionshipRegistration.id)
            )
        ).all()
    )
    stages = list((await session.scalars(select(Race).where(Race.championship_id == championship.id))).all())
    stage_ids = [stage.id for stage in stages]
    stage_registrations = []
    if stage_ids:
        stage_registrations = list(
            (
                await session.scalars(
                    select(RaceRegistration)
                    .where(RaceRegistration.race_id.in_(stage_ids))
                    .order_by(RaceRegistration.registered_at, RaceRegistration.id)
                )
            ).all()
        )
    user_ids = [registration.user_id for registration in registrations]
    user_ids.extend(registration.user_id for registration in stage_registrations)
    users = list((await session.scalars(select(User).where(User.id.in_(set(user_ids))))).all()) if user_ids else []
    users_by_id = {pilot.id: pilot for pilot in users}
    ordered_user_ids = [user_id for user_id in user_ids if user_id in users_by_id]
    try:
        assignments = allocate_profile_numbers(ordered_user_ids, users_by_id)
        await apply_pilot_number_assignments(session, registrations, assignments)
        await apply_pilot_number_assignments(session, stage_registrations, assignments)
        await session.commit()
    except ValueError as exc:
        await session.rollback()
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    await session.refresh(championship)
    return await serialize_championship(session, championship, user)


@router.get("/{championship_id}", response_model=ChampionshipRead)
@limiter.limit("600/minute")
async def get_championship(
    championship_id: int,
    request: Request,
    user: User | None = Depends(get_optional_user),
    session: AsyncSession = Depends(get_session),
):
    championship = await ensure_championship(session, championship_id)
    if not championship.is_published and not can_manage_championship(user):
        raise HTTPException(status_code=404, detail="Championship not found")
    return await serialize_championship(session, championship, user)


@router.delete("/{championship_id}", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit("10/minute")
async def delete_championship(
    championship_id: int,
    request: Request,
    user: User = Depends(require_moder_plus),
    session: AsyncSession = Depends(get_session),
):
    championship = await ensure_championship(session, championship_id)
    stages = (await session.scalars(select(Race).where(Race.championship_id == championship.id))).all()
    video_urls = [stage.video_url for stage in stages if stage.video_url]
    for stage in stages:
        await session.delete(stage)
    await session.delete(championship)
    await session.commit()
    for video_url in video_urls:
        remove_race_video_file(video_url)


@router.post("/{championship_id}/stages", response_model=ChampionshipRead, status_code=status.HTTP_201_CREATED)
@limiter.limit("10/minute")
async def add_championship_stage(
    championship_id: int,
    payload: ChampionshipStageAdd,
    request: Request,
    user: User = Depends(require_moder_plus),
    session: AsyncSession = Depends(get_session),
):
    championship = await ensure_championship(session, championship_id)
    round_number = (await session.scalar(select(func.max(Race.championship_round)).where(Race.championship_id == championship.id)) or 0) + 1
    race_assets = await get_race_assets(session)
    allowed_cars = cars_for_championship(championship, race_assets)
    stage = create_stage(championship, payload, int(round_number), user.id, race_assets, allowed_cars)
    session.add(stage)
    await session.flush()
    approved = (
        await session.scalars(
            select(ChampionshipRegistration).where(
                ChampionshipRegistration.championship_id == championship.id,
                ChampionshipRegistration.status == TeamApplicationStatus.approved,
            )
        )
    ).all()
    for registration in approved:
        await auto_register_to_stage(
            session,
            stage,
            registration.user_id,
            registration.car_model or "TBD",
            registration.pilot_number,
        )
    await session.commit()
    await session.refresh(championship)
    return await serialize_championship(session, championship, user)


@router.patch("/{championship_id}/stages/{stage_id}", response_model=ChampionshipRead)
@limiter.limit("20/minute")
async def update_championship_stage(
    championship_id: int,
    stage_id: int,
    payload: ChampionshipStageUpdate,
    request: Request,
    user: User = Depends(require_moder_plus),
    session: AsyncSession = Depends(get_session),
):
    championship = await ensure_championship(session, championship_id)
    stage = await session.get(Race, stage_id)
    if stage is None or stage.championship_id != championship.id:
        raise HTTPException(status_code=404, detail="Championship stage not found")
    data = payload.model_dump(exclude_unset=True)
    if "datetime_start" in data:
        stage.registration_start = data["datetime_start"]
        stage.datetime_start = data["datetime_start"]
        stage.datetime_end = data["datetime_start"] + timedelta(hours=2)
    if "name" in data:
        stage.name = data["name"]
    if "track" in data:
        stage.track = data["track"] or "TBA"
        race_assets = await get_race_assets(session)
        stage.track_id = asset_track_id(assets_for_game(race_assets, championship.game), stage.track)
    if "car_class" in data:
        stage.car_class = data["car_class"] or (championship.classes[0] if championship.classes else "Championship")
    if "server_link" in data:
        stage.server_link = data["server_link"] or ""
    if "lmu_results_at" in data:
        stage.lmu_results_at = data["lmu_results_at"]
    if "has_qualification" in data:
        stage.has_qualification = data["has_qualification"]
    if "scoring_system" in data:
        stage.scoring_system = data["scoring_system"]
    if "pole_bonus_enabled" in data:
        stage.pole_bonus_enabled = data["pole_bonus_enabled"]
    if "is_team_event" in data and not championship.is_crew_event:
        stage.is_team_event = data["is_team_event"]
    await session.commit()
    await session.refresh(championship)
    return await serialize_championship(session, championship, user)


@router.delete("/{championship_id}/stages/{stage_id}", response_model=ChampionshipRead)
@limiter.limit("10/minute")
async def delete_championship_stage(
    championship_id: int,
    stage_id: int,
    request: Request,
    user: User = Depends(require_moder_plus),
    session: AsyncSession = Depends(get_session),
):
    championship = await ensure_championship(session, championship_id)
    stage = await session.get(Race, stage_id)
    if stage is None or stage.championship_id != championship.id:
        raise HTTPException(status_code=404, detail="Championship stage not found")
    if stage.status == RaceStatus.finished:
        raise HTTPException(status_code=400, detail="Finished championship stages cannot be deleted")
    await session.delete(stage)
    await session.commit()
    await session.refresh(championship)
    return await serialize_championship(session, championship, user)


@router.post("/{championship_id}/apply", response_model=ChampionshipRead)
@limiter.limit("30/minute")
async def apply_to_championship(
    championship_id: int,
    payload: ChampionshipApplyRequest,
    request: Request,
    user: User = Depends(require_pilot_plus),
    session: AsyncSession = Depends(get_session),
):
    championship = await ensure_championship(session, championship_id)
    if championship.is_crew_event:
        raise HTTPException(status_code=400, detail="Use crew registration for this championship")
    if championship_status(championship) != "registration_open":
        raise HTTPException(status_code=400, detail="Championship registration is not open")
    race_assets = await get_race_assets(session)
    allowed_cars = cars_for_championship(championship, race_assets)
    car_model = validate_championship_car(payload.car_model, allowed_cars)
    livery = payload.livery if championship.game == "AC" else None
    existing = await session.scalar(
        select(ChampionshipRegistration).where(
            ChampionshipRegistration.championship_id == championship.id,
            ChampionshipRegistration.user_id == user.id,
        )
    )
    await ensure_championship_pilot_number_available(session, championship.id, payload.pilot_number, existing.id if existing else None)
    if existing is None:
        session.add(
            ChampionshipRegistration(
                championship_id=championship.id,
                user_id=user.id,
                status=TeamApplicationStatus.pending,
                car_model=car_model,
                livery=livery,
                pilot_number=payload.pilot_number,
            )
        )
    elif existing.status == TeamApplicationStatus.rejected:
        existing.status = TeamApplicationStatus.pending
        existing.car_model = car_model
        existing.livery = livery
        existing.pilot_number = payload.pilot_number
        existing.resolved_at = None
        existing.resolved_by = None
    else:
        raise HTTPException(status_code=409, detail="Championship request already exists")
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(status_code=409, detail="Pilot number is already taken in this championship") from exc
    await session.refresh(championship)
    return await serialize_championship(session, championship, user)


@router.patch("/{championship_id}/registrations/{registration_id}", response_model=ChampionshipRead)
@limiter.limit("20/minute")
async def moderate_championship_registration(
    championship_id: int,
    registration_id: int,
    payload: ChampionshipRegistrationModeration,
    request: Request,
    user: User = Depends(require_moder_plus),
    session: AsyncSession = Depends(get_session),
):
    championship = await ensure_championship(session, championship_id)
    registration = await session.get(ChampionshipRegistration, registration_id)
    if registration is None or registration.championship_id != championship.id:
        raise HTTPException(status_code=404, detail="Championship request not found")
    if payload.pilot_number is not None:
        await ensure_championship_pilot_number_available(session, championship.id, payload.pilot_number, registration.id)
        registration.pilot_number = payload.pilot_number
    race_assets = await get_race_assets(session)
    allowed_cars = cars_for_championship(championship, race_assets)
    registration.status = payload.status
    set_registration_car(registration, validate_championship_car(payload.car_model or registration.car_model, allowed_cars))
    registration.resolved_at = now_utc()
    registration.resolved_by = user.id
    if payload.status == TeamApplicationStatus.approved:
        await sync_approved_participant(session, championship, registration)
    else:
        await remove_participant_from_stages(session, championship.id, registration.user_id)
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(status_code=409, detail="Pilot number is already taken in this championship") from exc
    await session.refresh(championship)
    return await serialize_championship(session, championship, user)


@router.post("/{championship_id}/participants", response_model=ChampionshipRead)
@limiter.limit("20/minute")
async def add_championship_participant(
    championship_id: int,
    payload: ChampionshipParticipantAdd,
    request: Request,
    user: User = Depends(require_moder_plus),
    session: AsyncSession = Depends(get_session),
):
    championship = await ensure_championship(session, championship_id)
    pilot = await session.get(User, payload.user_id)
    if pilot is None:
        raise HTTPException(status_code=404, detail="Pilot not found")
    registration = await session.scalar(
        select(ChampionshipRegistration).where(
            ChampionshipRegistration.championship_id == championship.id,
            ChampionshipRegistration.user_id == pilot.id,
        )
    )
    await ensure_championship_pilot_number_available(session, championship.id, payload.pilot_number, registration.id if registration else None)
    race_assets = await get_race_assets(session)
    allowed_cars = cars_for_championship(championship, race_assets)
    car_model = validate_championship_car(payload.car_model, allowed_cars)
    if registration is None:
        registration = ChampionshipRegistration(
            championship_id=championship.id,
            user_id=pilot.id,
            status=TeamApplicationStatus.approved,
            car_model=car_model,
            pilot_number=payload.pilot_number,
            resolved_at=now_utc(),
            resolved_by=user.id,
        )
        session.add(registration)
    else:
        registration.status = TeamApplicationStatus.approved
        set_registration_car(registration, car_model)
        registration.pilot_number = payload.pilot_number
        registration.resolved_at = now_utc()
        registration.resolved_by = user.id
    try:
        await sync_approved_participant(session, championship, registration)
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(status_code=409, detail="Pilot number is already taken in this championship") from exc
    await session.refresh(championship)
    return await serialize_championship(session, championship, user)


@router.patch("/{championship_id}/participants/{user_id}/car", response_model=ChampionshipRead)
@limiter.limit("20/minute")
async def update_championship_participant_car(
    championship_id: int,
    user_id: int,
    payload: ChampionshipCarUpdate,
    request: Request,
    user: User = Depends(require_moder_plus),
    session: AsyncSession = Depends(get_session),
):
    championship = await ensure_championship(session, championship_id)
    registration = await session.scalar(
        select(ChampionshipRegistration).where(
            ChampionshipRegistration.championship_id == championship.id,
            ChampionshipRegistration.user_id == user_id,
            ChampionshipRegistration.status == TeamApplicationStatus.approved,
        )
    )
    if registration is None:
        raise HTTPException(status_code=404, detail="Championship participant not found")
    race_assets = await get_race_assets(session)
    allowed_cars = cars_for_championship(championship, race_assets)
    set_registration_car(registration, validate_championship_car(payload.car_model, allowed_cars))
    await sync_approved_participant(session, championship, registration)
    await session.commit()
    await session.refresh(championship)
    return await serialize_championship(session, championship, user)


@router.patch("/{championship_id}/me/car", response_model=ChampionshipRead)
@limiter.limit("20/minute")
async def update_my_championship_car(
    championship_id: int,
    payload: ChampionshipCarUpdate,
    request: Request,
    user: User = Depends(require_pilot_plus),
    session: AsyncSession = Depends(get_session),
):
    championship = await ensure_championship(session, championship_id)
    if not championship.car_change_allowed:
        raise HTTPException(status_code=403, detail="Car change is locked for this championship")
    registration = await session.scalar(
        select(ChampionshipRegistration).where(
            ChampionshipRegistration.championship_id == championship.id,
            ChampionshipRegistration.user_id == user.id,
            ChampionshipRegistration.status == TeamApplicationStatus.approved,
        )
    )
    if registration is None:
        raise HTTPException(status_code=404, detail="Championship participant not found")
    race_assets = await get_race_assets(session)
    allowed_cars = cars_for_championship(championship, race_assets)
    data = payload.model_dump(exclude_unset=True) if championship.game == "AC" else {}
    set_registration_car(registration, validate_championship_car(payload.car_model, allowed_cars), data)
    await sync_approved_participant(session, championship, registration)
    await session.commit()
    await session.refresh(championship)
    return await serialize_championship(session, championship, user)


@router.delete("/{championship_id}/participants/{user_id}", response_model=ChampionshipRead)
@limiter.limit("20/minute")
async def remove_championship_participant(
    championship_id: int,
    user_id: int,
    request: Request,
    user: User = Depends(require_moder_plus),
    session: AsyncSession = Depends(get_session),
):
    championship = await ensure_championship(session, championship_id)
    registration = await session.scalar(
        select(ChampionshipRegistration).where(
            ChampionshipRegistration.championship_id == championship.id,
            ChampionshipRegistration.user_id == user_id,
        )
    )
    if registration is not None:
        await session.delete(registration)
    await remove_participant_from_stages(session, championship.id, user_id)
    await session.commit()
    await session.refresh(championship)
    return await serialize_championship(session, championship, user)
