"""Crews: pilots from any teams sharing one car in a race or a championship.

This module holds what both the crew endpoints and the race results need:
name rules, the "#N" numbering of duplicate names, loading the crews of an
event and the pilot payloads. The rules for who may change what live in
``app.routers.crews``.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from datetime import datetime, timezone

from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Crew, CrewMember, CrewMemberStatus, Race, TeamApplicationStatus, User
from app.pilot_roles import pilot_roles_payload


CREW_NAME_MAX_LENGTH = 24
CREW_NAME_PATTERN = re.compile(r"^[A-Za-zА-Яа-яЁё0-9 ]+$")
# A seat that counts against the crew size limit.
ACTIVE_SEAT_STATUSES = frozenset({CrewMemberStatus.queued, CrewMemberStatus.invited, CrewMemberStatus.accepted})

# API error texts; the frontend maps them to its own words (src/crewErrors.js).
ERR_NAME_EMPTY = "Crew name is required"
ERR_NAME_TOO_LONG = "Crew name must be at most 24 characters"
ERR_NAME_CHARACTERS = "Crew name may contain only letters, digits and spaces"


class CrewNameError(ValueError):
    pass


def normalize_crew_name(value: str | None) -> str:
    """The name as stored: trimmed, inner runs of spaces folded to one."""
    name = re.sub(r" {2,}", " ", str(value or "")).strip(" ")
    if not name:
        raise CrewNameError(ERR_NAME_EMPTY)
    if len(name) > CREW_NAME_MAX_LENGTH:
        raise CrewNameError(ERR_NAME_TOO_LONG)
    if not CREW_NAME_PATTERN.fullmatch(name):
        raise CrewNameError(ERR_NAME_CHARACTERS)
    return name


def crew_name_key(name: str) -> str:
    """Names that differ only in case or spacing are the same name."""
    return re.sub(r"\s+", " ", name).strip().casefold()


def crew_display_names(crews: Iterable[Crew]) -> dict[int, str]:
    """Crew id -> name shown on the site.

    Crews of one event that share a name are numbered in the order they were
    created: two "Viridian" become "Viridian #1" and "Viridian #2". A name
    nobody else uses is shown as is.
    """
    groups: dict[str, list[Crew]] = {}
    for crew in crews:
        groups.setdefault(crew.name_key or crew_name_key(crew.name), []).append(crew)
    names: dict[int, str] = {}
    for group in groups.values():
        if len(group) == 1:
            names[group[0].id] = group[0].name
            continue
        ordered = sorted(group, key=lambda crew: (as_utc(crew.created_at), crew.id))
        for number, crew in enumerate(ordered, start=1):
            names[crew.id] = f"{crew.name} #{number}"
    return names


def as_utc(value: datetime | None) -> datetime:
    if value is None:
        return datetime.min.replace(tzinfo=timezone.utc)
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def active_seats(crew: Crew) -> list[CrewMember]:
    return [member for member in crew.members if member.status in ACTIVE_SEAT_STATUSES]


def accepted_members(crew: Crew) -> list[CrewMember]:
    return [member for member in crew.members if member.status == CrewMemberStatus.accepted]


def member_for_user(crew: Crew, user_id: int) -> CrewMember | None:
    return next((member for member in crew.members if member.user_id == user_id), None)


def event_filter(column_race, column_championship, race_id: int | None, championship_id: int | None):
    if race_id is not None:
        return column_race == race_id
    return column_championship == championship_id


async def load_event_crews(session: AsyncSession, race_id: int | None = None, championship_id: int | None = None) -> list[Crew]:
    """Every crew of a standalone race or of a championship, oldest first."""
    return list(
        (
            await session.scalars(
                select(Crew)
                .where(event_filter(Crew.race_id, Crew.championship_id, race_id, championship_id))
                .order_by(Crew.created_at, Crew.id)
            )
        ).all()
    )


def race_crew_event(race: Race) -> tuple[int | None, int | None]:
    """(race_id, championship_id) of the crews that start in a race: a
    championship stage takes the championship's crews."""
    if race.championship_id is not None:
        return None, race.championship_id
    return race.id, None


def crew_competes(crew: Crew) -> bool:
    """Approved, or once approved and waiting for a change to be checked: such a
    crew stays in the entry list and its results can still be entered."""
    if crew.status == TeamApplicationStatus.approved:
        return True
    return crew.status == TeamApplicationStatus.pending and bool(crew.ever_approved)


def competing_crews_clause():
    """crew_competes as an SQL condition."""
    return or_(
        Crew.status == TeamApplicationStatus.approved,
        and_(Crew.status == TeamApplicationStatus.pending, Crew.ever_approved.is_(True)),
    )


async def load_race_crews(session: AsyncSession, race: Race) -> list[Crew]:
    """The crews that start in a race."""
    race_id, championship_id = race_crew_event(race)
    crews = await load_event_crews(session, race_id, championship_id)
    return [crew for crew in crews if crew_competes(crew)]


async def accepted_crew_for_user(
    session: AsyncSession,
    user_id: int,
    race_id: int | None = None,
    championship_id: int | None = None,
    exclude_crew_id: int | None = None,
) -> CrewMember | None:
    stmt = select(CrewMember).where(
        CrewMember.user_id == user_id,
        CrewMember.status == CrewMemberStatus.accepted,
        event_filter(CrewMember.race_id, CrewMember.championship_id, race_id, championship_id),
    )
    if exclude_crew_id is not None:
        stmt = stmt.where(CrewMember.crew_id != exclude_crew_id)
    return await session.scalar(stmt.limit(1))


def pilot_brief(user: User | None) -> dict | None:
    if user is None:
        return None
    return {
        "id": user.id,
        "login": user.login,
        "nickname": user.nickname,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "pilot_number": user.pilot_number,
        "country": user.country,
        "avatar_color": user.avatar_color,
        "avatar_url": user.avatar_url,
        "team_id": user.team_id,
        "rating": int(round(float(user.rating))) if user.rating is not None else None,
        "game_ratings": user.game_ratings or {},
        "exclude_from_rer": user.exclude_from_rer,
        "pilot_roles": pilot_roles_payload(user),
    }


def crew_driver_payload(user: User) -> dict:
    """A driver of a crew as stored in results and entrylists (steam_id is
    stripped from browser-facing JSON by RaceRead)."""
    return {
        "user_id": user.id,
        "login": user.login,
        "nickname": user.nickname,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "pilot_number": user.pilot_number,
        "steam_id": user.steam_id,
        "country": user.country,
        "avatar_color": user.avatar_color,
        "avatar_url": user.avatar_url,
        "pilot_roles": pilot_roles_payload(user),
        "exclude_from_rer": user.exclude_from_rer,
        "rating": int(round(float(user.rating))) if user.rating is not None else None,
        "game_ratings": user.game_ratings or {},
        "sr": float(user.sr) if user.sr is not None else None,
    }


def crew_history_entry(action: str, actor: User | None, **details) -> dict:
    entry = {"at": datetime.now(timezone.utc).isoformat(), "action": action, "actor_id": actor.id if actor else None}
    entry.update({key: value for key, value in details.items() if value is not None})
    return entry


def add_crew_history(crew: Crew, action: str, actor: User | None, **details) -> None:
    # Reassign so SQLAlchemy sees the JSONB change.
    crew.history = [*(crew.history or []), crew_history_entry(action, actor, **details)]
