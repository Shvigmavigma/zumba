"""Crew registration, invitations and moderation.

Rules (see also app.crews):
- a pilot registers a crew, becomes its creator and invites pilots of any team;
  the crew size limit (creator included) is set on the race or championship;
- a new crew waits for moderation; invitations go out only once it is first
  approved;
- an invitation is accepted, declined or ignored; a decline tells the creator
  and frees a replacement seat: inviting into it goes out at once, without
  moderation;
- every other change of an approved crew by its creator (name, removing a
  pilot, inviting beyond the free replacement seats) sends it back to
  moderation, and a change of a rejected crew resubmits it;
- a pilot holds one accepted seat per race or championship (also enforced by
  a unique index);
- moderators and administrators register crews, rename them and change their
  pilots directly, without moderation and without invitations; a rejection
  needs a reason.
"""

# No `from __future__ import annotations` here: the pinned FastAPI cannot resolve
# postponed annotations behind the rate limiter's wrapper and then reads every
# request body as a query parameter.
from dataclasses import dataclass
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.ac_entrylist import livery_after_change
from app.crews import (
    ACTIVE_SEAT_STATUSES,
    CrewNameError,
    accepted_crew_for_user,
    active_seats,
    add_crew_history,
    crew_display_names,
    crew_name_key,
    load_event_crews,
    member_for_user,
    normalize_crew_name,
    pilot_brief,
)
from app.db import get_session
from app.deps import MODER_PLUS, get_optional_user, require_moder_plus, require_pilot_plus
from app.models import (
    Championship,
    Crew,
    CrewMember,
    CrewMemberStatus,
    Race,
    RaceStatus,
    TeamApplicationStatus,
    User,
    UserStatus,
)
from app.notifications import NotificationKind, notify
from app.iracing_ids import ensure_can_enter_race
from app.race_assets import get_race_assets
from app.rate_limit import limiter
from app.routers.championships import cars_for_championship, championship_status
from app.routers.races import update_time_based_status
from app.schemas import (
    CrewCreate,
    CrewListRead,
    CrewManualCreate,
    CrewPilotRequest,
    CrewRead,
    CrewRejectRequest,
    CrewUpdate,
)


router = APIRouter()

ERR_NOT_CREW_EVENT = "This event is not a crew event"
ERR_REGISTER_IN_CHAMPIONSHIP = "Register the crew in the championship"
ERR_REGISTRATION_CLOSED = "Crew registration is closed"
ERR_CHANGES_CLOSED = "Crew changes are closed"
ERR_ALREADY_IN_CREW = "You are already in a crew in this event"
ERR_PILOT_IN_OTHER_CREW = "Pilot is already in another crew in this event"
ERR_PILOT_IN_THIS_CREW = "Pilot is already in this crew"
ERR_CREW_FULL = "The crew is full"
ERR_EVENT_FULL = "The event has no free places for crews"
ERR_NOT_CREATOR = "Only the crew creator can change the crew"
ERR_PILOT_NOT_FOUND = "Pilot is not found"
ERR_RACE_NUMBER_TAKEN = "Race number is already taken"
ERR_CAR_REQUIRED = "Car is required"
ERR_CAR_NOT_ALLOWED = "Car is not allowed"
ERR_INVITATION_INACTIVE = "Invitation is not active"
ERR_CREATOR_NOT_REMOVABLE = "The crew creator cannot be removed"
ERR_NOT_PENDING = "Crew is not waiting for moderation"
ERR_CREW_REJECTED = "The crew did not pass moderation"
ERR_CREW_NOT_FOUND = "Crew not found"
ERR_INVITE_SELF = "You are already in this crew"


@dataclass
class CrewEvent:
    race: Race | None = None
    championship: Championship | None = None

    @property
    def race_id(self) -> int | None:
        return self.race.id if self.race is not None else None

    @property
    def championship_id(self) -> int | None:
        return self.championship.id if self.championship is not None else None

    @property
    def source(self) -> Race | Championship:
        return self.race if self.race is not None else self.championship

    @property
    def crew_max_pilots(self) -> int:
        return int(self.source.crew_max_pilots or 1)

    @property
    def registration_open(self) -> bool:
        if self.race is not None:
            return self.race.status == RaceStatus.registration_open
        return championship_status(self.championship) == "registration_open"

    @property
    def changes_open(self) -> bool:
        """Pilots may change crews before a race starts; in a championship,
        until it ends (the race direction judges mid-season changes)."""
        if self.race is not None:
            return self.race.status == RaceStatus.registration_open
        return championship_status(self.championship) in {"registration_open", "upcoming", "active"}

    def payload(self) -> dict:
        source = self.source
        return {
            "kind": "race" if self.race is not None else "championship",
            "id": source.id,
            "name": source.name,
            "game": source.game,
            "crew_max_pilots": self.crew_max_pilots,
        }


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def is_staff(user: User | None) -> bool:
    return user is not None and user.role in MODER_PLUS and user.status == UserStatus.active


