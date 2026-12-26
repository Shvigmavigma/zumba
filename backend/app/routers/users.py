from datetime import datetime, timezone

import asyncio
import csv
import io
import json
import zipfile
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from xml.etree import ElementTree as ET

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, Response, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import Numeric, String, cast, delete, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.avatar_uploads import ensure_avatar_upload_allowed, mark_avatar_uploaded, remove_avatar_file, save_avatar_file
from app.config import get_settings
from app.iracing_ids import ensure_iracing_id_free, pending_iracing_id
from app.database_backup import create_database_backup, restore_database_backup
from app.db import SessionLocal, db_initialization_lock, engine, get_session, init_db
from app.deps import as_utc, clear_expired_timeout, ensure_not_system_admin, ensure_user_role_change_allowed, get_current_user, is_system_admin, require_admin, require_moder_plus, require_pilot_plus, require_system_admin
from app.models import RACE_GAMES, Appeal, Banner, Championship, ModerationHistory, Penalty, PilotMedal, PilotRoleBadge, Race, RaceFanVote, RaceRegistration, RaceStatus, Role, Setup, SteamBlacklistEntry, Team, TeamApplication, TeamCreationRequest, TeamLiveryArchive, TeamLiveryImage, TeamRaceRegistration, User, UserConsent, UserLivery, UserLiveryImage, UserStatus, utc_now
from app.pilot_roles import card_look_allowed, mark_roles_on_card
from app.privacy import record_consent
from app.routers.app_settings import load_runtime_settings
from app.race_videos import remove_race_video_file
from app.rate_limit import limiter
from app.seed import seed_defaults
from app.schemas import AdminDangerDeleteRequest, ModerationHistoryRead, ModerationRejectRequest, PilotMedalAdminRead, PilotMedalAward, PilotRoleAssignmentUpdate, PilotRoleCreate, PilotRoleRead, PilotRoleUpdate, ProfileAnalyticsRead, RoleUpdate, SteamBlacklistEntryCreate, SteamBlacklistEntryRead, SteamBlacklistEntryUpdate, TimeoutRequest, UserAdminRead, UserAdminUpdate, UserLiveryCatalogRead, UserLiveryRead, UserModerationRead, UserPrivate, UserPublic, UserUpdate
from app.security import hash_password, verify_password
from app.services import SR_TARGET, clamp_sr, has_classes, is_disqualified, is_unrated, manual_adjustment_time, pilot_result_rows, recalculate_all_ratings, record_manual_adjustment, result_rows, set_user_game_rating, user_game_rating_state
from app.team_livery_uploads import (
    create_team_livery_archives_export,
    remove_team_livery_archive_file,
    remove_team_livery_image_file,
)
from app.user_livery_uploads import (
    UPLOAD_BATCH_MAX_BYTES,
    UPLOAD_CHUNK_SIZE,
    build_user_livery_upload_archive,
    copy_user_livery_images,
    create_user_livery_upload_session,
    create_user_livery_package,
    get_user_livery_upload_session,
    prune_user_livery_packages,
    remove_user_livery_upload_session,
    remove_user_livery_package,
    store_user_livery_upload_chunks,
    user_livery_asset_path,
)


router = APIRouter()
settings = get_settings()


def _xlsx_column_index(reference: str) -> int:
    letters = "".join(char for char in reference if char.isalpha()).upper()
    index = 0
    for char in letters:
        index = index * 26 + ord(char) - ord("A") + 1
    return max(index - 1, 0)


def parse_steam_blacklist_rows(raw: bytes, filename: str | None) -> tuple[list[tuple[str, str]], list[str]]:
    """Read the two-column Steam ID/reason format used by the admin template."""
    suffix = (filename or "").lower().rsplit(".", 1)[-1] if "." in (filename or "") else ""
    rows: list[list[str]] = []
    if suffix in {"csv", "tsv"}:
        delimiter = "\t" if suffix == "tsv" else ","
        try:
            rows = [[str(cell or "").strip() for cell in row] for row in csv.reader(io.StringIO(raw.decode("utf-8-sig")), delimiter=delimiter)]
        except (UnicodeDecodeError, csv.Error) as exc:
            raise ValueError("Не удалось прочитать CSV-файл") from exc
    else:
        try:
            with zipfile.ZipFile(io.BytesIO(raw)) as archive:
                shared_values: list[str] = []
                if "xl/sharedStrings.xml" in archive.namelist():
                    shared_root = ET.fromstring(archive.read("xl/sharedStrings.xml"))
                    shared_values = ["".join(node.itertext()).strip() for node in shared_root.findall(".//{*}si")]
                sheet_name = "xl/worksheets/sheet1.xml"
                if sheet_name not in archive.namelist():
                    raise ValueError("В Excel-файле не найден первый лист")
                root = ET.fromstring(archive.read(sheet_name))
                for row_node in root.findall(".//{*}row"):
                    cells: dict[int, str] = {}
                    for cell in row_node.findall("{*}c"):
                        value_node = cell.find("{*}v")
                        if value_node is None:
                            inline_node = cell.find(".//{*}t")
                            value = "" if inline_node is None else "".join(inline_node.itertext())
                        else:
                            value = value_node.text or ""
                            if cell.attrib.get("t") == "s":
                                try:
                                    value = shared_values[int(value)]
                                except (ValueError, IndexError):
                                    value = ""
                        cells[_xlsx_column_index(cell.attrib.get("r", "A1"))] = str(value).strip()
                    if cells:
                        width = max(cells) + 1
                        rows.append([cells.get(index, "") for index in range(width)])
        except (zipfile.BadZipFile, ET.ParseError, OSError) as exc:
            raise ValueError("Загрузите корректный файл Excel (.xlsx) или CSV") from exc

    rows = [row for row in rows if any(cell.strip() for cell in row)]
    if not rows:
        return [], ["Файл не содержит строк"]
    normalized_headers = {str(value).strip().lower().replace("_", " "): index for index, value in enumerate(rows[0])}
    steam_index = next((normalized_headers[key] for key in ("steam id", "steamid", "id") if key in normalized_headers), 0)
    reason_index = next((normalized_headers[key] for key in ("reason", "причина") if key in normalized_headers), 1)
    has_header = any(key in normalized_headers for key in ("steam id", "steamid", "id", "reason", "причина"))
    data_rows = rows[1:] if has_header else rows
    entries: list[tuple[str, str]] = []
    errors: list[str] = []
    for row_number, row in enumerate(data_rows, 2 if has_header else 1):
        steam_id = row[steam_index].strip().lstrip("'") if steam_index < len(row) else ""
        reason = row[reason_index].strip() if reason_index < len(row) else ""
        if not steam_id and not reason:
            continue
        if not steam_id.isdigit():
            errors.append(f"Строка {row_number}: Steam ID должен содержать только цифры")
            continue
        if not reason:
            errors.append(f"Строка {row_number}: укажите причину")
            continue
        entries.append((steam_id[:50], reason[:1000]))
    return entries, errors


def moderation_request_snapshot(user: User, request_type: str, *, include_private: bool = False) -> dict:
    if request_type == "profile":
        return dict(user.pending_profile_changes) if isinstance(user.pending_profile_changes, dict) else {}
    fields = ["login", "first_name", "last_name", "nickname", "pilot_number", "country", "discord", "games", "favorite_car", "avatar_color"]
    if include_private:
        fields.insert(1, "email")
    return {field: getattr(user, field) for field in fields}


def add_moderation_history(
    session: AsyncSession,
    user: User,
    request_type: str,
    resolution: str,
    resolved_by: int,
    rejection_reason: str | None = None,
    snapshot: dict | None = None,
) -> None:
    """``snapshot``: what was approved, when it did not come from the pilot's own request."""
    session.add(
        ModerationHistory(
            user_id=user.id,
            request_type=request_type,
            resolution=resolution,
            login=user.login,
            first_name=user.first_name,
            last_name=user.last_name,
            nickname=user.nickname,
            pilot_number=user.pilot_number,
            steam_id=user.steam_id,
            device_fingerprint=user.device_fingerprint,
            device_label=user.device_label,
            ip_fingerprint=user.ip_fingerprint,
            pending_profile_changes=snapshot or (dict(user.pending_profile_changes) if isinstance(user.pending_profile_changes, dict) else None),
            rejection_reason=rejection_reason,
            request_snapshot=snapshot or moderation_request_snapshot(user, request_type),
            resolved_by=resolved_by,
        )
    )


async def device_group_logins(session: AsyncSession, fingerprints: set[str]) -> dict[str, list[str]]:
    if not fingerprints:
        return {}
    rows = await session.execute(
        select(User.device_fingerprint, User.login)
        .where(User.device_fingerprint.in_(fingerprints))
        .order_by(User.device_fingerprint, User.created_at, User.id)
    )
    groups: dict[str, list[str]] = defaultdict(list)
    for fingerprint, login in rows.all():
        if fingerprint:
            groups[fingerprint].append(login)
    return dict(groups)


def device_group_data(user: User, groups: dict[str, list[str]]) -> tuple[int, list[str]]:
    if not user.device_fingerprint:
        return 1, []
    logins = groups.get(user.device_fingerprint, [])
    return max(len(logins), 1), [login for login in logins if login != user.login]


def device_id_preview(fingerprint: str | None) -> str | None:
    """Return a lookup-safe prefix, never the raw browser cookie."""
    return fingerprint[:16] if fingerprint else None