async def race_event(session: AsyncSession, race_id: int, lock: bool = False) -> CrewEvent:
    """The crew event of a race; a championship stage is the championship's."""
    stmt = select(Race).where(Race.id == race_id)
    if lock:
        stmt = stmt.with_for_update()
    race = await session.scalar(stmt)
    if race is None:
        raise HTTPException(status_code=404, detail="Race not found")
    if not race.is_crew_event:
        raise HTTPException(status_code=400, detail=ERR_NOT_CREW_EVENT)
    if race.championship_id is not None:
        championship = await session.get(Championship, race.championship_id)
        if championship is None or not championship.is_crew_event:
            raise HTTPException(status_code=400, detail=ERR_NOT_CREW_EVENT)
        return CrewEvent(championship=championship)
    update_time_based_status(race)
    return CrewEvent(race=race)


async def championship_event(session: AsyncSession, championship_id: int, lock: bool = False) -> CrewEvent:
    stmt = select(Championship).where(Championship.id == championship_id)
    if lock:
        stmt = stmt.with_for_update()
    championship = await session.scalar(stmt)
    if championship is None:
        raise HTTPException(status_code=404, detail="Championship not found")
    if not championship.is_crew_event:
        raise HTTPException(status_code=400, detail=ERR_NOT_CREW_EVENT)
    return CrewEvent(championship=championship)


async def crew_event(session: AsyncSession, crew: Crew) -> CrewEvent:
    if crew.race_id is not None:
        race = await session.get(Race, crew.race_id)
        update_time_based_status(race)
        return CrewEvent(race=race)
    return CrewEvent(championship=await session.get(Championship, crew.championship_id))


async def get_crew_for_update(session: AsyncSession, crew_id: int) -> Crew:
    crew = await session.scalar(select(Crew).where(Crew.id == crew_id).with_for_update().execution_options(populate_existing=True))
    if crew is None:
        raise HTTPException(status_code=404, detail=ERR_CREW_NOT_FOUND)
    return crew


async def allowed_cars(session: AsyncSession, event: CrewEvent) -> list[str]:
    if event.race is not None:
        return list(event.race.allowed_cars or [])
    return cars_for_championship(event.championship, await get_race_assets(session))


async def validated_car(session: AsyncSession, event: CrewEvent, value: str | None) -> str:
    car = (value or "").strip()
    if not car:
        raise HTTPException(status_code=400, detail=ERR_CAR_REQUIRED)
    cars = await allowed_cars(session, event)
    if cars and car.lower() not in {item.lower() for item in cars}:
        raise HTTPException(status_code=400, detail=ERR_CAR_NOT_ALLOWED)
    return car


def validated_name(value: str) -> str:
    try:
        return normalize_crew_name(value)
    except CrewNameError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


async def ensure_race_number_free(session: AsyncSession, event: CrewEvent, race_number: int, exclude_crew_id: int | None = None) -> None:
    stmt = select(Crew.id).where(Crew.race_number == race_number)
    stmt = stmt.where(Crew.race_id == event.race_id) if event.race is not None else stmt.where(Crew.championship_id == event.championship_id)
    if exclude_crew_id is not None:
        stmt = stmt.where(Crew.id != exclude_crew_id)
    if await session.scalar(stmt.limit(1)):
        raise HTTPException(status_code=409, detail=ERR_RACE_NUMBER_TAKEN)


async def active_pilot(session: AsyncSession, user_id: int) -> User:
    user = await session.get(User, user_id)
    if user is None or user.status != UserStatus.active:
        raise HTTPException(status_code=400, detail=ERR_PILOT_NOT_FOUND)
    return user


async def ensure_not_in_other_crew(session: AsyncSession, event: CrewEvent, user_id: int, crew_id: int | None, detail: str) -> None:
    if await accepted_crew_for_user(session, user_id, event.race_id, event.championship_id, exclude_crew_id=crew_id):
        raise HTTPException(status_code=409, detail=detail)


def ensure_seats(crew: Crew, event: CrewEvent, extra: int = 1) -> None:
    if len(active_seats(crew)) + extra > event.crew_max_pilots:
        raise HTTPException(status_code=409, detail=ERR_CREW_FULL)


def ensure_creator(crew: Crew, user: User) -> None:
    if crew.creator_id != user.id:
        raise HTTPException(status_code=403, detail=ERR_NOT_CREATOR)


def send_to_moderation(crew: Crew) -> None:
    """A creator's change of an approved or rejected crew puts it back in the queue."""
    if crew.status != TeamApplicationStatus.pending:
        crew.status = TeamApplicationStatus.pending
        crew.submitted_at = now_utc()
        crew.resolved_at = None
        crew.resolved_by = None
        crew.rejection_reason = None


def crew_changes(event: CrewEvent, payload: CrewUpdate) -> dict:
    """The fields sent; only Assetto Corsa entries have a livery."""
    data = payload.model_dump(exclude_unset=True)
    if event.source.game != "AC":
        data.pop("livery", None)
    return data