async def ip_group_logins(session: AsyncSession, fingerprints: set[str]) -> dict[str, list[str]]:
    if not fingerprints:
        return {}
    rows = await session.execute(
        select(User.ip_fingerprint, User.login)
        .where(User.ip_fingerprint.in_(fingerprints))
        .order_by(User.ip_fingerprint, User.created_at, User.id)
    )
    groups: dict[str, list[str]] = defaultdict(list)
    for fingerprint, login in rows.all():
        if fingerprint:
            groups[fingerprint].append(login)
    return dict(groups)


def ip_group_data(user: User, groups: dict[str, list[str]]) -> tuple[int, list[str]]:
    if not user.ip_fingerprint:
        return 1, []
    logins = groups.get(user.ip_fingerprint, [])
    return max(len(logins), 1), [login for login in logins if login != user.login]


def user_response(
    user: User,
    team_name: str | None = None,
    team_abbreviation: str | None = None,
    private: bool = False,
    include_steam_id: bool = False,
) -> dict:
    schema = UserPrivate if private else UserPublic
    data = schema.model_validate(user).model_dump()
    data["team_name"] = team_name
    data["team_abbreviation"] = team_abbreviation
    data["pilot_roles"] = [] if not private and user.show_pilot_roles is False else mark_roles_on_card(user, data["pilot_roles"])
    data["is_system_admin"] = is_system_admin(user)
    if include_steam_id:
        data["steam_id"] = user.steam_id
    return data


async def user_team_info(session: AsyncSession, user: User) -> tuple[str | None, str | None]:
    if user.team_id is None:
        return None, None
    team = await session.get(Team, user.team_id)
    return (team.name, team.abbreviation) if team else (None, None)


async def set_user_avatar(session: AsyncSession, user: User, file: UploadFile) -> dict:
    ensure_avatar_upload_allowed(user)
    previous_avatar_url = user.avatar_url
    new_avatar_url = await save_avatar_file(file, "users", user.id, settings.max_user_avatar_upload_mb)
    user.avatar_url = new_avatar_url
    mark_avatar_uploaded(user)
    try:
        await session.commit()
    except Exception:
        await session.rollback()
        remove_avatar_file(new_avatar_url)
        raise
    await session.refresh(user)
    remove_avatar_file(previous_avatar_url)
    team_name, team_abbreviation = await user_team_info(session, user)
    return user_response(user, team_name, team_abbreviation, private=True)


def ensure_danger_request(payload: AdminDangerDeleteRequest, admin: User, expected_confirmation: str) -> None:
    if payload.confirmation.strip() != expected_confirmation or payload.confirmation_repeat.strip() != expected_confirmation:
        raise HTTPException(status_code=400, detail="Confirmation phrase is invalid")
    danger_hash = settings.admin_danger_password_hash.strip()
    if not danger_hash:
        raise HTTPException(status_code=503, detail="Danger password is not configured")
    try:
        password_matches = verify_password(payload.password, danger_hash)
    except (TypeError, ValueError) as exc:
        raise HTTPException(status_code=503, detail="Danger password hash is invalid") from exc
    if not password_matches:
        raise HTTPException(status_code=403, detail="Danger password is invalid")


async def reassign_restricted_user_references(
    session: AsyncSession,
    user_ids: list[int],
    admin_id: int,
) -> None:
    await session.execute(update(Championship).where(Championship.creator_id.in_(user_ids)).values(creator_id=admin_id))
    await session.execute(update(Race).where(Race.creator_id.in_(user_ids)).values(creator_id=admin_id))
    await session.execute(update(Penalty).where(Penalty.issuer_id.in_(user_ids)).values(issuer_id=admin_id))


PROFILE_REQUIRED_FIELDS = {"email", "first_name", "last_name", "nickname", "avatar_color", "games"}
ADMIN_UNIQUE_FIELDS = {"email", "login", "steam_id"}


async def ensure_unique_user_fields(session: AsyncSession, data: dict, user_id: int) -> None:
    for field in ADMIN_UNIQUE_FIELDS & data.keys():
        value = str(data[field]) if field == "email" else data[field]
        existing = await session.scalar(select(User).where(getattr(User, field) == value, User.id != user_id))
        if existing is not None:
            raise HTTPException(status_code=409, detail=f"{field.replace('_', ' ').title()} already exists")
    if data.get("iracing_id"):
        await ensure_iracing_id_free(session, data["iracing_id"], user_id)


def rating_sort_expr(rating_game: str):
    game = rating_game if rating_game in RACE_GAMES else RACE_GAMES[0]
    return func.coalesce(cast(User.game_ratings[game]["rating"].astext, Numeric(8, 2)), User.rating)


def user_sort_columns(sort: str, rating_game: str = RACE_GAMES[0]) -> tuple:
    rating_expr = rating_sort_expr(rating_game)
    if sort == "alpha_desc":
        return (func.lower(User.nickname).desc(), func.lower(User.login).desc(), User.id.desc())
    if sort == "alpha_asc":
        return (func.lower(User.nickname).asc(), func.lower(User.login).asc(), User.id.asc())
    if sort == "rating_asc":
        return (rating_expr.asc(), User.sr.desc(), func.lower(User.nickname).asc(), User.id.asc())
    if sort == "sr_desc":
        return (User.sr.desc(), rating_expr.desc(), func.lower(User.nickname).asc(), User.id.asc())
    if sort == "sr_asc":
        return (User.sr.asc(), rating_expr.desc(), func.lower(User.nickname).asc(), User.id.asc())
    return (rating_expr.desc(), User.sr.desc(), func.lower(User.nickname).asc(), User.id.asc())


def row_best_laps(row: dict) -> tuple[tuple[str, object], ...]:
    """A result row's best laps by session; none where the stewards annulled the pilot's laps."""
    if row.get("laps_annulled") is True:
        return ()
    return (("qualification", row.get("qualification_best_lap_ms")), ("race", row.get("best_lap_ms")))


@router.get("/pilots", response_model=list[UserPublic])
@limiter.limit("1200/minute")
async def list_pilots(
    request: Request,
    search: str | None = None,
    country: str | None = None,
    sort: str = "rating_desc",
    rating_game: str = RACE_GAMES[0],
    offset: int = 0,
    limit: int = 50,
    session: AsyncSession = Depends(get_session),
):
    limit = min(limit, 100)
    stmt = (
        select(User, Team.name, Team.abbreviation)
        .outerjoin(Team, Team.id == User.team_id)
        .where(User.status == UserStatus.active)
    )
    if country:
        stmt = stmt.where(User.country == country)
    if search:
        like = f"%{search}%"
        stmt = stmt.where(
            or_(
                User.login.ilike(like),
                User.nickname.ilike(like),
                User.first_name.ilike(like),
                User.last_name.ilike(like),
                cast(User.pilot_number, String).ilike(like),
                Team.name.ilike(like),
                Team.abbreviation.ilike(like),
            )
        )
    rows = (await session.execute(stmt.order_by(*user_sort_columns(sort, rating_game)).offset(offset).limit(limit))).all()
    return [user_response(user, team_name, team_abbreviation) for user, team_name, team_abbreviation in rows]


@router.get("/moderation/pending", response_model=list[UserModerationRead])
@limiter.limit("3/minute")
async def pending_users(request: Request, moderator: User = Depends(require_moder_plus), session: AsyncSession = Depends(get_session)):
    rows = (
        await session.execute(
            select(User, Team.name, Team.abbreviation)
            .outerjoin(Team, Team.id == User.team_id)
            .where(
                or_(
                    User.status == UserStatus.unapproved,
                    # JSONB may contain a literal ``null`` from older rows;
                    # only an object represents an actual pending change set.
                    func.jsonb_typeof(User.pending_profile_changes) == "object",
                )
            )
            .order_by(User.created_at)
        )
    ).all()
    blocked_by_steam: dict[str, str] = {}
    steam_ids = [user.steam_id for user, _, _ in rows if user.steam_id]
    if steam_ids:
        blocked_entries = (
            await session.scalars(select(SteamBlacklistEntry).where(SteamBlacklistEntry.steam_id.in_(steam_ids)))
        ).all()
        blocked_by_steam = {entry.steam_id: entry.reason for entry in blocked_entries}
    device_groups = await device_group_logins(
        session,
        {user.device_fingerprint for user, _, _ in rows if user.device_fingerprint},
    ) if moderator.role == Role.admin else {}
    ip_groups = await ip_group_logins(
        session,
        {user.ip_fingerprint for user, _, _ in rows if user.ip_fingerprint},
    ) if moderator.role == Role.admin else {}
    requested_ids = {iracing_id for user, _, _ in rows if (iracing_id := pending_iracing_id(user))}
    taken_ids = set((await session.scalars(select(User.iracing_id).where(User.iracing_id.in_(requested_ids)))).all()) if requested_ids else set()
    result = []
    for user, team_name, team_abbreviation in rows:
        data = user_response(user, team_name, team_abbreviation)
        if moderator.role == Role.admin:
            data["steam_id"] = user.steam_id
            data["device_label"] = user.device_label
            data["device_id"] = device_id_preview(user.device_fingerprint)
            data["same_device_account_count"], data["same_device_logins"] = device_group_data(user, device_groups)
            data["ip_id"] = device_id_preview(user.ip_fingerprint)
            data["same_ip_account_count"], data["same_ip_logins"] = ip_group_data(user, ip_groups)
        data["iracing_id"] = user.iracing_id
        data["iracing_id_taken"] = pending_iracing_id(user) in taken_ids - {user.iracing_id}
        pending_changes = user.pending_profile_changes
        data["pending_profile_changes"] = (
            {key: value for key, value in pending_changes.items() if key != "email"}
            if isinstance(pending_changes, dict)
            else None
        )
        blacklist_reason = blocked_by_steam.get(user.steam_id)
        data["steam_blacklisted"] = blacklist_reason is not None
        data["steam_blacklist_reason"] = blacklist_reason
        result.append(data)
    return result


@router.get("/moderation/history", response_model=list[ModerationHistoryRead])
@limiter.limit("60/minute")
async def moderation_history(
    request: Request,
    moderator: User = Depends(require_moder_plus),
    session: AsyncSession = Depends(get_session),
):
    rows = list(
        (
            await session.scalars(
                select(ModerationHistory).order_by(ModerationHistory.resolved_at.desc(), ModerationHistory.id.desc()).limit(500)
            )
        ).all()
    )
    device_groups = await device_group_logins(
        session,
        {row.device_fingerprint for row in rows if row.device_fingerprint},
    ) if moderator.role == Role.admin else {}
    ip_groups = await ip_group_logins(
        session,
        {row.ip_fingerprint for row in rows if row.ip_fingerprint},
    ) if moderator.role == Role.admin else {}
    result = []
    for row in rows:
        data = ModerationHistoryRead.model_validate(row).model_dump()
        if moderator.role != Role.admin:
            data["steam_id"] = None
            if isinstance(data["pending_profile_changes"], dict):
                data["pending_profile_changes"] = {key: value for key, value in data["pending_profile_changes"].items() if key != "email"}
            if isinstance(data["request_snapshot"], dict):
                data["request_snapshot"] = {key: value for key, value in data["request_snapshot"].items() if key != "email"}
        else:
            data["device_label"] = row.device_label
            data["device_id"] = device_id_preview(row.device_fingerprint)
            data["same_device_account_count"] = max(len(device_groups.get(row.device_fingerprint, [])), 1) if row.device_fingerprint else 1
            data["same_device_logins"] = [login for login in device_groups.get(row.device_fingerprint, []) if login != row.login]
            data["ip_id"] = device_id_preview(row.ip_fingerprint)
            data["same_ip_account_count"] = max(len(ip_groups.get(row.ip_fingerprint, [])), 1) if row.ip_fingerprint else 1
            data["same_ip_logins"] = [login for login in ip_groups.get(row.ip_fingerprint, []) if login != row.login]
        result.append(data)
    return result


@router.get("/admin", response_model=list[UserAdminRead])
@limiter.limit("600/minute")
async def admin_user_list(
    request: Request,
    _: User = Depends(require_admin),
    search: str | None = None,
    search_by: str = "all",
    sort: str = "rating_desc",
    rating_game: str = RACE_GAMES[0],
    offset: int = 0,
    limit: int = 100,
    session: AsyncSession = Depends(get_session),
):
    stmt = select(User, Team.name, Team.abbreviation).outerjoin(Team, Team.id == User.team_id)
    if search:
        like = f"%{search}%"
        search_fields = {
            "id": cast(User.id, String).ilike(like),
            "login": User.login.ilike(like),
            "email": User.email.ilike(like),
            "name": or_(
                User.first_name.ilike(like),
                User.last_name.ilike(like),
                func.concat(User.first_name, " ", User.last_name).ilike(like),
                func.concat(User.last_name, " ", User.first_name).ilike(like),
            ),
            "nickname": User.nickname.ilike(like),
            "pilot_number": cast(User.pilot_number, String).ilike(like),
            "steam_id": User.steam_id.ilike(like),
            "device_id": User.device_fingerprint.ilike(like),
            "ip_id": User.ip_fingerprint.ilike(like),
            "device": User.device_label.ilike(like),
            "team": or_(Team.name.ilike(like), Team.abbreviation.ilike(like)),
            "country": User.country.ilike(like),
            "role": cast(User.role, String).ilike(like),
            "status": cast(User.status, String).ilike(like),
        }
        condition = search_fields.get(search_by)
        if condition is None:
            condition = or_(*search_fields.values())
        stmt = stmt.where(condition)
    rows = (
        await session.execute(
            stmt
            .order_by(*user_sort_columns(sort, rating_game))
            .offset(offset)
            .limit(min(limit, 200))
        )
    ).all()
    users = [user for user, _, _ in rows]
    now = datetime.now(timezone.utc)
    has_expired_timeouts = False
    for user in users:
        has_expired_timeouts = clear_expired_timeout(user, now) or has_expired_timeouts
    if has_expired_timeouts:
        await session.commit()
        for user in users:
            await session.refresh(user)
    device_groups = await device_group_logins(
        session,
        {user.device_fingerprint for user in users if user.device_fingerprint},
    )
    ip_groups = await ip_group_logins(
        session,
        {user.ip_fingerprint for user in users if user.ip_fingerprint},
    )
    result = []
    for user, team_name, team_abbreviation in rows:
        data = user_response(user, team_name, team_abbreviation, private=True, include_steam_id=True)
        data["device_label"] = user.device_label
        data["device_id"] = device_id_preview(user.device_fingerprint)
        data["same_device_account_count"], data["same_device_logins"] = device_group_data(user, device_groups)
        data["ip_id"] = device_id_preview(user.ip_fingerprint)
        data["same_ip_account_count"], data["same_ip_logins"] = ip_group_data(user, ip_groups)
        result.append(data)
    return result


@router.get("/admin/steam-blacklist", response_model=list[SteamBlacklistEntryRead])
@limiter.limit("120/minute")
async def list_steam_blacklist(
    request: Request,
    _: User = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
):
    return list((await session.scalars(select(SteamBlacklistEntry).order_by(SteamBlacklistEntry.created_at.desc(), SteamBlacklistEntry.id.desc()))).all())


@router.get("/admin/pilot-roles", response_model=list[PilotRoleRead])
@limiter.limit("120/minute")
async def list_pilot_roles(
    request: Request,
    _: User = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
):
    return list((await session.scalars(select(PilotRoleBadge).order_by(func.lower(PilotRoleBadge.name), PilotRoleBadge.id))).all())


@router.post("/admin/pilot-roles", response_model=PilotRoleRead, status_code=status.HTTP_201_CREATED)
@limiter.limit("60/minute")
async def create_pilot_role(
    payload: PilotRoleCreate,
    request: Request,
    _: User = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
):
    role = PilotRoleBadge(
        name=payload.name.strip(),
        display_mode=payload.display_mode,
        border_color=payload.border_color,
        game=payload.game,
    )
    session.add(role)
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(status_code=409, detail="Такая роль уже существует") from exc
    await session.refresh(role)
    return role


@router.post("/admin/pilot-roles/{role_id}/image", response_model=PilotRoleRead)
@limiter.limit("60/minute")
async def upload_pilot_role_image(
    role_id: int,
    request: Request,
    file: UploadFile = File(...),
    _: User = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
):
    role = await session.get(PilotRoleBadge, role_id)
    if role is None:
        raise HTTPException(status_code=404, detail="Роль не найдена")
    previous_image_url = role.image_url
    role.image_url = await save_avatar_file(file, "pilot-roles", role.id, settings.max_user_avatar_upload_mb)
    try:
        await session.commit()
    except Exception:
        await session.rollback()
        remove_avatar_file(role.image_url)
        raise
    await session.refresh(role)
    remove_avatar_file(previous_image_url)
    return role


@router.patch("/admin/pilot-roles/{role_id}", response_model=PilotRoleRead)
@limiter.limit("60/minute")
async def update_pilot_role(
    role_id: int,
    payload: PilotRoleUpdate,
    request: Request,
    _: User = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
):
    role = await session.get(PilotRoleBadge, role_id)
    if role is None:
        raise HTTPException(status_code=404, detail="Роль не найдена")
    data = payload.model_dump(exclude_unset=True)
    for field, value in data.items():
        # An empty game is a choice of its own: back to the default.
        if value is not None or field == "game":
            setattr(role, field, value)
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(status_code=409, detail="Такая роль уже существует") from exc
    await session.refresh(role)
    return role


@router.delete("/admin/pilot-roles/{role_id}", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit("60/minute")
async def delete_pilot_role(
    role_id: int,
    request: Request,
    _: User = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
):
    role = await session.get(PilotRoleBadge, role_id)
    if role is None:
        raise HTTPException(status_code=404, detail="Роль не найдена")
    image_url = role.image_url
    role.pilots = []
    await session.delete(role)
    await session.commit()
    remove_avatar_file(image_url)


@router.put("/{user_id}/pilot-roles", response_model=UserAdminRead)
@limiter.limit("60/minute")
async def set_user_pilot_roles(
    user_id: int,
    payload: PilotRoleAssignmentUpdate,
    request: Request,
    admin: User = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
):
    user = await session.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    ensure_not_system_admin(user)
    role_ids = list(dict.fromkeys(int(role_id) for role_id in payload.role_ids))
    roles = list((await session.scalars(select(PilotRoleBadge).where(PilotRoleBadge.id.in_(role_ids)))).all()) if role_ids else []
    if len(roles) != len(role_ids):
        raise HTTPException(status_code=400, detail="Одна или несколько ролей не найдены")
    user.pilot_roles = sorted(roles, key=lambda role: (role.name.lower(), role.id))
    await session.commit()
    await session.refresh(user)
    team_name, team_abbreviation = await user_team_info(session, user)
    return user_response(user, team_name, team_abbreviation, private=True, include_steam_id=True)


def medal_admin_row(medal: PilotMedal, user: User) -> PilotMedalAdminRead:
    return PilotMedalAdminRead(
        id=medal.id,
        medal=medal.medal,
        awarded_at=medal.awarded_at,
        user_id=user.id,
        nickname=user.nickname,
        first_name=user.first_name,
        last_name=user.last_name,
        pilot_number=user.pilot_number,
        avatar_url=user.avatar_url,
        avatar_color=user.avatar_color,
    )


@router.get("/admin/medals", response_model=list[PilotMedalAdminRead])
@limiter.limit("60/minute")
async def list_pilot_medals(
    request: Request,
    _: User = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
):
    """Every medal awarded so far, newest first, with whose it is."""
    rows = (await session.execute(
        select(PilotMedal, User)
        .join(User, User.id == PilotMedal.user_id)
        .order_by(PilotMedal.awarded_at.desc(), PilotMedal.id.desc())
    )).all()
    return [medal_admin_row(medal, user) for medal, user in rows]


@router.post("/{user_id}/medals", response_model=PilotMedalAdminRead, status_code=status.HTTP_201_CREATED)
@limiter.limit("60/minute")
async def award_pilot_medal(
    user_id: int,
    payload: PilotMedalAward,
    request: Request,
    admin: User = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
):
    user = await session.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="Пилот не найден")
    existing = await session.scalar(select(PilotMedal).where(PilotMedal.user_id == user.id, PilotMedal.medal == payload.medal))
    if existing is not None:
        raise HTTPException(status_code=409, detail="У пилота уже есть эта медаль")
    medal = PilotMedal(user_id=user.id, medal=payload.medal, awarded_by_id=admin.id)
    session.add(medal)
    await session.commit()
    await session.refresh(medal)
    return medal_admin_row(medal, user)