async def event_names(session: AsyncSession, event: CrewEvent) -> dict[int, str]:
    return crew_display_names(await load_event_crews(session, event.race_id, event.championship_id))


def notice(event: CrewEvent, crew: Crew, names: dict[int, str], **extra) -> dict:
    params = {
        "crew_id": crew.id,
        "crew_name": names.get(crew.id, crew.name),
        "event_kind": "race" if event.race is not None else "championship",
        "event_id": event.source.id,
        "event_name": event.source.name,
    }
    params.update({key: value for key, value in extra.items() if value is not None})
    return params


def pilot_name(user: User | None) -> str | None:
    if user is None:
        return None
    return user.nickname or " ".join(filter(None, [user.first_name, user.last_name])) or user.login


def crew_payload(crew: Crew, names: dict[int, str], viewer: User | None, event: CrewEvent | None = None) -> dict:
    staff = is_staff(viewer)
    involved = viewer is not None and (
        crew.creator_id == viewer.id
        or any(member.user_id == viewer.id and member.status in ACTIVE_SEAT_STATUSES for member in crew.members)
    )
    full = staff or involved
    members = [
        member
        for member in crew.members
        if (member.status == CrewMemberStatus.accepted) or (full and member.status != CrewMemberStatus.canceled)
    ]
    return {
        "id": crew.id,
        "race_id": crew.race_id,
        "championship_id": crew.championship_id,
        "creator_id": crew.creator_id,
        "name": crew.name,
        "display_name": names.get(crew.id, crew.name),
        "car_model": crew.car_model,
        "livery": crew.livery,
        "race_number": crew.race_number,
        "status": crew.status,
        "ever_approved": crew.ever_approved,
        "replacement_slots": crew.replacement_slots if full else 0,
        "rejection_reason": crew.rejection_reason if full else None,
        "submitted_at": crew.submitted_at,
        "resolved_at": crew.resolved_at,
        "created_at": crew.created_at,
        "updated_at": crew.updated_at,
        "members": [
            {
                "id": member.id,
                "user_id": member.user_id,
                "status": member.status,
                "is_creator": member.is_creator,
                "invited_at": member.invited_at,
                "responded_at": member.responded_at,
                "user": pilot_brief(member.user),
            }
            for member in members
        ],
        "history": list(crew.history or []) if staff else None,
        "event": event.payload() if event is not None else None,
    }


async def event_list_payload(session: AsyncSession, event: CrewEvent, viewer: User | None) -> dict:
    crews = await load_event_crews(session, event.race_id, event.championship_id)
    names = crew_display_names(crews)
    staff = is_staff(viewer)
    visible = [
        crew
        for crew in crews
        if crew.status == TeamApplicationStatus.approved
        or staff
        or (viewer is not None and (crew.creator_id == viewer.id or member_for_user(crew, viewer.id) is not None and member_for_user(crew, viewer.id).status in ACTIVE_SEAT_STATUSES))
    ]
    my_crew_id = None
    invitations: list[dict] = []
    if viewer is not None:
        for crew in crews:
            member = member_for_user(crew, viewer.id)
            if member is None:
                continue
            if member.status == CrewMemberStatus.accepted:
                my_crew_id = crew.id
            elif member.status == CrewMemberStatus.invited:
                inviter = next((item.user for item in crew.members if item.user_id == member.invited_by), None)
                invitations.append(
                    {
                        "member_id": member.id,
                        "crew": crew_payload(crew, names, viewer),
                        "invited_by": pilot_brief(inviter),
                    }
                )
    return {
        "event": event.payload(),
        "registration_open": event.registration_open,
        "changes_open": event.changes_open,
        "crews": [crew_payload(crew, names, viewer) for crew in visible],
        "my_crew_id": my_crew_id,
        "my_invitations": invitations,
    }


async def commit_crew_change(session: AsyncSession) -> None:
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        text = str(exc.orig) if exc.orig is not None else str(exc)
        if "race_number" in text:
            raise HTTPException(status_code=409, detail=ERR_RACE_NUMBER_TAKEN) from exc
        raise HTTPException(status_code=409, detail=ERR_PILOT_IN_OTHER_CREW) from exc


def add_member(crew: Crew, event: CrewEvent, user_id: int, member_status: CrewMemberStatus, invited_by: int | None, is_creator: bool = False) -> CrewMember:
    """Seat a pilot in the crew, reusing a row left by a decline or a removal."""
    now = now_utc()
    member = member_for_user(crew, user_id)
    if member is None:
        member = CrewMember(
            race_id=event.race_id,
            championship_id=event.championship_id,
            user_id=user_id,
            is_creator=is_creator,
        )
        crew.members.append(member)
    member.status = member_status
    member.invited_by = invited_by
    member.invited_at = now if member_status in {CrewMemberStatus.invited, CrewMemberStatus.queued} else member.invited_at
    member.responded_at = now if member_status == CrewMemberStatus.accepted and not is_creator else None
    return member