@router.delete("/{user_id}/medals/{medal_id}", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit("60/minute")
async def revoke_pilot_medal(
    user_id: int,
    medal_id: int,
    request: Request,
    _: User = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
):
    medal = await session.get(PilotMedal, medal_id)
    if medal is None or medal.user_id != user_id:
        raise HTTPException(status_code=404, detail="Медаль не найдена")
    await session.delete(medal)
    await session.commit()


@router.post("/admin/steam-blacklist", response_model=SteamBlacklistEntryRead)
@limiter.limit("60/minute")
async def add_steam_blacklist_entry(
    payload: SteamBlacklistEntryCreate,
    request: Request,
    _: User = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
):
    steam_id = payload.steam_id.strip()
    reason = payload.reason.strip()
    existing = await session.scalar(select(SteamBlacklistEntry).where(SteamBlacklistEntry.steam_id == steam_id))
    if existing is None:
        existing = SteamBlacklistEntry(steam_id=steam_id, reason=reason)
        session.add(existing)
    else:
        existing.reason = reason
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(status_code=409, detail="Этот Steam ID уже есть в чёрном списке") from exc
    await session.refresh(existing)
    return existing


@router.patch("/admin/steam-blacklist/{entry_id}", response_model=SteamBlacklistEntryRead)
@limiter.limit("60/minute")
async def update_steam_blacklist_entry(
    entry_id: int,
    payload: SteamBlacklistEntryUpdate,
    request: Request,
    _: User = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
):
    entry = await session.get(SteamBlacklistEntry, entry_id)
    if entry is None:
        raise HTTPException(status_code=404, detail="Запись чёрного списка не найдена")
    entry.steam_id = payload.steam_id.strip()
    entry.reason = payload.reason.strip()
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(status_code=409, detail="Этот Steam ID уже есть в чёрном списке") from exc
    await session.refresh(entry)
    return entry


@router.delete("/admin/steam-blacklist/{entry_id}", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit("60/minute")
async def delete_steam_blacklist_entry(
    entry_id: int,
    request: Request,
    _: User = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
):
    entry = await session.get(SteamBlacklistEntry, entry_id)
    if entry is None:
        raise HTTPException(status_code=404, detail="Запись чёрного списка не найдена")
    await session.delete(entry)
    await session.commit()


@router.post("/admin/steam-blacklist/import")
@limiter.limit("10/minute")
async def import_steam_blacklist(
    request: Request,
    file: UploadFile = File(...),
    _: User = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
):
    raw = await file.read()
    if len(raw) > 5 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Файл слишком большой (максимум 5 МБ)")
    try:
        entries, errors = parse_steam_blacklist_rows(raw, file.filename)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not entries and errors:
        raise HTTPException(status_code=400, detail="; ".join(errors[:5]))
    incoming_ids = {steam_id for steam_id, _ in entries}
    existing_entries = list(
        (
            await session.scalars(
                select(SteamBlacklistEntry).where(SteamBlacklistEntry.steam_id.in_(incoming_ids))
            )
        ).all()
    ) if incoming_ids else []
    by_steam = {entry.steam_id: entry for entry in existing_entries}
    imported = 0
    updated = 0
    for steam_id, reason in entries:
        entry = by_steam.get(steam_id)
        if entry is None:
            entry = SteamBlacklistEntry(steam_id=steam_id, reason=reason)
            session.add(entry)
            by_steam[steam_id] = entry
            imported += 1
        else:
            entry.reason = reason
            updated += 1
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(status_code=409, detail="Не удалось импортировать записи: найдены дубли Steam ID") from exc
    return {"imported": imported, "updated": updated, "skipped": len(errors), "errors": errors[:20]}


@router.post("/admin/delete-pilots")
@limiter.limit("3/minute")
async def delete_all_pilots(
    request: Request,
    payload: AdminDangerDeleteRequest,
    admin: User = Depends(require_system_admin),
    session: AsyncSession = Depends(get_session),
):
    ensure_danger_request(payload, admin, "DELETE PILOTS")
    pilot_ids = list((await session.scalars(select(User.id).where(User.role == Role.pilot))).all())
    if not pilot_ids:
        return {"deleted": 0}
    pilot_avatar_urls = list((await session.scalars(select(User.avatar_url).where(User.id.in_(pilot_ids), User.avatar_url.is_not(None)))).all())

    pilot_id_set = set(pilot_ids)
    races = (await session.scalars(select(Race))).all()
    for race in races:
        if not isinstance(race.registered_pilots, list):
            continue
        filtered_pilots = []
        for item in race.registered_pilots:
            if not isinstance(item, dict):
                filtered_pilots.append(item)
                continue
            try:
                user_id = int(item.get("user_id") or 0)
            except (TypeError, ValueError):
                user_id = 0
            if user_id not in pilot_id_set:
                filtered_pilots.append(item)
        race.registered_pilots = filtered_pilots

    target_penalty_ids = list(
        (
            await session.scalars(
                select(Penalty.id).where(or_(Penalty.target_id.in_(pilot_ids), Penalty.issuer_id.in_(pilot_ids)))
            )
        ).all()
    )
    if target_penalty_ids:
        await session.execute(delete(Appeal).where(Appeal.penalty_id.in_(target_penalty_ids)))
        await session.execute(delete(Penalty).where(Penalty.id.in_(target_penalty_ids)))

    await session.execute(delete(Appeal).where(Appeal.user_id.in_(pilot_ids)))
    await session.execute(update(Appeal).where(Appeal.moderator_id.in_(pilot_ids)).values(moderator_id=None))
    await session.execute(delete(RaceRegistration).where(RaceRegistration.user_id.in_(pilot_ids)))
    await session.execute(delete(Setup).where(Setup.user_id.in_(pilot_ids)))
    await session.execute(delete(TeamApplication).where(TeamApplication.user_id.in_(pilot_ids)))
    await session.execute(update(TeamApplication).where(TeamApplication.resolved_by.in_(pilot_ids)).values(resolved_by=None))
    await session.execute(delete(TeamCreationRequest).where(TeamCreationRequest.requester_id.in_(pilot_ids)))
    await session.execute(update(TeamCreationRequest).where(TeamCreationRequest.resolved_by.in_(pilot_ids)).values(resolved_by=None))
    await session.execute(update(Banner).where(Banner.updated_by.in_(pilot_ids)).values(updated_by=None))
    await session.execute(update(Team).where(Team.owner_id.in_(pilot_ids)).values(owner_id=None))
    await reassign_restricted_user_references(session, pilot_ids, admin.id)
    await session.execute(delete(ModerationHistory).where(ModerationHistory.user_id.in_(pilot_ids)))
    await session.execute(delete(UserConsent).where(UserConsent.user_id.in_(pilot_ids)))

    result = await session.execute(delete(User).where(User.id.in_(pilot_ids)))
    await session.commit()
    for avatar_url in pilot_avatar_urls:
        remove_avatar_file(avatar_url)
    return {"deleted": result.rowcount or len(pilot_ids)}


@router.post("/admin/delete-races")
@limiter.limit("3/minute")
async def delete_all_races(
    request: Request,
    payload: AdminDangerDeleteRequest,
    admin: User = Depends(require_system_admin),
    session: AsyncSession = Depends(get_session),
):
    ensure_danger_request(payload, admin, "DELETE RACES")
    race_count = await session.scalar(select(func.count()).select_from(Race))
    race_video_urls = list((await session.scalars(select(Race.video_url).where(Race.video_url.is_not(None)))).all())
    await session.execute(delete(Appeal))
    await session.execute(delete(Penalty))
    await session.execute(delete(RaceFanVote))
    await session.execute(delete(RaceRegistration))
    await session.execute(delete(TeamRaceRegistration))
    await session.execute(update(Setup).values(race_id=None))
    await session.execute(delete(Race))
    await recalculate_all_ratings(session)
    await session.commit()
    for video_url in race_video_urls:
        remove_race_video_file(video_url)
    return {"deleted": int(race_count or 0)}


@router.post("/admin/backup")
@limiter.limit("3/minute")
async def download_database_backup(
    request: Request,
    payload: AdminDangerDeleteRequest,
    admin: User = Depends(require_system_admin),
):
    ensure_danger_request(payload, admin, "DOWNLOAD DATABASE BACKUP")
    return await create_database_backup()


@router.post("/admin/restore-database")
@limiter.limit("1/minute")
async def restore_database(
    request: Request,
    confirmation: str = Form(...),
    confirmation_repeat: str = Form(...),
    password: str = Form(...),
    file: UploadFile = File(...),
    admin: User = Depends(require_system_admin),
    session: AsyncSession = Depends(get_session),
):
    ensure_danger_request(
        AdminDangerDeleteRequest(
            confirmation=confirmation,
            confirmation_repeat=confirmation_repeat,
            password=password,
        ),
        admin,
        "RESTORE DATABASE",
    )
    await session.commit()
    await session.close()
    async with db_initialization_lock():
        await restore_database_backup(file)
        await engine.dispose()
        if settings.auto_create_tables:
            await init_db()
            async with SessionLocal() as setup_session:
                await seed_defaults(setup_session)
                await load_runtime_settings(setup_session)
    return {"restored": True}


@router.get("/admin/team-livery-archives")
@limiter.limit("20/minute")
async def download_team_livery_archives(
    request: Request,
    _: User = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
):
    return await create_team_livery_archives_export(session)


def user_livery_response(livery: UserLivery) -> dict:
    return {**user_livery_archive_metadata(livery), "images": livery.images}


def user_livery_archive_metadata(livery: UserLivery) -> dict:
    base_url = f"/api/users/{livery.user_id}/livery-assets/{livery.package_id}"
    return {
        "user_id": livery.user_id,
        "package_id": livery.package_id,
        "custom_skin_name": livery.custom_skin_name,
        "cars_archive_url": f"{base_url}/cars.zip",
        "cars_archive_size": livery.cars_archive_size,
        "liveries_archive_url": f"{base_url}/liveries.zip",
        "liveries_archive_size": livery.liveries_archive_size,
        "uploaded_at": livery.uploaded_at,
    }


def user_livery_catalog_response(livery: UserLivery, pilot_name: str, pilot_number: int) -> dict:
    return {
        **user_livery_archive_metadata(livery),
        "pilot_name": pilot_name,
        "pilot_number": pilot_number,
        "images": [],
    }


@router.get("/liveries", response_model=list[UserLiveryCatalogRead])
@limiter.limit("60/minute")
async def list_user_liveries(
    request: Request,
    response: Response,
    session: AsyncSession = Depends(get_session),
):
    rows = await session.execute(
        select(UserLivery, User.nickname, User.pilot_number)
        .join(User, User.id == UserLivery.user_id)
        .where(User.status == UserStatus.active)
        .order_by(User.pilot_number.asc(), User.id.asc())
    )
    response.headers["Cache-Control"] = "public, max-age=60, stale-while-revalidate=300"
    return [
        user_livery_catalog_response(livery, nickname or f"Пилот №{pilot_number}", pilot_number)
        for livery, nickname, pilot_number in rows
    ]


@router.get("/{user_id}", response_model=UserPublic)
@limiter.limit("600/minute")
async def get_user(user_id: int, request: Request, session: AsyncSession = Depends(get_session)):
    row = await session.execute(
        select(User, Team.name, Team.abbreviation)
        .outerjoin(Team, Team.id == User.team_id)
        .where(
            User.id == user_id,
            User.status == UserStatus.active,
        )
    )
    result = row.first()
    if result is None:
        raise HTTPException(status_code=404, detail="User not found")
    user, team_name, team_abbreviation = result
    return user_response(user, team_name, team_abbreviation)


@router.get("/{user_id}/livery", response_model=UserLiveryRead | None)
@limiter.limit("300/minute")
async def get_user_livery(
    user_id: int,
    request: Request,
    response: Response,
    session: AsyncSession = Depends(get_session),
):
    active_user_id = await session.scalar(
        select(User.id).where(User.id == user_id, User.status == UserStatus.active)
    )
    if active_user_id is None:
        raise HTTPException(status_code=404, detail="User not found")
    livery = await session.scalar(
        select(UserLivery)
        .options(selectinload(UserLivery.images))
        .where(UserLivery.user_id == user_id)
    )
    response.headers["Cache-Control"] = "public, max-age=60, stale-while-revalidate=300"
    return user_livery_response(livery) if livery else None


@router.get("/{user_id}/livery-assets/{package_id}/{asset_path:path}")
@limiter.limit("600/minute")
async def get_user_livery_asset(
    user_id: int,
    package_id: str,
    asset_path: str,
    request: Request,
):
    path = user_livery_asset_path(user_id, package_id, asset_path)
    if path is None:
        raise HTTPException(status_code=404, detail="Livery file not found")
    headers = {
        "Cache-Control": "public, max-age=31536000, immutable",
        "X-Content-Type-Options": "nosniff",
    }
    filename = path.name if path.suffix.lower() == ".zip" else None
    return FileResponse(path, filename=filename, headers=headers)


async def save_user_livery(
    user_id: int,
    response: Response,
    car_file: UploadFile,
    livery_files: list[UploadFile],
    images: list[UploadFile],
    session: AsyncSession,
    required_role: Role | None = None,
    allow_replace: bool = True,
    prebuilt_livery_archive: Path | None = None,
) -> dict:
    user_query = select(User).where(User.id == user_id, User.status == UserStatus.active)
    if required_role is not None:
        user_query = user_query.where(User.role == required_role)
    locked_user = await session.scalar(user_query.with_for_update())
    if locked_user is None:
        raise HTTPException(status_code=404, detail="Active pilot not found")
    current = await session.scalar(
        select(UserLivery)
        .options(selectinload(UserLivery.images))
        .where(UserLivery.user_id == user_id)
        .with_for_update()
    )
    if current is not None and not allow_replace:
        raise HTTPException(status_code=409, detail="This pilot already has a livery; confirm replacement explicitly.")
    previous_package_id = current.package_id if current else None

    package_id, skin_name, cars_size, liveries_size, image_files, package_dir = await create_user_livery_package(
        user_id,
        car_file,
        livery_files,
        images,
        max_archive_mb=settings.max_team_livery_archive_mb,
        max_image_mb=settings.max_team_livery_image_mb,
        prebuilt_livery_archive=prebuilt_livery_archive,
    )
    try:
        if current is not None and not image_files:
            image_files = copy_user_livery_images(user_id, current.package_id, package_id, current.images)
        if current is None:
            current = UserLivery(user_id=user_id, package_id=package_id)
            session.add(current)
        current.package_id = package_id
        current.custom_skin_name = skin_name
        current.cars_archive_size = cars_size
        current.liveries_archive_size = liveries_size
        current.uploaded_at = datetime.now(timezone.utc)
        current.images.clear()
        for image_name, original_filename in image_files:
            current.images.append(
                UserLiveryImage(
                    image_url=f"/api/users/{user_id}/livery-assets/{package_id}/images/{image_name}",
                    original_filename=original_filename,
                )
            )
        await session.commit()
    except Exception:
        await session.rollback()
        remove_user_livery_package(user_id, package_id)
        raise
    keep_package_ids = {package_id}
    if previous_package_id:
        keep_package_ids.add(previous_package_id)
    prune_user_livery_packages(user_id, keep_package_ids)
    response.headers["Cache-Control"] = "no-store"
    return user_livery_response(current)


@router.put("/me/livery", response_model=UserLiveryRead)
@limiter.limit("5/hour")
async def upload_my_livery(
    request: Request,
    response: Response,
    car_file: UploadFile = File(...),
    livery_files: list[UploadFile] = File(...),
    images: list[UploadFile] | None = File(default=None),
    user: User = Depends(require_pilot_plus),
    session: AsyncSession = Depends(get_session),
):
    return await save_user_livery(user.id, response, car_file, livery_files, images or [], session)


@router.post("/me/livery/upload-sessions")
@limiter.limit("5/hour")
async def start_my_livery_upload_session(
    request: Request,
    upload_id: str = Form(...),
    car_file: UploadFile = File(...),
    manifest_file: UploadFile = File(...),
    images: list[UploadFile] | None = File(default=None),
    user: User = Depends(require_pilot_plus),
):
    session_id = await create_user_livery_upload_session(
        user.id,
        car_file,
        manifest_file,
        images or [],
        max_archive_mb=settings.max_team_livery_archive_mb,
        max_image_mb=settings.max_team_livery_image_mb,
        requested_session_id=upload_id,
    )
    return {"upload_id": session_id, "chunk_size": UPLOAD_CHUNK_SIZE, "batch_max_bytes": UPLOAD_BATCH_MAX_BYTES}


@router.put("/me/livery/upload-sessions/{upload_id}/chunks")
@limiter.limit("120/minute")
async def upload_my_livery_chunks(
    upload_id: str,
    request: Request,
    file_indexes: str = Form(...),
    offsets: str = Form(...),
    chunks: list[UploadFile] = File(...),
    user: User = Depends(require_pilot_plus),
):
    try:
        parsed_indexes = json.loads(file_indexes)
        parsed_offsets = json.loads(offsets)
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=400, detail="Livery upload batch is invalid") from exc
    if not isinstance(parsed_indexes, list) or not isinstance(parsed_offsets, list):
        raise HTTPException(status_code=400, detail="Livery upload batch is invalid")
    stored = await store_user_livery_upload_chunks(
        user.id,
        upload_id,
        parsed_indexes,
        parsed_offsets,
        chunks,
    )
    return {"stored_chunks": stored}


@router.post("/me/livery/upload-sessions/{upload_id}/complete", response_model=UserLiveryRead)
@limiter.limit("5/hour")
async def complete_my_livery_upload_session(
    upload_id: str,
    request: Request,
    response: Response,
    user: User = Depends(require_pilot_plus),
    session: AsyncSession = Depends(get_session),
):
    session_dir, metadata = get_user_livery_upload_session(user.id, upload_id)
    archive_path = await asyncio.to_thread(
        build_user_livery_upload_archive,
        user.id,
        upload_id,
        max_archive_mb=settings.max_team_livery_archive_mb,
    )
    car_upload = None
    image_uploads: list[UploadFile] = []
    try:
        car_upload = UploadFile(filename=metadata["car_filename"], file=(session_dir / "car.json").open("rb"))
        for image in metadata["images"]:
            image_uploads.append(
                UploadFile(filename=image["original_filename"], file=(session_dir / image["path"]).open("rb"))
            )
        result = await save_user_livery(
            user.id,
            response,
            car_upload,
            [],
            image_uploads,
            session,
            prebuilt_livery_archive=archive_path,
        )
        remove_user_livery_upload_session(user.id, upload_id)
        return result
    finally:
        if car_upload is not None:
            await car_upload.close()
        for image in image_uploads:
            await image.close()


@router.delete("/me/livery/upload-sessions/{upload_id}", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit("60/hour")
async def cancel_my_livery_upload_session(
    upload_id: str,
    request: Request,
    user: User = Depends(require_pilot_plus),
):
    remove_user_livery_upload_session(user.id, upload_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.put("/{user_id}/livery", response_model=UserLiveryRead)
@limiter.limit("5/hour")
async def admin_upload_user_livery(
    user_id: int,
    request: Request,
    response: Response,
    car_file: UploadFile = File(...),
    livery_files: list[UploadFile] = File(...),
    images: list[UploadFile] | None = File(default=None),
    replace_existing: bool = Form(default=False),
    _admin: User = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
):
    return await save_user_livery(
        user_id,
        response,
        car_file,
        livery_files,
        images or [],
        session,
        required_role=Role.pilot,
        allow_replace=replace_existing,
    )


@router.delete("/me/livery", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit("10/hour")
async def delete_my_livery(
    request: Request,
    user: User = Depends(require_pilot_plus),
    session: AsyncSession = Depends(get_session),
):
    await session.scalar(select(User.id).where(User.id == user.id).with_for_update())
    livery = await session.scalar(select(UserLivery).where(UserLivery.user_id == user.id).with_for_update())
    if livery is None:
        return Response(status_code=status.HTTP_204_NO_CONTENT)
    package_id = livery.package_id
    await session.delete(livery)
    await session.commit()
    prune_user_livery_packages(user.id, set())
    return Response(status_code=status.HTTP_204_NO_CONTENT)


IRACING_HISTORY_LIMIT = 30


def iracing_profile(races: list[Race], user_id: int) -> dict | None:
    """iRating and licence the imported files gave the pilot; the races newest first."""
    latest: dict | None = None
    history: list[dict] = []
    for race in races:
        if race.game != "iRacing" or not isinstance(race.results, dict):
            continue
        row = next((row for row in pilot_result_rows(race.results) if row.get("user_id") == user_id and row.get("iracing") and not is_unrated(row)), None)
        if row is None:
            continue
        category = (race.results.get("iracing") or {}).get("license_category")
        if latest is None:
            latest = {**row["iracing"], "license_category": category, "recorded_at": race.datetime_start}
        if row["iracing"]["irating"] is not None:
            history.append({"race_id": race.id, "race_name": race.name, "recorded_at": race.datetime_start, "irating": row["iracing"]["irating"], "license_category": category})
            if len(history) == IRACING_HISTORY_LIMIT:
                break
    return latest and {**latest, "history": history[::-1]}


@router.get("/{user_id}/analytics", response_model=ProfileAnalyticsRead)
@limiter.limit("300/minute")
async def get_user_analytics(user_id: int, request: Request, session: AsyncSession = Depends(get_session)):
    user = await session.scalar(
        select(User).where(
            User.id == user_id,
            User.status == UserStatus.active,
        )
    )
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")

    races = list(
        (
            await session.scalars(
                select(Race)
                .where(Race.status == RaceStatus.finished, Race.results.is_not(None))
                .order_by(Race.datetime_start.desc(), Race.id.desc())
                .limit(500)
            )
        ).all()
    )
    best_by_track: dict[tuple[str, str], dict] = {}
    recent_results: list[dict] = []
    rating_history: list[dict] = []
    for race in races:
        game = race.game if race.game in RACE_GAMES else RACE_GAMES[0]
        raw_track = (race.results or {}).get("track") if isinstance(race.results, dict) else None
        track = str(raw_track).strip() if raw_track not in (None, "") else str(race.track or "Без названия")
        rows = pilot_result_rows(race.results)
        is_multiclass = isinstance(race.results, dict) and len(race.results.get("classes") or []) > 1
        for row in rows:
            try:
                row_user_id = int(row.get("user_id"))
            except (TypeError, ValueError):
                continue
            if row_user_id != user.id or row.get("status") == "missing":
                continue
            for session_name, value in row_best_laps(row):
                if not isinstance(value, (int, float)) or value <= 0:
                    continue
                candidate = {
                    "track": track,
                    "track_id": race.track_id,
                    "game": game,
                    "best_lap_ms": int(value),
                    "session": session_name,
                    "car_model": str(row.get("car_model")) if row.get("car_model") is not None else None,
                    "race_id": race.id,
                    "race_name": race.name,
                    "recorded_at": race.datetime_start,
                }
                key = (game, track)
                current = best_by_track.get(key)
                if current is None or candidate["best_lap_ms"] < current["best_lap_ms"]:
                    best_by_track[key] = candidate

            rating_new = row.get("rating_new")
            if isinstance(rating_new, (int, float)):
                old_rating = row.get("rating_old")
                delta = row.get("rating_delta")
                rating_history.append(
                    {
                        "race_id": race.id,
                        "race_name": race.name,
                        "game": game,
                        "recorded_at": race.datetime_start,
                        "rating": int(round(rating_new)),
                        "change": int(round(delta)) if isinstance(delta, (int, float)) else int(round(rating_new - old_rating)) if isinstance(old_rating, (int, float)) else 0,
                    }
                )
            recent_results.append(
                {
                    "race_id": race.id,
                    "race_name": race.name,
                    "game": game,
                    "track": track,
                    "recorded_at": race.datetime_start,
                    "position": int(row.get("position")) if isinstance(row.get("position"), (int, float)) else int(row.get("raw_position")) if isinstance(row.get("raw_position"), (int, float)) else None,
                    "disqualified": is_disqualified(row, has_classes(race.results)),
                    "class_name": row.get("class_name"),
                    "is_multiclass": is_multiclass,
                    "finish_ms": int(row["finish_ms"]) if isinstance(row.get("finish_ms"), (int, float)) else None,
                    "best_lap_ms": int(row["best_lap_ms"]) if isinstance(row.get("best_lap_ms"), (int, float)) else None,
                    "car_model": str(row.get("car_model")) if row.get("car_model") is not None else None,
                    "rating_before": int(round(row["rating_old"])) if isinstance(row.get("rating_old"), (int, float)) else None,
                    "rating_after": int(round(row["rating_new"])) if isinstance(row.get("rating_new"), (int, float)) else None,
                    "rating_change": int(round(row["rating_delta"])) if isinstance(row.get("rating_delta"), (int, float)) else None,
                }
            )
            if len(recent_results) >= 50:
                break
        if len(recent_results) >= 50:
            break

    rating_history = sorted(rating_history, key=lambda item: (item["recorded_at"], item["race_id"]))[-60:]
    if not rating_history:
        current_rating = int(round(float((user.game_ratings or {}).get(RACE_GAMES[0], {}).get("rating", user.rating))))
        rating_history = [{"race_id": 0, "race_name": "", "game": RACE_GAMES[0], "recorded_at": user.updated_at, "rating": current_rating, "change": 0}]
    return {
        "favorite_car": user.favorite_car,
        "best_laps": sorted(best_by_track.values(), key=lambda item: (item["game"], item["track"].lower())),
        "recent_results": recent_results,
        "rating_history": rating_history,
        "iracing": iracing_profile(races, user.id),
    }


@router.patch("/me", response_model=UserPrivate)
@limiter.limit("3/minute")
async def update_me(
    request: Request,
    payload: UserUpdate,
    user: User = Depends(require_pilot_plus),
    session: AsyncSession = Depends(get_session),
):
    data = payload.model_dump(exclude_unset=True)
    if "favorite_car" in data and data["favorite_car"] is not None:
        data["favorite_car"] = data["favorite_car"].strip() or None
    if any(field in data and data[field] is None for field in PROFILE_REQUIRED_FIELDS):
        raise HTTPException(status_code=400, detail="Required profile fields cannot be null")
    if not card_look_allowed(user, data.get("card_look")):
        raise HTTPException(status_code=400, detail="Этой роли у вас нет")
    await ensure_unique_user_fields(session, data, user.id)
    # A choice between the pilot's own looks: nothing for a moderator to check.
    if "card_look" in data:
        user.card_look = data.pop("card_look")
    favorite_car_marker = object()
    show_roles_marker = object()
    favorite_car = data.pop("favorite_car", favorite_car_marker)
    show_pilot_roles = data.pop("show_pilot_roles", show_roles_marker)
    if user.role == Role.admin:
        for field, value in data.items():
            setattr(user, field, value)
        if favorite_car is not favorite_car_marker:
            user.favorite_car = favorite_car
        if show_pilot_roles is not show_roles_marker:
            user.show_pilot_roles = show_pilot_roles
    else:
        if favorite_car is not favorite_car_marker:
            user.favorite_car = favorite_car
        if show_pilot_roles is not show_roles_marker:
            user.show_pilot_roles = show_pilot_roles
        if data:
            # Add to the request that already waits; a field put back to its current value leaves it.
            merged = {**(user.pending_profile_changes or {}), **data}
            user.pending_profile_changes = {field: value for field, value in merged.items() if value != getattr(user, field)} or None
    await session.commit()
    await session.refresh(user)
    team_name, team_abbreviation = await user_team_info(session, user)
    return user_response(user, team_name, team_abbreviation, private=True)


@router.delete("/me/rejection", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit("10/minute")
async def dismiss_profile_rejection(
    request: Request,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    if not isinstance(user.last_rejection, dict) or user.last_rejection.get("request_type") != "profile":
        raise HTTPException(status_code=404, detail="No rejected profile change to dismiss")
    user.last_rejection = None
    await session.commit()


@router.post("/me/resubmit-registration", response_model=UserPrivate)
@limiter.limit("3/minute")
async def resubmit_registration(
    request: Request,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    if user.status != UserStatus.rejected or not isinstance(user.last_rejection, dict):
        raise HTTPException(status_code=400, detail="There is no rejected registration to resubmit")
    if user.last_rejection.get("request_type") != "registration":
        raise HTTPException(status_code=400, detail="Only a rejected registration can be resubmitted")

    available_at_value = user.last_rejection.get("resubmit_after")
    try:
        available_at = datetime.fromisoformat(available_at_value)
    except (TypeError, ValueError):
        raise HTTPException(status_code=409, detail="Registration resubmission time is unavailable")
    if available_at.tzinfo is None:
        available_at = available_at.replace(tzinfo=timezone.utc)
    now = utc_now()
    if now < available_at:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Registration can be resubmitted after {available_at.isoformat()}",
        )

    user.status = UserStatus.unapproved
    await session.commit()
    await session.refresh(user)
    team_name, team_abbreviation = await user_team_info(session, user)
    return user_response(user, team_name, team_abbreviation, private=True)


@router.post("/me/avatar", response_model=UserPrivate)
@limiter.limit("20/minute")
async def upload_my_avatar(
    request: Request,
    file: UploadFile = File(...),
    user: User = Depends(require_pilot_plus),
    session: AsyncSession = Depends(get_session),
):
    return await set_user_avatar(session, user, file)


@router.patch("/{user_id}", response_model=UserPrivate)
@limiter.limit("60/minute")
async def update_user_profile(
    user_id: int,
    request: Request,
    payload: UserAdminUpdate,
    admin: User = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
):
    user = await session.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    target_is_system_admin = is_system_admin(user)
    if target_is_system_admin and not is_system_admin(admin):
        raise HTTPException(status_code=403, detail="The system administrator can only be edited by itself")

    data = payload.model_dump(exclude_unset=True)
    full_account_fields = {
        "role",
        "status",
        "team_id",
        "steam_id",
        "password",
        "rating_race_count",
        "game_rating_race_counts",
        "ban_end",
        "timeout_end",
    }
    if not is_system_admin(admin) and full_account_fields.intersection(data):
        raise HTTPException(status_code=403, detail="Only the system administrator can edit full account fields")

    rer_setting_changed = "exclude_from_rer" in data and bool(data["exclude_from_rer"]) != bool(user.exclude_from_rer)

    team_id_provided = "team_id" in data
    steam_id_provided = "steam_id" in data
    ban_end_provided = "ban_end" in data
    timeout_end_provided = "timeout_end" in data
    requested_role = data.pop("role", None)
    requested_status = data.pop("status", None)
    requested_team_id = data.pop("team_id", None)
    requested_steam_id = data.pop("steam_id", None)
    requested_password = data.pop("password", None)
    requested_race_count = data.pop("rating_race_count", None)
    requested_game_race_counts = data.pop("game_rating_race_counts", None)
    requested_ban_end = data.pop("ban_end", None)
    requested_timeout_end = data.pop("timeout_end", None)

    if target_is_system_admin:
        if data.get("login") not in (None, user.login):
            raise HTTPException(status_code=403, detail="The system administrator login cannot be changed")
        if requested_role not in (None, Role.admin):
            raise HTTPException(status_code=403, detail="The system administrator role cannot be changed")
        if requested_status not in (None, UserStatus.active):
            raise HTTPException(status_code=403, detail="The system administrator status cannot be changed")
        if data.get("exclude_from_rer") not in (None, user.exclude_from_rer):
            raise HTTPException(status_code=403, detail="The system administrator RER setting cannot be changed")
        requested_role = None
        requested_status = None

    if steam_id_provided and not requested_steam_id:
        raise HTTPException(status_code=400, detail="Steam ID cannot be empty")

    effective_status = requested_status or user.status
    if requested_timeout_end is not None and as_utc(requested_timeout_end) <= datetime.now(timezone.utc):
        raise HTTPException(status_code=400, detail="Timeout end must be in the future")
    if effective_status == UserStatus.timeout:
        effective_timeout_end = requested_timeout_end if timeout_end_provided else user.timeout_end
        if effective_timeout_end is None or as_utc(effective_timeout_end) <= datetime.now(timezone.utc):
            raise HTTPException(status_code=400, detail="A future timeout end is required for timeout status")

    if "favorite_car" in data and data["favorite_car"] is not None:
        data["favorite_car"] = data["favorite_car"].strip() or None
    required_fields = PROFILE_REQUIRED_FIELDS | {"login", "pilot_number"}
    if any(field in data and data[field] is None for field in required_fields):
        raise HTTPException(status_code=400, detail="Required profile fields cannot be null")
    await ensure_unique_user_fields(session, data, user.id)

    # The admin form also sends the values it only shows: keep what really changes.
    shown = {game: user_game_rating_state(user, game) for game in RACE_GAMES}
    shown_sr = clamp_sr(float(user.sr))
    main_game = RACE_GAMES[0]
    overall_rating = data.pop("rating", None)
    sr_value = data.pop("sr", None)
    game_ratings = data.pop("game_ratings", None)
    if game_ratings is None:
        game_ratings = {} if overall_rating is None else {main_game: overall_rating}
    new_ratings = {game: int(rating) for game, rating in game_ratings.items() if int(rating) != shown[game][0]}
    new_sr = clamp_sr(float(sr_value)) if sr_value is not None and clamp_sr(float(sr_value)) != shown_sr else None
    if requested_game_race_counts is None:
        requested_game_race_counts = {} if requested_race_count is None else {main_game: requested_race_count}
    new_race_counts = {game: int(count) for game, count in requested_game_race_counts.items() if int(count) != shown[game][1]}

    if requested_team_id is not None:
        team = await session.get(Team, requested_team_id)
        if team is None:
            raise HTTPException(status_code=400, detail="Team not found")

    for field, value in data.items():
        setattr(user, field, value)
    if requested_role is not None:
        user.role = requested_role
    if requested_status is not None:
        user.status = requested_status
    if requested_team_id is not None or team_id_provided:
        user.team_id = requested_team_id
    if requested_steam_id is not None:
        user.steam_id = requested_steam_id
    if requested_password:
        user.password_hash = hash_password(requested_password)
    if requested_ban_end is not None or ban_end_provided:
        user.ban_end = requested_ban_end
    if requested_timeout_end is not None or timeout_end_provided:
        user.timeout_end = requested_timeout_end
    if requested_status == UserStatus.timeout and user.timeout_start is None:
        user.timeout_start = datetime.now(timezone.utc)
    elif requested_status is not None and requested_status != UserStatus.timeout:
        user.timeout_start = None
        user.timeout_end = None
    # An admin's edit settles the pilot's request, except for an iRacing ID it did not touch.
    pending_changes = user.pending_profile_changes or {}
    keeps_iracing_request = "iracing_id" in pending_changes and "iracing_id" not in data
    user.pending_profile_changes = {"iracing_id": pending_changes["iracing_id"]} if keeps_iracing_request else None
    if rer_setting_changed or new_ratings or new_sr is not None:
        await session.flush()
        # A change is stored as a difference from what the recalculation gives,
        # so bring the ratings to that point first.
        await recalculate_all_ratings(session)
    if new_ratings or new_sr is not None:
        changed_at = await manual_adjustment_time(session)
        for game, rating in new_ratings.items():
            current_rating, race_count = user_game_rating_state(user, game)
            record_manual_adjustment(user, game, rating - current_rating, changed_at)
            set_user_game_rating(user, game, rating, race_count)
        if new_sr is not None:
            record_manual_adjustment(user, SR_TARGET, round(new_sr - float(user.sr), 1), changed_at)
            user.sr = new_sr
    for game, count in new_race_counts.items():
        set_user_game_rating(user, game, user_game_rating_state(user, game)[0], count)
    await session.commit()
    await session.refresh(user)
    team_name, team_abbreviation = await user_team_info(session, user)
    return user_response(user, team_name, team_abbreviation, private=True)


@router.post("/{user_id}/avatar", response_model=UserPrivate)
@limiter.limit("20/minute")
async def upload_user_avatar(
    user_id: int,
    request: Request,
    file: UploadFile = File(...),
    _: User = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
):
    user = await session.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    ensure_not_system_admin(user)
    return await set_user_avatar(session, user, file)


@router.post("/{user_id}/approve", response_model=UserPrivate)
@limiter.limit("3/minute")
async def approve_user(user_id: int, request: Request, moderator: User = Depends(require_moder_plus), session: AsyncSession = Depends(get_session)):
    user = await session.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    blacklist_entry = await session.scalar(
        select(SteamBlacklistEntry).where(SteamBlacklistEntry.steam_id == user.steam_id)
    )
    if blacklist_entry is not None and moderator.role != Role.admin:
        raise HTTPException(status_code=403, detail="Только администратор может одобрить заявку из чёрного списка Steam")
    requested_iracing_id = pending_iracing_id(user)
    if requested_iracing_id:
        # Before the history row, which locks the user: an iRacing import takes the two locks in this order.
        await ensure_iracing_id_free(session, requested_iracing_id, user.id, include_pending=False)
    if user.status == UserStatus.unapproved or user.pending_profile_changes is not None:
        add_moderation_history(
            session,
            user,
            "registration" if user.status == UserStatus.unapproved else "profile",
            "approved",
            moderator.id,
        )
    if user.pending_profile_changes is not None:
        pending_changes = user.pending_profile_changes or {}
        if "email" in pending_changes:
            existing_email = await session.scalar(
                select(User).where(User.email == str(pending_changes["email"]), User.id != user.id)
            )
            if existing_email is not None:
                raise HTTPException(status_code=409, detail="Email already exists")
        for field, value in pending_changes.items():
            setattr(user, field, value)
        user.pending_profile_changes = None
    if user.status == UserStatus.unapproved:
        user.status = UserStatus.active
    await session.commit()
    await session.refresh(user)
    return user


@router.post("/{user_id}/reject", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit("3/minute")
async def reject_user(
    user_id: int,
    payload: ModerationRejectRequest,
    request: Request,
    moderator: User = Depends(require_moder_plus),
    session: AsyncSession = Depends(get_session),
):
    user = await session.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    ensure_not_system_admin(user)
    if user.status == UserStatus.unapproved:
        request_type = "registration"
    elif user.pending_profile_changes is not None:
        request_type = "profile"
    else:
        raise HTTPException(status_code=400, detail="No registration or profile change to reject")

    rejected_at = utc_now()
    add_moderation_history(
        session,
        user,
        request_type,
        "rejected",
        moderator.id,
        rejection_reason=payload.reason,
    )
    user.last_rejection = {
        "request_type": request_type,
        "reason": payload.reason,
        "request_snapshot": moderation_request_snapshot(user, request_type, include_private=True),
        "rejected_at": rejected_at.isoformat(),
        "resubmit_after": (rejected_at + timedelta(hours=24)).isoformat() if request_type == "registration" else None,
    }
    if request_type == "registration":
        user.status = UserStatus.rejected
    else:
        user.pending_profile_changes = None
    await session.commit()


@router.delete("/{user_id}/moderation", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit("3/minute")
async def delete_moderation_request(
    user_id: int,
    request: Request,
    admin: User = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
):
    user = await session.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    ensure_not_system_admin(user)
    avatar_url = user.avatar_url
    delete_user = user.status == UserStatus.unapproved
    if delete_user:
        add_moderation_history(session, user, "registration", "deleted", admin.id)
        await session.delete(user)
    elif user.pending_profile_changes is not None:
        add_moderation_history(session, user, "profile", "deleted", admin.id)
        user.pending_profile_changes = None
    else:
        raise HTTPException(status_code=400, detail="No registration or profile change to delete")
    await session.commit()
    if avatar_url and delete_user:
        remove_avatar_file(avatar_url)


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit("10/minute")
async def delete_user_account(
    user_id: int,
    request: Request,
    admin: User = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
):
    user = await session.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    ensure_not_system_admin(user)
    if user.id == admin.id:
        raise HTTPException(status_code=400, detail="You cannot delete your own account")
    if user.role == Role.admin:
        admin_count = await session.scalar(select(func.count()).select_from(User).where(User.role == Role.admin))
        if (admin_count or 0) <= 1:
            raise HTTPException(status_code=400, detail="The last admin account cannot be deleted")

    user_avatar_url = user.avatar_url
    deleted_team_avatar_urls: list[str] = []
    deleted_team_livery_files: list[tuple[int, list[str], str | None]] = []
    owned_team_ids = list((await session.scalars(select(Team.id).where(Team.owner_id == user.id))).all())
    for team_id in owned_team_ids:
        next_owner = await session.scalar(
            select(User)
            .where(User.team_id == team_id, User.id != user.id)
            .order_by(User.created_at.asc(), User.id.asc())
            .limit(1)
        )
        if next_owner is None:
            team_avatar_url = await session.scalar(select(Team.avatar_url).where(Team.id == team_id))
            if team_avatar_url:
                deleted_team_avatar_urls.append(team_avatar_url)
            livery_urls = list(
                (
                    await session.scalars(
                        select(TeamLiveryImage.image_url).where(TeamLiveryImage.team_id == team_id)
                    )
                ).all()
            )
            livery_archive = await session.scalar(
                select(TeamLiveryArchive).where(TeamLiveryArchive.team_id == team_id)
            )
            deleted_team_livery_files.append(
                (team_id, livery_urls, livery_archive.archive_filename if livery_archive else None)
            )
            await session.execute(delete(Team).where(Team.id == team_id))
        else:
            await session.execute(update(Team).where(Team.id == team_id).values(owner_id=next_owner.id))

    target_penalty_ids = list((await session.scalars(select(Penalty.id).where(Penalty.target_id == user.id))).all())
    if target_penalty_ids:
        await session.execute(delete(Appeal).where(Appeal.penalty_id.in_(target_penalty_ids)))
        await session.execute(delete(Penalty).where(Penalty.id.in_(target_penalty_ids)))

    await session.execute(delete(Appeal).where(Appeal.user_id == user.id))
    await session.execute(update(Appeal).where(Appeal.moderator_id == user.id).values(moderator_id=None))
    await session.execute(delete(RaceRegistration).where(RaceRegistration.user_id == user.id))
    await session.execute(delete(Setup).where(Setup.user_id == user.id))
    await session.execute(delete(TeamApplication).where(TeamApplication.user_id == user.id))
    await session.execute(update(TeamApplication).where(TeamApplication.resolved_by == user.id).values(resolved_by=None))
    await session.execute(delete(TeamCreationRequest).where(TeamCreationRequest.requester_id == user.id))
    await session.execute(update(TeamCreationRequest).where(TeamCreationRequest.resolved_by == user.id).values(resolved_by=None))
    await session.execute(update(Banner).where(Banner.updated_by == user.id).values(updated_by=None))
    await reassign_restricted_user_references(session, [user.id], admin.id)
    # A deleted account must not leave a moderation dossier containing the
    # former holder's name, Steam ID or device/IP fingerprints.
    await session.execute(delete(ModerationHistory).where(ModerationHistory.user_id == user.id))
    await session.execute(delete(UserConsent).where(UserConsent.user_id == user.id))

    await session.delete(user)
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(status_code=409, detail="User cannot be deleted because linked records still exist") from exc
    remove_avatar_file(user_avatar_url)
    prune_user_livery_packages(user.id, set())
    for avatar_url in deleted_team_avatar_urls:
        remove_avatar_file(avatar_url)
    for team_id, livery_urls, archive_filename in deleted_team_livery_files:
        for image_url in livery_urls:
            remove_team_livery_image_file(image_url)
        remove_team_livery_archive_file(team_id, archive_filename)


@router.patch("/{user_id}/role", response_model=UserPrivate)
@limiter.limit("3/minute")
async def update_role(
    user_id: int,
    request: Request,
    payload: RoleUpdate,
    admin: User = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
):
    user = await session.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    ensure_user_role_change_allowed(admin, user, payload.role)
    user.role = payload.role
    await session.commit()
    await session.refresh(user)
    return user


@router.post("/{user_id}/ban", response_model=UserPrivate)
@limiter.limit("3/minute")
async def ban_user(user_id: int, request: Request, _: User = Depends(require_admin), session: AsyncSession = Depends(get_session)):
    user = await session.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    ensure_not_system_admin(user)
    if user.role == Role.admin:
        raise HTTPException(status_code=403, detail="Admins cannot be banned")
    user.status = UserStatus.banned
    user.ban_end = None
    await session.commit()
    await session.refresh(user)
    return user


@router.post("/{user_id}/unban", response_model=UserPrivate)
@limiter.limit("3/minute")
async def unban_user(user_id: int, request: Request, _: User = Depends(require_admin), session: AsyncSession = Depends(get_session)):
    user = await session.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    ensure_not_system_admin(user)
    user.status = UserStatus.active
    user.ban_end = None
    user.timeout_start = None
    user.timeout_end = None
    await session.commit()
    await session.refresh(user)
    return user


@router.post("/{user_id}/timeout", response_model=UserPrivate)
@limiter.limit("3/minute")
async def timeout_user(
    user_id: int,
    request: Request,
    payload: TimeoutRequest,
    _: User = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
):
    timeout_end = as_utc(payload.timeout_end)
    if timeout_end <= datetime.now(timezone.utc):
        raise HTTPException(status_code=400, detail="Timeout end must be in the future")
    user = await session.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    ensure_not_system_admin(user)
    if user.role == Role.admin:
        raise HTTPException(status_code=403, detail="Admins cannot be timed out")
    user.status = UserStatus.timeout
    user.timeout_start = datetime.now(timezone.utc)
    user.timeout_end = timeout_end
    user.ban_end = None
    await session.commit()
    await session.refresh(user)
    return user


@router.delete("/{user_id}/timeout", response_model=UserPrivate)
@limiter.limit("10/minute")
async def end_timeout_user(
    user_id: int,
    request: Request,
    _: User = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
):
    user = await session.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    ensure_not_system_admin(user)
    if user.status == UserStatus.timeout:
        user.status = UserStatus.active
    user.timeout_start = None
    user.timeout_end = None
    await session.commit()
    await session.refresh(user)
    return user