async def release_other_invitations(session: AsyncSession, event: CrewEvent, user: User, joined_crew_id: int) -> None:
    """A pilot who took a seat cannot take another: the other crews' pending
    invitations of this pilot end as declined, and their creators are told."""
    stmt = select(CrewMember).where(
        CrewMember.user_id == user.id,
        CrewMember.crew_id != joined_crew_id,
        CrewMember.status.in_([CrewMemberStatus.queued, CrewMemberStatus.invited]),
    )
    stmt = stmt.where(CrewMember.race_id == event.race_id) if event.race is not None else stmt.where(CrewMember.championship_id == event.championship_id)
    others = list((await session.scalars(stmt)).all())
    if not others:
        return
    names = await event_names(session, event)
    for member in others:
        crew = await session.get(Crew, member.crew_id)
        was_sent = member.status == CrewMemberStatus.invited
        member.status = CrewMemberStatus.declined if was_sent else CrewMemberStatus.canceled
        member.responded_at = now_utc()
        if was_sent:
            crew.replacement_slots = (crew.replacement_slots or 0) + 1
        add_crew_history(crew, "invitation_declined", user, user_id=user.id, joined_other=True)
        notify(
            session,
            crew.creator_id,
            NotificationKind.crew_invitation_declined,
            notice(event, crew, names, pilot_id=user.id, pilot_name=pilot_name(user), joined_other=True),
        )


# ---------------------------------------------------------------- reading


@router.get("/races/{race_id}/crews", response_model=CrewListRead)
@limiter.limit("600/minute")
async def list_race_crews(
    race_id: int,
    request: Request,
    viewer: User | None = Depends(get_optional_user),
    session: AsyncSession = Depends(get_session),
):
    event = await race_event(session, race_id)
    return await event_list_payload(session, event, viewer)


@router.get("/championships/{championship_id}/crews", response_model=CrewListRead)
@limiter.limit("600/minute")
async def list_championship_crews(
    championship_id: int,
    request: Request,
    viewer: User | None = Depends(get_optional_user),
    session: AsyncSession = Depends(get_session),
):
    event = await championship_event(session, championship_id)
    return await event_list_payload(session, event, viewer)


@router.get("/crews/moderation", response_model=list[CrewRead])
@limiter.limit("600/minute")
async def list_crews_for_moderation(
    request: Request,
    status_filter: TeamApplicationStatus = TeamApplicationStatus.pending,
    staff: User = Depends(require_moder_plus),
    session: AsyncSession = Depends(get_session),
):
    crews = list(
        (
            await session.scalars(
                select(Crew).where(Crew.status == status_filter).order_by(Crew.submitted_at, Crew.id).limit(200)
            )
        ).all()
    )
    result = []
    names_by_event: dict[tuple, dict[int, str]] = {}
    for crew in crews:
        event = await crew_event(session, crew)
        key = (event.race_id, event.championship_id)
        if key not in names_by_event:
            names_by_event[key] = await event_names(session, event)
        result.append(crew_payload(crew, names_by_event[key], staff, event))
    return result


# ---------------------------------------------------------------- pilot


async def create_crew_for_event(session: AsyncSession, event: CrewEvent, payload: CrewCreate, user: User) -> None:
    if not event.registration_open:
        raise HTTPException(status_code=400, detail=ERR_REGISTRATION_CLOSED)
    name = validated_name(payload.name)
    car = await validated_car(session, event, payload.car_model)
    await ensure_not_in_other_crew(session, event, user.id, None, ERR_ALREADY_IN_CREW)
    if user.id in payload.invite_user_ids:
        raise HTTPException(status_code=400, detail=ERR_INVITE_SELF)
    if 1 + len(payload.invite_user_ids) > event.crew_max_pilots:
        raise HTTPException(status_code=409, detail=ERR_CREW_FULL)
    if event.race is not None:
        taken = await session.scalar(
            select(func.count()).select_from(Crew).where(Crew.race_id == event.race_id, Crew.status != TeamApplicationStatus.rejected)
        )
        if (taken or 0) >= event.race.max_pilots:
            raise HTTPException(status_code=409, detail=ERR_EVENT_FULL)
    await ensure_race_number_free(session, event, payload.race_number)
    invitees = []
    for invitee_id in payload.invite_user_ids:
        invitees.append(await active_pilot(session, invitee_id))
        await ensure_not_in_other_crew(session, event, invitee_id, None, ERR_PILOT_IN_OTHER_CREW)
    ensure_can_enter_race(event.race, [user, *invitees])

    crew = Crew(
        race_id=event.race_id,
        championship_id=event.championship_id,
        creator_id=user.id,
        name=name,
        name_key=crew_name_key(name),
        car_model=car,
        livery=payload.livery if event.source.game == "AC" else None,
        race_number=payload.race_number,
        status=TeamApplicationStatus.pending,
        ever_approved=False,
        replacement_slots=0,
        history=[],
        submitted_at=now_utc(),
        members=[],
    )
    session.add(crew)
    add_member(crew, event, user.id, CrewMemberStatus.accepted, None, is_creator=True)
    for invitee_id in payload.invite_user_ids:
        # Invitations wait for the first approval.
        add_member(crew, event, invitee_id, CrewMemberStatus.queued, user.id)
    add_crew_history(crew, "created", user, name=name, invited=list(payload.invite_user_ids))
    await commit_crew_change(session)


@router.post("/races/{race_id}/crews", response_model=CrewListRead, status_code=status.HTTP_201_CREATED)
@limiter.limit("30/minute")
async def register_race_crew(
    race_id: int,
    request: Request,
    payload: CrewCreate,
    user: User = Depends(require_pilot_plus),
    session: AsyncSession = Depends(get_session),
):
    event = await race_event(session, race_id, lock=True)
    if event.race is None:
        raise HTTPException(status_code=400, detail=ERR_REGISTER_IN_CHAMPIONSHIP)
    await create_crew_for_event(session, event, payload, user)
    return await event_list_payload(session, event, user)


@router.post("/championships/{championship_id}/crews", response_model=CrewListRead, status_code=status.HTTP_201_CREATED)
@limiter.limit("30/minute")
async def register_championship_crew(
    championship_id: int,
    request: Request,
    payload: CrewCreate,
    user: User = Depends(require_pilot_plus),
    session: AsyncSession = Depends(get_session),
):
    event = await championship_event(session, championship_id, lock=True)
    await create_crew_for_event(session, event, payload, user)
    return await event_list_payload(session, event, user)


@router.patch("/crews/{crew_id}", response_model=CrewListRead)
@limiter.limit("60/minute")
async def update_crew(
    crew_id: int,
    request: Request,
    payload: CrewUpdate,
    user: User = Depends(require_pilot_plus),
    session: AsyncSession = Depends(get_session),
):
    crew = await get_crew_for_update(session, crew_id)
    ensure_creator(crew, user)
    event = await crew_event(session, crew)
    if not event.changes_open:
        raise HTTPException(status_code=400, detail=ERR_CHANGES_CLOSED)
    data = crew_changes(event, payload)
    changed = False
    old_car = crew.car_model
    if data.get("name") is not None:
        name = validated_name(data["name"])
        if name != crew.name:
            add_crew_history(crew, "renamed", user, old_name=crew.name, name=name)
            crew.name = name
            crew.name_key = crew_name_key(name)
            # A new name needs moderation again.
            send_to_moderation(crew)
            changed = True
    if data.get("car_model") is not None:
        car = await validated_car(session, event, data["car_model"])
        if car != crew.car_model:
            add_crew_history(crew, "car_changed", user, car_model=car)
            crew.car_model = car
            changed = True
    if data.get("race_number") is not None and data["race_number"] != crew.race_number:
        await ensure_race_number_free(session, event, data["race_number"], crew.id)
        add_crew_history(crew, "number_changed", user, race_number=data["race_number"])
        crew.race_number = data["race_number"]
        changed = True
    livery = livery_after_change(crew, data, crew.car_model != old_car)
    if livery != crew.livery:
        crew.livery = livery
        changed = True
    if changed and crew.status == TeamApplicationStatus.rejected:
        send_to_moderation(crew)
    await commit_crew_change(session)
    return await event_list_payload(session, event, user)


@router.post("/crews/{crew_id}/invitations", response_model=CrewListRead)
@limiter.limit("60/minute")
async def invite_to_crew(
    crew_id: int,
    request: Request,
    payload: CrewPilotRequest,
    user: User = Depends(require_pilot_plus),
    session: AsyncSession = Depends(get_session),
):
    crew = await get_crew_for_update(session, crew_id)
    ensure_creator(crew, user)
    event = await crew_event(session, crew)
    if not event.changes_open:
        raise HTTPException(status_code=400, detail=ERR_CHANGES_CLOSED)
    if payload.user_id == user.id:
        raise HTTPException(status_code=400, detail=ERR_INVITE_SELF)
    existing = member_for_user(crew, payload.user_id)
    if existing is not None and existing.status in ACTIVE_SEAT_STATUSES:
        raise HTTPException(status_code=409, detail=ERR_PILOT_IN_THIS_CREW)
    invitee = await active_pilot(session, payload.user_id)
    ensure_can_enter_race(event.race, [invitee])
    await ensure_not_in_other_crew(session, event, invitee.id, crew.id, ERR_PILOT_IN_OTHER_CREW)
    ensure_seats(crew, event)

    names = await event_names(session, event)
    if crew.status == TeamApplicationStatus.approved and crew.replacement_slots > 0:
        # A seat freed by a decline: the invitation goes out at once.
        crew.replacement_slots -= 1
        member = add_member(crew, event, invitee.id, CrewMemberStatus.invited, user.id)
        add_crew_history(crew, "invited", user, user_id=invitee.id, replacement=True)
        await session.flush()
        notify(
            session,
            invitee.id,
            NotificationKind.crew_invitation,
            notice(event, crew, names, member_id=member.id, inviter_id=user.id, inviter_name=pilot_name(user)),
        )
    else:
        add_member(crew, event, invitee.id, CrewMemberStatus.queued, user.id)
        add_crew_history(crew, "invited", user, user_id=invitee.id)
        send_to_moderation(crew)
    await commit_crew_change(session)
    return await event_list_payload(session, event, user)


@router.delete("/crews/{crew_id}/members/{user_id}", response_model=CrewListRead)
@limiter.limit("60/minute")
async def remove_from_crew(
    crew_id: int,
    user_id: int,
    request: Request,
    user: User = Depends(require_pilot_plus),
    session: AsyncSession = Depends(get_session),
):
    crew = await get_crew_for_update(session, crew_id)
    ensure_creator(crew, user)
    event = await crew_event(session, crew)
    if not event.changes_open:
        raise HTTPException(status_code=400, detail=ERR_CHANGES_CLOSED)
    await remove_member(session, crew, event, user_id, user)
    send_to_moderation(crew)
    await commit_crew_change(session)
    return await event_list_payload(session, event, user)


async def remove_member(session: AsyncSession, crew: Crew, event: CrewEvent, user_id: int, actor: User) -> None:
    member = member_for_user(crew, user_id)
    if member is None or member.status not in ACTIVE_SEAT_STATUSES:
        raise HTTPException(status_code=404, detail=ERR_PILOT_NOT_FOUND)
    if member.is_creator:
        raise HTTPException(status_code=400, detail=ERR_CREATOR_NOT_REMOVABLE)
    was_told = member.status in {CrewMemberStatus.invited, CrewMemberStatus.accepted}
    member.status = CrewMemberStatus.canceled
    member.responded_at = now_utc()
    add_crew_history(crew, "removed", actor, user_id=user_id)
    if was_told:
        notify(session, user_id, NotificationKind.crew_member_removed, notice(event, crew, await event_names(session, event)))


@router.delete("/crews/{crew_id}", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit("30/minute")
async def delete_crew(
    crew_id: int,
    request: Request,
    user: User = Depends(require_pilot_plus),
    session: AsyncSession = Depends(get_session),
):
    crew = await get_crew_for_update(session, crew_id)
    event = await crew_event(session, crew)
    if not is_staff(user):
        ensure_creator(crew, user)
        if not event.changes_open:
            raise HTTPException(status_code=400, detail=ERR_CHANGES_CLOSED)
    names = await event_names(session, event)
    for member in crew.members:
        if member.user_id != user.id and member.status in {CrewMemberStatus.invited, CrewMemberStatus.accepted}:
            notify(session, member.user_id, NotificationKind.crew_deleted, notice(event, crew, names))
    await session.delete(crew)
    await session.commit()


async def get_invitation(session: AsyncSession, member_id: int, user: User) -> tuple[CrewMember, Crew]:
    member = await session.scalar(select(CrewMember).where(CrewMember.id == member_id).with_for_update())
    if member is None or member.user_id != user.id:
        raise HTTPException(status_code=404, detail=ERR_INVITATION_INACTIVE)
    crew = await get_crew_for_update(session, member.crew_id)
    member = member_for_user(crew, user.id)
    if member is None or member.status != CrewMemberStatus.invited:
        raise HTTPException(status_code=409, detail=ERR_INVITATION_INACTIVE)
    return member, crew


@router.post("/crew-members/{member_id}/accept", response_model=CrewListRead)
@limiter.limit("60/minute")
async def accept_crew_invitation(
    member_id: int,
    request: Request,
    user: User = Depends(require_pilot_plus),
    session: AsyncSession = Depends(get_session),
):
    member, crew = await get_invitation(session, member_id, user)
    event = await crew_event(session, crew)
    if not event.changes_open:
        raise HTTPException(status_code=400, detail=ERR_CHANGES_CLOSED)
    if crew.status == TeamApplicationStatus.rejected:
        raise HTTPException(status_code=409, detail=ERR_CREW_REJECTED)
    ensure_can_enter_race(event.race, [user])
    await ensure_not_in_other_crew(session, event, user.id, crew.id, ERR_ALREADY_IN_CREW)
    member.status = CrewMemberStatus.accepted
    member.responded_at = now_utc()
    add_crew_history(crew, "accepted", user, user_id=user.id)
    await release_other_invitations(session, event, user, crew.id)
    names = await event_names(session, event)
    notify(session, crew.creator_id, NotificationKind.crew_invitation_accepted, notice(event, crew, names, pilot_id=user.id, pilot_name=pilot_name(user)))
    await commit_crew_change(session)
    return await event_list_payload(session, event, user)


@router.post("/crew-members/{member_id}/decline", response_model=CrewListRead)
@limiter.limit("60/minute")
async def decline_crew_invitation(
    member_id: int,
    request: Request,
    user: User = Depends(require_pilot_plus),
    session: AsyncSession = Depends(get_session),
):
    member, crew = await get_invitation(session, member_id, user)
    event = await crew_event(session, crew)
    member.status = CrewMemberStatus.declined
    member.responded_at = now_utc()
    # The creator may invite this pilot again or someone else, without moderation.
    crew.replacement_slots = (crew.replacement_slots or 0) + 1
    add_crew_history(crew, "declined", user, user_id=user.id)
    names = await event_names(session, event)
    notify(session, crew.creator_id, NotificationKind.crew_invitation_declined, notice(event, crew, names, pilot_id=user.id, pilot_name=pilot_name(user)))
    await commit_crew_change(session)
    return await event_list_payload(session, event, user)


# ---------------------------------------------------------------- moderation


async def moderation_payload(session: AsyncSession, crew_id: int, staff: User) -> dict:
    crew = await session.scalar(select(Crew).where(Crew.id == crew_id).execution_options(populate_existing=True))
    event = await crew_event(session, crew)
    return crew_payload(crew, await event_names(session, event), staff, event)


@router.post("/crews/{crew_id}/approve", response_model=CrewRead)
@limiter.limit("120/minute")
async def approve_crew(
    crew_id: int,
    request: Request,
    staff: User = Depends(require_moder_plus),
    session: AsyncSession = Depends(get_session),
):
    crew = await get_crew_for_update(session, crew_id)
    if crew.status != TeamApplicationStatus.pending:
        raise HTTPException(status_code=400, detail=ERR_NOT_PENDING)
    event = await crew_event(session, crew)
    now = now_utc()
    crew.status = TeamApplicationStatus.approved
    crew.ever_approved = True
    crew.resolved_at = now
    crew.resolved_by = staff.id
    crew.rejection_reason = None
    add_crew_history(crew, "approved", staff)
    names = await event_names(session, event)
    inviter = await session.get(User, crew.creator_id) if crew.creator_id else None
    for member in crew.members:
        if member.status != CrewMemberStatus.queued:
            continue
        member.status = CrewMemberStatus.invited
        member.invited_at = now
        notify(
            session,
            member.user_id,
            NotificationKind.crew_invitation,
            notice(event, crew, names, member_id=member.id, inviter_id=crew.creator_id, inviter_name=pilot_name(inviter)),
        )
    notify(session, crew.creator_id, NotificationKind.crew_approved, notice(event, crew, names))
    await commit_crew_change(session)
    return await moderation_payload(session, crew_id, staff)


@router.post("/crews/{crew_id}/reject", response_model=CrewRead)
@limiter.limit("120/minute")
async def reject_crew(
    crew_id: int,
    request: Request,
    payload: CrewRejectRequest,
    staff: User = Depends(require_moder_plus),
    session: AsyncSession = Depends(get_session),
):
    crew = await get_crew_for_update(session, crew_id)
    if crew.status != TeamApplicationStatus.pending:
        raise HTTPException(status_code=400, detail=ERR_NOT_PENDING)
    event = await crew_event(session, crew)
    crew.status = TeamApplicationStatus.rejected
    crew.resolved_at = now_utc()
    crew.resolved_by = staff.id
    crew.rejection_reason = payload.reason
    add_crew_history(crew, "rejected", staff, reason=payload.reason)
    names = await event_names(session, event)
    notify(session, crew.creator_id, NotificationKind.crew_rejected, notice(event, crew, names, reason=payload.reason))
    await commit_crew_change(session)
    return await moderation_payload(session, crew_id, staff)


# ---------------------------------------------------------------- staff tools


async def manual_crew_for_event(session: AsyncSession, event: CrewEvent, payload: CrewManualCreate, staff: User) -> None:
    name = validated_name(payload.name)
    car = await validated_car(session, event, payload.car_model)
    member_ids = [user_id for user_id in payload.member_user_ids if user_id != payload.creator_id]
    if 1 + len(member_ids) > event.crew_max_pilots:
        raise HTTPException(status_code=409, detail=ERR_CREW_FULL)
    await ensure_race_number_free(session, event, payload.race_number)
    pilots = []
    for user_id in [payload.creator_id, *member_ids]:
        pilots.append(await active_pilot(session, user_id))
        await ensure_not_in_other_crew(session, event, user_id, None, ERR_PILOT_IN_OTHER_CREW)
    ensure_can_enter_race(event.race, pilots)
    now = now_utc()
    crew = Crew(
        race_id=event.race_id,
        championship_id=event.championship_id,
        creator_id=payload.creator_id,
        name=name,
        name_key=crew_name_key(name),
        car_model=car,
        race_number=payload.race_number,
        status=TeamApplicationStatus.approved,
        ever_approved=True,
        replacement_slots=0,
        history=[],
        submitted_at=now,
        resolved_at=now,
        resolved_by=staff.id,
        members=[],
    )
    session.add(crew)
    add_member(crew, event, payload.creator_id, CrewMemberStatus.accepted, None, is_creator=True)
    for user_id in member_ids:
        add_member(crew, event, user_id, CrewMemberStatus.accepted, staff.id)
    add_crew_history(crew, "registered_by_staff", staff, name=name, members=[payload.creator_id, *member_ids])
    await session.flush()
    names = await event_names(session, event)
    for user_id in [payload.creator_id, *member_ids]:
        notify(session, user_id, NotificationKind.crew_member_added, notice(event, crew, names))
    for user_id in [payload.creator_id, *member_ids]:
        await release_other_invitations(session, event, await session.get(User, user_id), crew.id)
    await commit_crew_change(session)


@router.post("/races/{race_id}/crews/manual", response_model=CrewListRead, status_code=status.HTTP_201_CREATED)
@limiter.limit("60/minute")
async def register_race_crew_manually(
    race_id: int,
    request: Request,
    payload: CrewManualCreate,
    staff: User = Depends(require_moder_plus),
    session: AsyncSession = Depends(get_session),
):
    event = await race_event(session, race_id, lock=True)
    await manual_crew_for_event(session, event, payload, staff)
    return await event_list_payload(session, event, staff)


@router.post("/championships/{championship_id}/crews/manual", response_model=CrewListRead, status_code=status.HTTP_201_CREATED)
@limiter.limit("60/minute")
async def register_championship_crew_manually(
    championship_id: int,
    request: Request,
    payload: CrewManualCreate,
    staff: User = Depends(require_moder_plus),
    session: AsyncSession = Depends(get_session),
):
    event = await championship_event(session, championship_id, lock=True)
    await manual_crew_for_event(session, event, payload, staff)
    return await event_list_payload(session, event, staff)


@router.patch("/crews/{crew_id}/staff", response_model=CrewListRead)
@limiter.limit("120/minute")
async def staff_update_crew(
    crew_id: int,
    request: Request,
    payload: CrewUpdate,
    staff: User = Depends(require_moder_plus),
    session: AsyncSession = Depends(get_session),
):
    crew = await get_crew_for_update(session, crew_id)
    event = await crew_event(session, crew)
    data = crew_changes(event, payload)
    if data.get("name") is not None:
        name = validated_name(data["name"])
        if name != crew.name:
            add_crew_history(crew, "renamed", staff, old_name=crew.name, name=name)
            crew.name = name
            crew.name_key = crew_name_key(name)
    if data.get("car_model") is not None:
        car = await validated_car(session, event, data["car_model"])
        crew.livery = livery_after_change(crew, data, car != crew.car_model)
        crew.car_model = car
    elif "livery" in data:
        crew.livery = data["livery"]
    if data.get("race_number") is not None and data["race_number"] != crew.race_number:
        await ensure_race_number_free(session, event, data["race_number"], crew.id)
        crew.race_number = data["race_number"]
    await commit_crew_change(session)
    return await event_list_payload(session, event, staff)


@router.post("/crews/{crew_id}/staff/members", response_model=CrewListRead)
@limiter.limit("120/minute")
async def staff_add_crew_member(
    crew_id: int,
    request: Request,
    payload: CrewPilotRequest,
    staff: User = Depends(require_moder_plus),
    session: AsyncSession = Depends(get_session),
):
    crew = await get_crew_for_update(session, crew_id)
    event = await crew_event(session, crew)
    existing = member_for_user(crew, payload.user_id)
    if existing is not None and existing.status == CrewMemberStatus.accepted:
        raise HTTPException(status_code=409, detail=ERR_PILOT_IN_THIS_CREW)
    pilot = await active_pilot(session, payload.user_id)
    ensure_can_enter_race(event.race, [pilot])
    await ensure_not_in_other_crew(session, event, pilot.id, crew.id, ERR_PILOT_IN_OTHER_CREW)
    # A pending invitation of this pilot already holds a seat.
    if existing is None or existing.status not in ACTIVE_SEAT_STATUSES:
        ensure_seats(crew, event)
    add_member(crew, event, pilot.id, CrewMemberStatus.accepted, staff.id)
    add_crew_history(crew, "added_by_staff", staff, user_id=pilot.id)
    await release_other_invitations(session, event, pilot, crew.id)
    notify(session, pilot.id, NotificationKind.crew_member_added, notice(event, crew, await event_names(session, event)))
    await commit_crew_change(session)
    return await event_list_payload(session, event, staff)


@router.delete("/crews/{crew_id}/staff/members/{user_id}", response_model=CrewListRead)
@limiter.limit("120/minute")
async def staff_remove_crew_member(
    crew_id: int,
    user_id: int,
    request: Request,
    staff: User = Depends(require_moder_plus),
    session: AsyncSession = Depends(get_session),
):
    crew = await get_crew_for_update(session, crew_id)
    event = await crew_event(session, crew)
    await remove_member(session, crew, event, user_id, staff)
    await commit_crew_change(session)
    return await event_list_payload(session, event, staff)
