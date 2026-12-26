from __future__ import annotations

from datetime import datetime, time, timezone
import re
from typing import Annotated, Any, Literal

from pydantic import AfterValidator, BaseModel, EmailStr, Field, HttpUrl, field_validator, model_validator

from app.ac_entrylist import clean_livery
from app.models import (
    MAX_RATING,
    MAX_SR,
    MIN_RATING,
    MIN_SR,
    AppealStatus,
    BannerPosition,
    ChampionshipScoringSystem,
    CrewMemberStatus,
    MedalCode,
    PenaltyStatus,
    PenaltyType,
    PilotRoleDisplayMode,
    RaceStatus,
    Role,
    TeamApplicationStatus,
    UserStatus,
)
from app.pilot_roles import CARD_LOOK_PATTERN

def _as_utc(value: datetime) -> datetime:
    """Every timestamp in and out of the API is an aware UTC instant.

    A value without an offset is read as UTC (as the frontend and to_utc() do)
    instead of being stored as is, where PostgreSQL would read it in the
    server's zone and Python comparisons with aware values would raise.
    """
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


UtcDateTime = Annotated[datetime, AfterValidator(_as_utc)]
# The skin folder of an Assetto Corsa entry; empty means the pilot named none.
Livery = Annotated[str | None, AfterValidator(clean_livery)]

GameCode = Literal["ACC", "AC", "iRacing", "LMU"]
AssetGameCode = Literal["ACC", "AC", "iRacing", "LMU"]
TEAM_ABBREVIATION_RE = re.compile(r"^[A-Z]{3}$")
TRACK_ID_RE = re.compile(r"[^a-z0-9_-]+")


class GameRatingRead(BaseModel):
    rating: int = Field(ge=int(MIN_RATING), le=int(MAX_RATING))
    race_count: int = Field(ge=0)


class PilotMedalRead(BaseModel):
    """A medal on a pilot's profile."""

    id: int
    medal: MedalCode
    awarded_at: UtcDateTime

    model_config = {"from_attributes": True}


class PilotMedalAward(BaseModel):
    medal: MedalCode


class PilotMedalAdminRead(PilotMedalRead):
    """An awarded medal in the admin list, with whose it is."""

    user_id: int
    nickname: str
    first_name: str
    last_name: str
    pilot_number: int
    avatar_url: str | None = None
    avatar_color: str


class PilotRoleRead(BaseModel):
    id: int
    name: str
    image_url: str | None = None
    display_mode: PilotRoleDisplayMode = PilotRoleDisplayMode.text
    border_color: str = Field(default="#2563eb", pattern=r"^#[0-9A-Fa-f]{6}$")
    created_at: UtcDateTime
    updated_at: UtcDateTime
    # The simulator the title was won in, when an administrator set it.
    game: str | None = None
    # The pilot's choice of card: True on the chosen role, False on all when they chose their rank.
    on_card: bool | None = None

    model_config = {"from_attributes": True}


class PilotRoleCreate(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    display_mode: PilotRoleDisplayMode = PilotRoleDisplayMode.text
    border_color: str = Field(default="#2563eb", pattern=r"^#[0-9A-Fa-f]{6}$")
    game: GameCode | None = None

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Role name is required")
        return value


class PilotRoleUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    display_mode: PilotRoleDisplayMode | None = None
    border_color: str | None = Field(default=None, pattern=r"^#[0-9A-Fa-f]{6}$")
    game: GameCode | None = None

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("Role name is required")
        return value


class PilotRoleAssignmentUpdate(BaseModel):
    role_ids: list[int] = Field(default_factory=list, max_length=50)


def normalize_team_abbreviation(value: str) -> str:
    abbreviation = str(value or "").strip().upper()
    if not TEAM_ABBREVIATION_RE.fullmatch(abbreviation):
        raise ValueError("Team abbreviation must be exactly 3 latin letters")
    return abbreviation


def normalize_track_asset_id(value: str | None, fallback: str, used: set[str]) -> str:
    candidate = TRACK_ID_RE.sub("-", str(value or "").strip().lower()).strip("-_")
    if not candidate:
        candidate = TRACK_ID_RE.sub("-", fallback.strip().lower()).strip("-_") or "track"
    candidate = candidate[:64]
    base = candidate
    suffix = 2
    while candidate in used:
        candidate = f"{base[:58]}-{suffix}"
        suffix += 1
    used.add(candidate)
    return candidate


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: "UserPrivate"


class LoginRequest(BaseModel):
    login: str
    password: str


class UserRegister(BaseModel):
    login: str = Field(min_length=3, max_length=50)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    password_confirm: str = Field(min_length=8, max_length=128)
    first_name: str = Field(min_length=1, max_length=50)
    last_name: str = Field(min_length=1, max_length=50)
    nickname: str = Field(min_length=1, max_length=80)
    pilot_number: int = Field(ge=0, le=999)
    steam_auth_token: str = Field(min_length=1)
    country: str | None = Field(default=None, max_length=50)
    discord: str | None = Field(default=None, max_length=100)
    avatar_color: str = Field(default="#2563eb", pattern=r"^#[0-9A-Fa-f]{6}$")
    games: list[GameCode] = Field(default_factory=lambda: ["ACC"], min_length=1, max_length=4)
    data_processing_consent: Literal[True]
    terms_accepted: Literal[True]

    @field_validator("password_confirm")
    @classmethod
    def passwords_match(cls, value: str, info):
        if info.data.get("password") != value:
            raise ValueError("passwords do not match")
        return value


class UserPublic(BaseModel):
    id: int
    login: str
    first_name: str
    last_name: str
    nickname: str
    pilot_number: int
    country: str | None
    sr: float = Field(ge=MIN_SR, le=MAX_SR)
    rating: int = Field(ge=int(MIN_RATING), le=int(MAX_RATING))
    rating_race_count: int = Field(ge=0)
    game_ratings: dict[str, GameRatingRead] = Field(default_factory=dict)
    discord: str | None
    role: Role
    is_system_admin: bool = False
    status: UserStatus
    avatar_color: str
    avatar_url: str | None = None
    exclude_from_rer: bool = False
    games: list[str] = Field(default_factory=list)
    favorite_car: str | None = None
    team_id: int | None = None
    team_name: str | None = None
    team_abbreviation: str | None = None
    pilot_roles: list[PilotRoleRead] = Field(default_factory=list)
    medals: list[PilotMedalRead] = Field(default_factory=list)
    created_at: UtcDateTime

    model_config = {"from_attributes": True}


class UserRejectionRead(BaseModel):
    request_type: Literal["registration", "profile"]
    reason: str
    request_snapshot: dict[str, Any] = Field(default_factory=dict)
    rejected_at: UtcDateTime
    resubmit_after: UtcDateTime | None = None


class ModerationRejectRequest(BaseModel):
    reason: str = Field(min_length=1, max_length=1000)

    @field_validator("reason")
    @classmethod
    def reason_must_not_be_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Rejection reason is required")
        return value


class UserPrivate(UserPublic):
    email: EmailStr
    iracing_id: str | None = None
    updated_at: UtcDateTime
    ban_end: UtcDateTime | None
    timeout_start: UtcDateTime | None
    timeout_end: UtcDateTime | None
    pending_profile_changes: dict | None = None
    last_rejection: UserRejectionRead | None = None
    show_pilot_roles: bool = True
    card_look: str | None = None
    data_processing_consent_version: str | None = None
    data_processing_consent_at: UtcDateTime | None = None
    terms_version: str | None = None
    terms_accepted_at: UtcDateTime | None = None


class UserAdminRead(UserPrivate):
    """Private user data returned only by administrator endpoints."""

    steam_id: str
    device_label: str | None = None
    # A short, non-secret prefix of the server-side HMAC. The raw browser
    # cookie is intentionally never returned.
    device_id: str | None = None
    same_device_account_count: int = Field(default=1, ge=1)
    same_device_logins: list[str] = Field(default_factory=list)
    # Only a short HMAC prefix is exposed; the raw IP is never returned.
    ip_id: str | None = None
    same_ip_account_count: int = Field(default=1, ge=1)
    same_ip_logins: list[str] = Field(default_factory=list)


class UserModerationRead(UserPublic):
    pending_profile_changes: dict | None = None
    iracing_id: str | None = None
    # The requested ID is confirmed for somebody else: the approval would be refused.
    iracing_id_taken: bool = False
    # Moderators can review a request, but only administrators receive the
    # underlying Steam identifier.
    steam_id: str | None = None
    steam_blacklisted: bool = False
    steam_blacklist_reason: str | None = None
    device_label: str | None = None
    device_id: str | None = None
    same_device_account_count: int = Field(default=1, ge=1)
    same_device_logins: list[str] = Field(default_factory=list)
    ip_id: str | None = None
    same_ip_account_count: int = Field(default=1, ge=1)
    same_ip_logins: list[str] = Field(default_factory=list)


class ModerationHistoryRead(BaseModel):
    id: int
    user_id: int | None = None
    request_type: Literal["registration", "profile"]
    resolution: Literal["approved", "rejected", "deleted"]
    login: str
    first_name: str
    last_name: str
    nickname: str
    pilot_number: int
    steam_id: str | None = None
    pending_profile_changes: dict | None = None
    rejection_reason: str | None = None
    request_snapshot: dict[str, Any] | None = None
    device_label: str | None = None
    device_id: str | None = None
    same_device_account_count: int = Field(default=1, ge=1)
    same_device_logins: list[str] = Field(default_factory=list)
    ip_id: str | None = None
    same_ip_account_count: int = Field(default=1, ge=1)
    same_ip_logins: list[str] = Field(default_factory=list)
    created_at: UtcDateTime
    resolved_at: UtcDateTime
    resolved_by: int | None = None

    model_config = {"from_attributes": True}


class SteamBlacklistEntryRead(BaseModel):
    id: int
    steam_id: str
    reason: str
    created_at: UtcDateTime
    updated_at: UtcDateTime

    model_config = {"from_attributes": True}


class SteamBlacklistEntryCreate(BaseModel):
    steam_id: str = Field(min_length=1, max_length=50, pattern=r"^\d+$")
    reason: str = Field(min_length=1, max_length=1000)


class SteamBlacklistEntryUpdate(SteamBlacklistEntryCreate):
    pass


class UserUpdate(BaseModel):
    email: EmailStr | None = None
    first_name: str | None = Field(default=None, max_length=50)
    last_name: str | None = Field(default=None, max_length=50)
    nickname: str | None = Field(default=None, max_length=80)
    country: str | None = Field(default=None, max_length=50)
    discord: str | None = Field(default=None, max_length=100)
    avatar_color: str | None = Field(default=None, pattern=r"^#[0-9A-Fa-f]{6}$")
    show_pilot_roles: bool | None = None
    card_look: str | None = Field(default=None, pattern=CARD_LOOK_PATTERN)
    games: list[GameCode] | None = Field(default=None, min_length=1, max_length=4)
    favorite_car: str | None = Field(default=None, max_length=80)
    iracing_id: str | None = Field(default=None, pattern=r"^[1-9][0-9]{0,11}$")

    @field_validator("iracing_id", mode="before")
    @classmethod
    def blank_iracing_id_is_none(cls, value: Any):
        return (value.strip() or None) if isinstance(value, str) else value


class UserAdminUpdate(UserUpdate):
    login: str | None = Field(default=None, min_length=3, max_length=50)
    steam_id: str | None = Field(default=None, min_length=1, max_length=50, pattern=r"^\d+$")
    pilot_number: int | None = Field(default=None, ge=0, le=999)
    sr: float | None = Field(default=None, ge=MIN_SR, le=MAX_SR)
    rating: int | None = Field(default=None, ge=int(MIN_RATING), le=int(MAX_RATING))
    game_ratings: dict[GameCode, int] | None = None
    # Full account controls are accepted only by the system administrator.
    role: Role | None = None
    status: UserStatus | None = None
    team_id: int | None = Field(default=None, ge=1)
    password: str | None = Field(default=None, min_length=8, max_length=128)
    rating_race_count: int | None = Field(default=None, ge=0)
    game_rating_race_counts: dict[GameCode, int] | None = None
    ban_end: UtcDateTime | None = None
    timeout_end: UtcDateTime | None = None
    exclude_from_rer: bool | None = None

    @field_validator("game_ratings")
    @classmethod
    def valid_game_ratings(cls, value: dict[GameCode, int] | None):
        if value is None:
            return value
        for rating in value.values():
            if rating < MIN_RATING or rating > MAX_RATING:
                raise ValueError(f"Ratings must be between {int(MIN_RATING)} and {int(MAX_RATING)}")
        return value

    @field_validator("game_rating_race_counts")
    @classmethod
    def valid_game_rating_race_counts(cls, value: dict[GameCode, int] | None):
        if value is None:
            return value
        if any(count < 0 for count in value.values()):
            raise ValueError("Race counts cannot be negative")
        return value


class ProfileBestLapRead(BaseModel):
    track: str
    track_id: str | None = None
    game: GameCode
    best_lap_ms: int = Field(gt=0)
    session: Literal["qualification", "race"]
    car_model: str | None = None
    race_id: int
    race_name: str
    recorded_at: UtcDateTime


class ProfileRecentResultRead(BaseModel):
    race_id: int
    race_name: str
    game: GameCode
    track: str
    recorded_at: UtcDateTime
    position: int | None = None
    disqualified: bool = False
    class_name: str | None = None
    is_multiclass: bool = False
    finish_ms: int | None = None
    best_lap_ms: int | None = None
    car_model: str | None = None
    rating_before: int | None = None
    rating_after: int | None = None
    rating_change: int | None = None


class ProfileRatingPointRead(BaseModel):
    race_id: int
    race_name: str
    game: GameCode
    recorded_at: UtcDateTime
    rating: int
    change: int = 0


class ProfileIracingPointRead(BaseModel):
    race_id: int
    race_name: str
    recorded_at: UtcDateTime
    irating: int
    license_category: str | None = None


class ProfileIracingRead(BaseModel):
    irating: int | None = None
    license_class: Literal["R", "D", "C", "B", "A", "P"] | None = None
    safety_rating: float | None = None
    license_category: str | None = None
    recorded_at: UtcDateTime
    history: list[ProfileIracingPointRead] = Field(default_factory=list)


class ProfileAnalyticsRead(BaseModel):
    favorite_car: str | None = None
    best_laps: list[ProfileBestLapRead] = Field(default_factory=list)
    recent_results: list[ProfileRecentResultRead] = Field(default_factory=list)
    rating_history: list[ProfileRatingPointRead] = Field(default_factory=list)
    iracing: ProfileIracingRead | None = None


class TeamBase(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    abbreviation: str = Field(min_length=3, max_length=3)
    description: str = Field(default="", max_length=1000)
    avatar_color: str = Field(default="#dc2626", pattern=r"^#[0-9A-Fa-f]{6}$")

    @field_validator("abbreviation")
    @classmethod
    def valid_abbreviation(cls, value: str):
        return normalize_team_abbreviation(value)


class TeamCreate(TeamBase):
    pass


class TeamUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    abbreviation: str | None = Field(default=None, min_length=3, max_length=3)
    description: str | None = Field(default=None, max_length=1000)
    avatar_color: str | None = Field(default=None, pattern=r"^#[0-9A-Fa-f]{6}$")

    @field_validator("abbreviation")
    @classmethod
    def valid_abbreviation(cls, value: str | None):
        return normalize_team_abbreviation(value) if value is not None else value


class TeamOwnerTransfer(BaseModel):
    new_owner_id: int = Field(ge=1)


class TeamMemberRead(BaseModel):
    id: int
    login: str
    first_name: str
    last_name: str
    nickname: str
    pilot_number: int
    country: str | None
    sr: float = Field(ge=MIN_SR, le=MAX_SR)
    rating: int = Field(ge=int(MIN_RATING), le=int(MAX_RATING))
    rating_race_count: int = Field(ge=0)
    game_ratings: dict[str, GameRatingRead] = Field(default_factory=dict)
    team_id: int | None = None
    team_name: str | None = None
    team_abbreviation: str | None = None
    avatar_color: str
    avatar_url: str | None = None
    exclude_from_rer: bool = False
    games: list[str] = Field(default_factory=list)
    pilot_roles: list[PilotRoleRead] = Field(default_factory=list)
    created_at: UtcDateTime

    model_config = {"from_attributes": True}


class TeamApplicationRead(BaseModel):
    id: int
    team_id: int
    user_id: int
    status: TeamApplicationStatus
    created_at: UtcDateTime
    updated_at: UtcDateTime
    resolved_at: UtcDateTime | None
    resolved_by: int | None
    user: TeamMemberRead


class TeamCreationRequestRead(BaseModel):
    id: int
    requester_id: int
    name: str
    abbreviation: str
    description: str
    avatar_color: str
    avatar_url: str | None = None
    status: TeamApplicationStatus
    team_id: int | None
    created_at: UtcDateTime
    updated_at: UtcDateTime
    resolved_at: UtcDateTime | None
    resolved_by: int | None
    requester: TeamMemberRead


class TeamLiveryImageRead(BaseModel):
    id: int
    image_url: str
    original_filename: str
    created_at: UtcDateTime

    model_config = {"from_attributes": True}


class TeamLiveryArchiveRead(BaseModel):
    archive_filename: str
    size_bytes: int = Field(ge=0)
    uploaded_at: UtcDateTime

    model_config = {"from_attributes": True}


class UserLiveryImageRead(BaseModel):
    id: int
    image_url: str
    original_filename: str
    created_at: UtcDateTime

    model_config = {"from_attributes": True}


class UserLiveryRead(BaseModel):
    user_id: int
    package_id: str
    custom_skin_name: str
    cars_archive_url: str
    cars_archive_size: int = Field(ge=0)
    liveries_archive_url: str
    liveries_archive_size: int = Field(ge=0)
    uploaded_at: UtcDateTime
    images: list[UserLiveryImageRead] = Field(default_factory=list)


class UserLiveryCatalogRead(UserLiveryRead):
    pilot_name: str
    pilot_number: int
    images: list[UserLiveryImageRead] = Field(default_factory=list)


class TeamRead(BaseModel):
    id: int
    name: str
    abbreviation: str
    description: str
    avatar_color: str
    avatar_url: str | None = None
    owner_id: int | None
    owner_login: str | None = None
    owner_nickname: str | None = None
    member_count: int
    member_limit: int
    average_rating: int = Field(ge=0)
    can_join: bool
    is_member: bool
    is_owner: bool
    can_manage: bool
    my_application_status: TeamApplicationStatus | None = None
    pending_application_count: int = 0
    is_legacy: bool = False
    created_at: UtcDateTime
    updated_at: UtcDateTime


class TeamLegacyUpdate(BaseModel):
    is_legacy: bool


class TeamLegacyRead(BaseModel):
    id: int
    is_legacy: bool


class TeamDetailRead(TeamRead):
    members: list[TeamMemberRead]
    applications: list[TeamApplicationRead] = Field(default_factory=list)
    livery_image_count: int = Field(default=0, ge=0)
    livery_images: list[TeamLiveryImageRead] = Field(default_factory=list)
    livery_archive: TeamLiveryArchiveRead | None = None


class TeamConfigRead(BaseModel):
    member_limit: int
    my_create_request_status: TeamApplicationStatus | None = None
    pending_creation_request_count: int = 0


class TeamConfigUpdate(BaseModel):
    member_limit: int = Field(ge=1, le=100)


class RoleUpdate(BaseModel):
    role: Role


class TimeoutRequest(BaseModel):
    timeout_end: UtcDateTime


class AdminDangerDeleteRequest(BaseModel):
    confirmation: str = Field(min_length=1, max_length=60)
    confirmation_repeat: str = Field(min_length=1, max_length=60)
    password: str = Field(min_length=1, max_length=128)


class RegisteredPilot(BaseModel):
    user_id: int
    car_model: str
    pilot_number: int
    registered_at: UtcDateTime


class WeatherChances(BaseModel):
    clear: int = Field(default=100, ge=0, le=100)
    partly_cloudy: int = Field(default=0, ge=0, le=100)
    overcast: int = Field(default=0, ge=0, le=100)
    light_rain: int = Field(default=0, ge=0, le=100)
    heavy_rain: int = Field(default=0, ge=0, le=100)
    storm: int = Field(default=0, ge=0, le=100)


CREW_MAX_PILOTS_LIMIT = 6


def validate_event_format(is_team_event: bool | None, is_crew_event: bool | None, crew_max_pilots: int | None) -> None:
    """A race or championship is solo, team or crew; a crew one names its crew size."""
    if is_team_event and is_crew_event:
        raise ValueError("A race cannot be both a team race and a crew race")
    if is_crew_event and crew_max_pilots is None:
        raise ValueError("Set the maximum number of pilots in a crew")


class RaceAssetClass(BaseModel):
    name: str = Field(min_length=1, max_length=50)
    cars: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def normalize_items(self):
        self.name = self.name.strip()
        seen: set[str] = set()
        self.cars = [car for car in (item.strip() for item in self.cars) if car and not (car.lower() in seen or seen.add(car.lower()))]
        return self


class RaceBase(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    description: str
    server_link: str = Field(max_length=255)
    lmu_results_at: UtcDateTime | None = None
    registration_start: UtcDateTime
    datetime_start: UtcDateTime
    datetime_end: UtcDateTime
    practice_start_time: time | None = None
    practice_end_time: time | None = None
    qualification_start_time: time | None = None
    qualification_end_time: time | None = None
    race_session_start_time: time | None = None
    race_session_end_time: time | None = None
    briefing_start_time: time | None = None
    briefing_end_time: time | None = None
    required_pit_stops: int = Field(default=0, ge=0, le=20)
    max_pilots: int = Field(ge=1, le=500)
    car_class: str = Field(min_length=1, max_length=50)
    track: str = Field(min_length=1, max_length=100)
    track_id: str | None = Field(default=None, max_length=80)
    mods_pack: list[str] = Field(default_factory=list)
    allowed_cars: list[str] = Field(default_factory=list)
    # Two or more make the race multiclass (Assetto Corsa only); car_class and allowed_cars then follow from them.
    car_classes: list[RaceAssetClass] = Field(default_factory=list, max_length=8)
    weather_chances: WeatherChances = Field(default_factory=WeatherChances)
    track_temperature: float | None = Field(default=None, ge=-50, le=80)
    game: GameCode = "ACC"
    has_qualification: bool = True
    scoring_system: ChampionshipScoringSystem = ChampionshipScoringSystem.fia
    pole_bonus_enabled: bool = False
    is_team_event: bool = False
    is_crew_event: bool = False
    crew_max_pilots: int | None = Field(default=None, ge=1, le=CREW_MAX_PILOTS_LIMIT)
    is_official: bool = False

    @model_validator(mode="after")
    def validate_crew_format(self):
        validate_event_format(self.is_team_event, self.is_crew_event, self.crew_max_pilots)
        return self


class RaceCreate(RaceBase):
    pass


class TrackImageCrop(BaseModel):
    zoom: float = Field(default=1, ge=1, le=3)
    x: float = Field(default=50, ge=0, le=100)
    y: float = Field(default=50, ge=0, le=100)


class TrackImageCropUpdate(TrackImageCrop):
    game: AssetGameCode
    track: str = Field(min_length=1, max_length=160)


class RaceAssetGameConfig(BaseModel):
    tracks: list[str] = Field(default_factory=list)
    classes: list[RaceAssetClass] = Field(default_factory=list)
    track_images: dict[str, str] = Field(default_factory=dict)
    track_image_crops: dict[str, TrackImageCrop] = Field(default_factory=dict)
    track_ids: dict[str, str] = Field(default_factory=dict)
    expected_average_lap_ms: dict[str, int] = Field(default_factory=dict)

    @model_validator(mode="after")
    def normalize_items(self):
        seen_tracks: set[str] = set()
        self.tracks = [
            track
            for track in (item.strip() for item in self.tracks)
            if track and not (track.lower() in seen_tracks or seen_tracks.add(track.lower()))
        ]
        allowed_tracks = {track.lower(): track for track in self.tracks}
        incoming_track_ids = {str(track).strip().lower(): str(track_id).strip() for track, track_id in self.track_ids.items() if str(track_id).strip()}
        used_track_ids: set[str] = set()
        # Ids that came with the tracks are settled first: a new track cannot take one.
        settled = {
            track: normalize_track_asset_id(incoming_track_ids.get(track.lower()), track, used_track_ids)
            for track in sorted(self.tracks, key=lambda item: item.lower() not in incoming_track_ids)
        }
        self.track_ids = {track: settled[track] for track in self.tracks}
        self.track_images = {
            allowed_tracks[track.strip().lower()]: str(image_url).strip()
            for track, image_url in self.track_images.items()
            if track.strip().lower() in allowed_tracks and str(image_url).strip()
        }
        self.track_image_crops = {
            allowed_tracks[track.strip().lower()]: crop
            for track, crop in self.track_image_crops.items()
            if track.strip().lower() in allowed_tracks
        }
        self.expected_average_lap_ms = {
            allowed_tracks[track.strip().lower()]: int(lap_ms)
            for track, lap_ms in self.expected_average_lap_ms.items()
            if track.strip().lower() in allowed_tracks and int(lap_ms) > 0
        }
        seen_classes: set[str] = set()
        self.classes = [item for item in self.classes if not (item.name.lower() in seen_classes or seen_classes.add(item.name.lower()))]
        return self


class AcCarMod(BaseModel):
    """The Assetto Corsa mod behind a car: its content folder."""

    folder: str = Field(min_length=1, max_length=160)


class AcCarModsUpdate(BaseModel):
    ac_car_mods: dict[str, AcCarMod] = Field(max_length=300)


class RaceAssetsConfig(RaceAssetGameConfig):
    car_model_ids: dict[str, int] = Field(default_factory=dict, max_length=200)
    ac_car_mods: dict[str, AcCarMod] = Field(default_factory=dict, max_length=300)
    games: dict[AssetGameCode, RaceAssetGameConfig] = Field(default_factory=dict)

    @model_validator(mode="before")
    @classmethod
    def accept_legacy_shape(cls, value):
        if isinstance(value, dict) and "games" not in value:
            legacy = {
                "tracks": value.get("tracks", []),
                "classes": value.get("classes", []),
                "track_images": value.get("track_images", {}),
                "track_image_crops": value.get("track_image_crops", {}),
                "track_ids": value.get("track_ids", {}),
                "expected_average_lap_ms": value.get("expected_average_lap_ms", {}),
                "car_model_ids": value.get("car_model_ids", {}),
                "ac_car_mods": value.get("ac_car_mods", {}),
            }
            return {
                **legacy,
                "games": {
                    "ACC": legacy,
                    "AC": {"tracks": [], "classes": []},
                    "iRacing": {"tracks": [], "classes": []},
                    "LMU": {"tracks": [], "classes": []},
                },
            }
        return value

    @model_validator(mode="after")
    def sync_legacy_acc_fields(self):
        self.car_model_ids = {
            str(name).strip(): int(model_id)
            for name, model_id in self.car_model_ids.items()
            if str(name).strip() and 0 <= int(model_id) <= 100
        }
        allowed_games = ("ACC", "AC", "iRacing", "LMU")
        self.games = {game: self.games.get(game, RaceAssetGameConfig()) for game in allowed_games}
        if not self.tracks and not self.classes and not self.track_images and not self.track_image_crops and not self.expected_average_lap_ms:
            acc = self.games["ACC"]
            self.tracks = list(acc.tracks)
            self.classes = list(acc.classes)
            self.track_images = dict(acc.track_images)
            self.track_image_crops = dict(acc.track_image_crops)
            self.track_ids = dict(acc.track_ids)
            self.expected_average_lap_ms = dict(acc.expected_average_lap_ms)
        else:
            if not self.track_image_crops:
                self.track_image_crops = dict(self.games["ACC"].track_image_crops)
            if not self.expected_average_lap_ms:
                self.expected_average_lap_ms = dict(self.games["ACC"].expected_average_lap_ms)
        self.games["ACC"] = RaceAssetGameConfig(
            tracks=self.tracks,
            classes=self.classes,
            track_images=self.track_images,
            track_image_crops=self.track_image_crops,
            track_ids=self.track_ids,
            expected_average_lap_ms=self.expected_average_lap_ms,
        )
        return self


class RaceUpdate(BaseModel):
    name: str | None = Field(default=None, max_length=100)
    description: str | None = None
    server_link: str | None = Field(default=None, max_length=255)
    lmu_results_at: UtcDateTime | None = None
    registration_start: UtcDateTime | None = None
    datetime_start: UtcDateTime | None = None
    datetime_end: UtcDateTime | None = None
    practice_start_time: time | None = None
    practice_end_time: time | None = None
    qualification_start_time: time | None = None
    qualification_end_time: time | None = None
    race_session_start_time: time | None = None
    race_session_end_time: time | None = None
    briefing_start_time: time | None = None
    briefing_end_time: time | None = None
    required_pit_stops: int = Field(default=0, ge=0, le=20)
    max_pilots: int | None = Field(default=None, ge=1, le=500)
    car_class: str | None = Field(default=None, max_length=50)
    track: str | None = Field(default=None, max_length=100)
    track_id: str | None = Field(default=None, max_length=80)
    mods_pack: list[str] | None = None
    allowed_cars: list[str] | None = None
    car_classes: list[RaceAssetClass] | None = Field(default=None, max_length=8)
    weather_chances: WeatherChances | None = None
    track_temperature: float | None = Field(default=None, ge=-50, le=80)
    status: RaceStatus | None = None
    results: dict | list | None = None
    game: GameCode | None = None
    has_qualification: bool | None = None
    scoring_system: ChampionshipScoringSystem | None = None
    pole_bonus_enabled: bool | None = None
    is_team_event: bool | None = None
    is_crew_event: bool | None = None
    crew_max_pilots: int | None = Field(default=None, ge=1, le=CREW_MAX_PILOTS_LIMIT)
    is_official: bool | None = None


class TeamRaceRegistrationRead(BaseModel):
    id: int
    race_id: int
    team_id: int
    team_name: str | None = None
    team_abbreviation: str | None = None
    team_avatar_color: str | None = None
    team_avatar_url: str | None = None
    car_model: str
    livery: str | None = None
    race_number: int
    drivers: list[dict] = Field(default_factory=list)
    registered_by: int | None = None
    registered_at: UtcDateTime
    updated_at: UtcDateTime

    model_config = {"from_attributes": True}


class RaceRead(RaceBase):
    # Read as saved: an event set up before the limit was lowered must still open.
    crew_max_pilots: int | None = None
    id: int
    status: RaceStatus
    is_passed: bool
    results: dict | list | None
    rating_applied: bool
    video_url: str | None = None
    video_filename: str | None = None
    video_uploaded_at: UtcDateTime | None = None
    championship_id: int | None = None
    championship_round: int | None = None
    creator_id: int
    registered_pilots: list[dict]
    team_registrations: list[TeamRaceRegistrationRead] = Field(default_factory=list)
    # Approved crews of a crew race (a championship stage shows the championship's crews).
    crew_entries: list[dict] = Field(default_factory=list)
    created_at: UtcDateTime
    updated_at: UtcDateTime

    @field_validator("results", mode="before")
    @classmethod
    def redact_steam_identifiers(cls, value: Any):
        """Keep ACC/LMU result internals out of browser-facing race JSON.

        Result payloads retain player IDs in the database for matching and
        recalculation, but those identifiers are not needed by the public UI.
        Admin-only entrylist/export endpoints still read the original data.
        """
        hidden_keys = {"steam_id", "steamId", "player_id", "playerID", "playerId"}

        def scrub(item: Any):
            if isinstance(item, dict):
                return {key: scrub(child) for key, child in item.items() if key not in hidden_keys}
            if isinstance(item, list):
                return [scrub(child) for child in item]
            return item

        return scrub(value)

    model_config = {"from_attributes": True}


class RaceManageRead(BaseModel):
    id: int
    name: str
    description: str
    server_link: str
    lmu_results_at: UtcDateTime | None = None
    status: RaceStatus
    registration_start: UtcDateTime
    datetime_start: UtcDateTime
    datetime_end: UtcDateTime
    max_pilots: int
    registered_count: int
    car_class: str
    car_classes: list[RaceAssetClass] = Field(default_factory=list)
    track: str
    track_id: str | None = None
    weather_chances: WeatherChances = Field(default_factory=WeatherChances)
    track_temperature: float | None = Field(default=None, ge=-50, le=80)
    game: str
    has_qualification: bool
    scoring_system: ChampionshipScoringSystem
    pole_bonus_enabled: bool
    is_team_event: bool
    is_crew_event: bool = False
    crew_max_pilots: int | None = None
    rating_applied: bool
    championship_id: int | None = None
    championship_round: int | None = None
    creator_id: int
    is_official: bool
    created_at: UtcDateTime
    updated_at: UtcDateTime


class FanVoteConfigRead(BaseModel):
    duration_hours: int = Field(ge=1, le=168)


class FanVoteConfigUpdate(BaseModel):
    duration_hours: int = Field(ge=1, le=168)


class FanVoteOptionRead(BaseModel):
    user_id: int
    login: str
    nickname: str
    first_name: str
    last_name: str
    pilot_number: int
    team_name: str | None = None
    team_abbreviation: str | None = None
    avatar_color: str
    avatar_url: str | None = None
    rating: int
    game_ratings: dict[str, GameRatingRead] = Field(default_factory=dict)
    exclude_from_rer: bool = False
    sr: float
    votes: int = 0
    percentage: float = 0


class FanVoteRead(BaseModel):
    enabled: bool
    is_open: bool
    show_results: bool
    duration_hours: int
    started_at: UtcDateTime | None = None
    ends_at: UtcDateTime | None = None
    total_votes: int = 0
    my_vote_user_id: int | None = None
    options: list[FanVoteOptionRead] = Field(default_factory=list)


class FanVoteSetup(BaseModel):
    option_user_ids: list[int] = Field(min_length=3, max_length=3)

    @field_validator("option_user_ids")
    @classmethod
    def unique_options(cls, value: list[int]):
        if len(set(value)) != len(value):
            raise ValueError("Choose three different pilots")
        return value


class FanVoteCast(BaseModel):
    target_user_id: int = Field(ge=1)


class RaceRegisterRequest(BaseModel):
    car_model: str = Field(min_length=1, max_length=80)
    livery: Livery = None
    pilot_number: int | None = Field(default=None, ge=1, le=999)


class TeamRaceDriverInput(BaseModel):
    user_id: int = Field(ge=1)


class TeamRaceRegisterRequest(BaseModel):
    car_model: str = Field(min_length=1, max_length=80)
    livery: Livery = None
    race_number: int = Field(ge=1, le=999)
    drivers: list[TeamRaceDriverInput] = Field(min_length=1, max_length=6)

    @field_validator("drivers")
    @classmethod
    def unique_drivers(cls, value: list[TeamRaceDriverInput]):
        ids = [item.user_id for item in value]
        if len(ids) != len(set(ids)):
            raise ValueError("Choose different team pilots")
        return value


class ResultsUpload(BaseModel):
    results: dict | list


class AccResultsUpload(BaseModel):
    qualification_results: dict | None = None
    race_results: dict


LAP_SECTOR_COUNT = 3
MAX_SECTOR_MS = 24 * 60 * 60 * 1000
MAX_RESULT_LAPS = 10_000


class ManualResultRow(BaseModel):
    user_id: int
    finish_ms: int = Field(ge=0)
    lap_count: int = Field(default=0, ge=0)
    best_lap_ms: int | None = Field(default=None, ge=0)
    qualification_best_lap_ms: int | None = Field(default=None, ge=0)
    # Timing taken from the game's own session file when the results are entered:
    # the pilot's best time in each of the lap's three sectors (None where there is
    # none) and the number of valid laps they come from. Kept for the track records.
    best_sectors_ms: list[int | None] | None = None
    valid_laps: int | None = Field(default=None, ge=0, le=MAX_RESULT_LAPS)
    qualification_best_sectors_ms: list[int | None] | None = None
    qualification_valid_laps: int | None = Field(default=None, ge=0, le=MAX_RESULT_LAPS)
    # The stewards annulled the pilot's laps: their best laps and sectors are not records. The result stands.
    laps_annulled: bool | None = None

    @field_validator("best_sectors_ms", "qualification_best_sectors_ms")
    @classmethod
    def validate_sector_times(cls, value: list[int | None] | None) -> list[int | None] | None:
        if value is None:
            return None
        if len(value) != LAP_SECTOR_COUNT:
            raise ValueError(f"Sector times must be {LAP_SECTOR_COUNT} values")
        if any(item is not None and not 0 < item <= MAX_SECTOR_MS for item in value):
            raise ValueError("A sector time must be a positive number of milliseconds")
        return value


class ManualResultsUpload(BaseModel):
    rows: list[ManualResultRow] = Field(min_length=1)


class ChampionshipStageCreate(BaseModel):
    name: str | None = Field(default=None, max_length=100)
    datetime_start: UtcDateTime
    track: str | None = Field(default=None, max_length=100)
    car_class: str | None = Field(default=None, max_length=50)
    server_link: str | None = Field(default="", max_length=255)
    lmu_results_at: UtcDateTime | None = None
    has_qualification: bool = True
    scoring_system: ChampionshipScoringSystem = ChampionshipScoringSystem.fia
    pole_bonus_enabled: bool = False
    is_team_event: bool | None = None


class ChampionshipCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=3000)
    classes: list[str] = Field(default_factory=list, min_length=1, max_length=8)
    registration_start: UtcDateTime
    registration_end: UtcDateTime
    championship_start: UtcDateTime
    championship_end: UtcDateTime
    video_url: str | None = Field(default=None, max_length=255)
    game: GameCode = "ACC"
    car_change_allowed: bool = False
    scoring_system: ChampionshipScoringSystem = ChampionshipScoringSystem.fia
    pole_bonus_enabled: bool = False
    is_team_event: bool = False
    is_crew_event: bool = False
    crew_max_pilots: int | None = Field(default=None, ge=1, le=CREW_MAX_PILOTS_LIMIT)
    is_published: bool = False
    stages: list[ChampionshipStageCreate] = Field(default_factory=list, max_length=50)

    @model_validator(mode="after")
    def validate_dates_and_classes(self):
        if self.registration_end <= self.registration_start:
            raise ValueError("Registration end must be after registration start")
        if self.registration_end >= self.championship_start:
            raise ValueError("Registration must end before the championship starts")
        if self.championship_end <= self.championship_start:
            raise ValueError("Championship end must be after championship start")
        if self.registration_end > self.championship_end:
            raise ValueError("Registration must end before the championship ends")
        seen: set[str] = set()
        self.classes = [item for item in (value.strip() for value in self.classes) if item and not (item.lower() in seen or seen.add(item.lower()))]
        if not self.classes:
            raise ValueError("Choose at least one class")
        validate_event_format(self.is_team_event, self.is_crew_event, self.crew_max_pilots)
        return self


class ChampionshipUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=3000)
    classes: list[str] | None = Field(default=None, min_length=1, max_length=8)
    registration_start: UtcDateTime | None = None
    registration_end: UtcDateTime | None = None
    championship_start: UtcDateTime | None = None
    championship_end: UtcDateTime | None = None
    video_url: str | None = Field(default=None, max_length=255)
    game: GameCode | None = None
    car_change_allowed: bool | None = None
    scoring_system: ChampionshipScoringSystem | None = None
    pole_bonus_enabled: bool | None = None
    is_team_event: bool | None = None
    is_crew_event: bool | None = None
    crew_max_pilots: int | None = Field(default=None, ge=1, le=CREW_MAX_PILOTS_LIMIT)
    is_published: bool | None = None

    @model_validator(mode="after")
    def normalize_items(self):
        if self.classes is not None:
            seen: set[str] = set()
            self.classes = [item for item in (value.strip() for value in self.classes) if item and not (item.lower() in seen or seen.add(item.lower()))]
            if not self.classes:
                raise ValueError("Choose at least one class")
        return self


class ChampionshipStageAdd(ChampionshipStageCreate):
    pass


class ChampionshipStageUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    datetime_start: UtcDateTime | None = None
    track: str | None = Field(default=None, max_length=100)
    car_class: str | None = Field(default=None, max_length=50)
    server_link: str | None = Field(default=None, max_length=255)
    lmu_results_at: UtcDateTime | None = None
    has_qualification: bool | None = None
    scoring_system: ChampionshipScoringSystem | None = None
    pole_bonus_enabled: bool | None = None
    is_team_event: bool | None = None


class ChampionshipApplyRequest(BaseModel):
    pilot_number: int = Field(ge=0, le=999)
    car_model: str = Field(min_length=1, max_length=80)
    livery: Livery = None


class ChampionshipRegistrationModeration(BaseModel):
    status: TeamApplicationStatus
    car_model: str | None = Field(default=None, max_length=80)
    pilot_number: int | None = Field(default=None, ge=0, le=999)

    @field_validator("status")
    @classmethod
    def valid_status(cls, value: TeamApplicationStatus):
        if value not in {TeamApplicationStatus.approved, TeamApplicationStatus.rejected}:
            raise ValueError("Use approved or rejected")
        return value


class ChampionshipParticipantAdd(BaseModel):
    user_id: int = Field(ge=1)
    car_model: str = Field(min_length=1, max_length=80)
    pilot_number: int = Field(ge=0, le=999)


class ChampionshipCarUpdate(BaseModel):
    car_model: str = Field(min_length=1, max_length=80)
    livery: Livery = None


class ChampionshipRegistrationRead(BaseModel):
    id: int
    championship_id: int
    user_id: int
    status: TeamApplicationStatus
    car_model: str | None = None
    livery: str | None = None
    pilot_number: int
    created_at: UtcDateTime
    updated_at: UtcDateTime
    resolved_at: UtcDateTime | None = None
    resolved_by: int | None = None
    user: TeamMemberRead


class ChampionshipStandingRead(BaseModel):
    user_id: int
    login: str
    first_name: str
    last_name: str
    nickname: str
    pilot_number: int
    team_id: int | None = None
    team_name: str | None = None
    team_abbreviation: str | None = None
    avatar_color: str
    avatar_url: str | None = None
    rating: int
    game_ratings: dict[str, GameRatingRead] = Field(default_factory=dict)
    exclude_from_rer: bool = False
    sr: float
    points: int
    pole_points: int = 0
    starts: int = 0
    wins: int = 0
    second_places: int = 0
    third_places: int = 0
    best_finish: int | None = None


class ChampionshipCrewStandingRead(BaseModel):
    crew_id: int
    name: str
    race_number: int | None = None
    car_model: str | None = None
    points: int
    pole_points: int = 0
    starts: int = 0
    wins: int = 0
    second_places: int = 0
    third_places: int = 0
    best_finish: int | None = None


class ChampionshipRead(BaseModel):
    id: int
    name: str
    description: str
    classes: list[str]
    registration_start: UtcDateTime
    registration_end: UtcDateTime
    championship_start: UtcDateTime
    championship_end: UtcDateTime
    video_url: str | None = None
    game: str
    car_change_allowed: bool
    scoring_system: ChampionshipScoringSystem
    pole_bonus_enabled: bool
    is_team_event: bool
    is_crew_event: bool = False
    crew_max_pilots: int | None = None
    is_published: bool
    creator_id: int
    status: str
    can_apply: bool = False
    my_registration_status: TeamApplicationStatus | None = None
    participant_count: int = 0
    pending_count: int = 0
    stages: list[RaceRead] = Field(default_factory=list)
    registrations: list[ChampionshipRegistrationRead] = Field(default_factory=list)
    standings: list[ChampionshipStandingRead] = Field(default_factory=list)
    crew_standings: list[ChampionshipCrewStandingRead] = Field(default_factory=list)
    created_at: UtcDateTime
    updated_at: UtcDateTime


class PenaltyBase(BaseModel):
    race_id: int
    target_id: int
    penalty_type: PenaltyType
    # Zero for a disqualification; what the other types need is checked in set_penalty_type.
    penalty_value: float = Field(ge=0)
    time_penalty_ms: float | None = Field(default=None, ge=0)
    sr_penalty_value: float | None = Field(default=None, ge=0)
    description: str = Field(min_length=1)


class PenaltyCreate(PenaltyBase):
    @model_validator(mode="after")
    def normalize_penalty_impacts(self):
        if self.time_penalty_ms is None:
            self.time_penalty_ms = self.penalty_value if self.penalty_type == PenaltyType.time else 0
        if self.sr_penalty_value is None:
            self.sr_penalty_value = self.penalty_value if self.penalty_type == PenaltyType.sr else 0
        # Which of the two a penalty needs depends on the race's game: see create_penalty.
        return self


class PenaltyRead(PenaltyBase):
    id: int
    issuer_id: int
    created_at: UtcDateTime
    status: PenaltyStatus
    is_applied: bool
    sr_applied_value: float = 0.0

    model_config = {"from_attributes": True}


class PenaltyDetailRead(PenaltyRead):
    race_name: str | None = None
    target_login: str | None = None
    target_nickname: str | None = None
    target_pilot_number: int | None = None
    target_avatar_color: str | None = None
    target_avatar_url: str | None = None
    target_rating: int | None = None
    target_exclude_from_rer: bool = False
    target_team_name: str | None = None
    target_team_abbreviation: str | None = None
    issuer_login: str | None = None
    issuer_nickname: str | None = None
    issuer_rating: int | None = None
    issuer_exclude_from_rer: bool = False
    issuer_team_name: str | None = None
    issuer_team_abbreviation: str | None = None


class AppealCreate(BaseModel):
    race_id: int
    penalty_id: int
    proof_link: HttpUrl
    description: str = Field(min_length=1)


class AppealModerationRequest(BaseModel):
    status: AppealStatus
    rejection_reason: str | None = None


class AppealRead(BaseModel):
    id: int
    created_at: UtcDateTime
    user_id: int
    race_id: int
    penalty_id: int
    proof_link: str
    description: str
    rejection_reason: str | None
    status: AppealStatus
    moderator_id: int | None

    model_config = {"from_attributes": True}


class SetupCreate(BaseModel):
    race_id: int | None = None
    car_model: str = Field(min_length=1, max_length=50)
    setup_data: str = Field(min_length=1, max_length=255)
    description: str | None = None


class SetupRead(SetupCreate):
    id: int
    user_id: int
    created_at: UtcDateTime

    model_config = {"from_attributes": True}


class BannerUpdate(BaseModel):
    image_url: str = Field(default="", max_length=255)
    link_url: str = Field(default="#", max_length=255)


class BannerRead(BannerUpdate):
    id: int
    position: BannerPosition
    updated_at: UtcDateTime
    updated_by: int | None

    model_config = {"from_attributes": True}


class BannerFileRead(BaseModel):
    name: str
    url: str
    size: int
    updated_at: UtcDateTime


class NewsItemRead(BaseModel):
    id: int
    title: str
    body: str
    image_url: str
    is_published: bool
    is_pinned: bool
    created_at: UtcDateTime
    updated_at: UtcDateTime
    created_by: int | None

    model_config = {"from_attributes": True}


class NewsItemUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=120)
    body: str | None = Field(default=None, min_length=1, max_length=1000)
    is_published: bool | None = None
    is_pinned: bool | None = None


class NewsSettingsRead(BaseModel):
    auto_rotate_seconds: int = Field(default=30, ge=5, le=3600)
    manual_pause_seconds: int = Field(default=300, ge=0, le=3600)


class NewsSettingsUpdate(NewsSettingsRead):
    pass


class AuditLogRead(BaseModel):
    id: int
    created_at: UtcDateTime
    actor_id: int | None = None
    actor_login: str | None = None
    actor_role: str | None = None
    method: str
    path: str
    status_code: int
    action: str
    details: dict = Field(default_factory=dict)


class TwitchStatus(BaseModel):
    channel_login: str
    channel_url: str
    is_configured: bool
    is_live: bool
    status: Literal["live", "vod", "channel"]
    embed_type: Literal["channel", "video"]
    embed_value: str
    external_url: str
    title: str | None = None
    game_name: str | None = None
    thumbnail_url: str | None = None
    viewer_count: int | None = None
    started_at: UtcDateTime | None = None
    published_at: UtcDateTime | None = None


class TwitchConfigRead(BaseModel):
    fallback_video_url: str = ""
    fallback_video_id: str = ""
    fallback_video_title: str = ""
    fallback_video_thumbnail_url: str = ""


class TwitchConfigUpdate(BaseModel):
    fallback_video_url: str = Field(default="", max_length=300)
    fallback_video_title: str = Field(default="", max_length=120)


class DonationEntry(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    amount: str = Field(min_length=1, max_length=40)
    message: str = Field(default="", max_length=120)


class DonationSettingsRead(BaseModel):
    donation_url: str = ""
    top_donations: list[DonationEntry] = Field(default_factory=list)


class DonationSettingsUpdate(BaseModel):
    donation_url: str = Field(default="", max_length=300)
    top_donations: list[DonationEntry] = Field(default_factory=list, max_length=5)


class BrandingSettingsRead(BaseModel):
    light_logo_url: str
    dark_logo_url: str
    default_avatar_url: str
    browser_title: str
    browser_description: str
    browser_icon_url: str


class BrandingSettingsUpdate(BaseModel):
    browser_title: str = Field(default="", max_length=120)
    browser_description: str | None = Field(default=None, max_length=320)


class WeatherSettingsRead(BaseModel):
    clear_light_url: str = ""
    clear_dark_url: str = ""
    partly_cloudy_light_url: str = ""
    partly_cloudy_dark_url: str = ""
    overcast_light_url: str = ""
    overcast_dark_url: str = ""
    light_rain_light_url: str = ""
    light_rain_dark_url: str = ""
    heavy_rain_light_url: str = ""
    heavy_rain_dark_url: str = ""
    storm_light_url: str = ""
    storm_dark_url: str = ""


class SystemSettingsRead(BaseModel):
    requests_per_user_per_minute: int = Field(ge=1, le=10000)
    requests_per_ip_per_minute: int = Field(ge=1, le=10000)
    rating_change_coefficient: float = Field(gt=0, le=10)
    sr_per_race: float = Field(ge=0, le=100)
    show_setups_section: bool = True


class SystemSettingsUpdate(BaseModel):
    requests_per_user_per_minute: int = Field(ge=1, le=10000)
    requests_per_ip_per_minute: int | None = Field(default=None, ge=1, le=10000)
    rating_change_coefficient: float = Field(gt=0, le=10)
    sr_per_race: float = Field(ge=0, le=100)
    show_setups_section: bool = True


class RateLimitRead(BaseModel):
    id: str
    limit: str
    default: str
    route: str = ""


class RateLimitsUpdate(BaseModel):
    """Only the changed limits; one equal to its default drops the override."""

    limits: dict[str, str] = Field(max_length=500)


WinterPalette = Literal["blue", "red", "xmas"]


class SeasonSettingsRead(BaseModel):
    """Seasonal dress of the site (snow, garlands); purely visual."""

    winter_mode: bool = False
    # The colours the site wears in winter: the league's blue, Christmas red,
    # or New Year (red with pine green and snow white).
    winter_palette: WinterPalette = "blue"


class SeasonSettingsUpdate(BaseModel):
    """Either field alone; the other keeps its saved value."""

    winter_mode: bool | None = None
    winter_palette: WinterPalette | None = None


class LicenseTierRead(BaseModel):
    min_rating: int
    max_rating: int
    name: str
    color: str


class LicenseTierUpdate(BaseModel):
    name: str = Field(min_length=1, max_length=30)
    color: str = Field(pattern=r"^#[0-9A-Fa-f]{6}$")


class LicenseSettingsRead(BaseModel):
    tiers: list[LicenseTierRead]


class LicenseSettingsUpdate(BaseModel):
    tiers: list[LicenseTierUpdate] = Field(min_length=7, max_length=7)


class HallOfFameStatsRead(BaseModel):
    points: int = Field(ge=0)
    gold: int = Field(ge=0)
    silver: int = Field(ge=0)
    bronze: int = Field(ge=0)
    podiums: int = Field(ge=0)


class HallOfFamePilotRead(BaseModel):
    id: int
    login: str
    first_name: str
    last_name: str
    nickname: str
    pilot_number: int
    country: str | None
    sr: float = Field(ge=MIN_SR, le=MAX_SR)
    rating: int = Field(ge=int(MIN_RATING), le=int(MAX_RATING))
    rating_race_count: int = Field(ge=0)
    game_ratings: dict[str, GameRatingRead] = Field(default_factory=dict)
    exclude_from_rer: bool = False
    avatar_color: str
    avatar_url: str | None = None
    team_id: int | None = None
    team_name: str | None = None
    team_abbreviation: str | None = None
    points: int = Field(ge=0)
    gold: int = Field(ge=0)
    silver: int = Field(ge=0)
    bronze: int = Field(ge=0)
    podiums: int = Field(ge=0)
    stats_by_game: dict[str, HallOfFameStatsRead] = Field(default_factory=dict)
    pilot_roles: list[PilotRoleRead] = Field(default_factory=list)


class HallOfFameTeamRead(BaseModel):
    id: int
    name: str
    abbreviation: str
    description: str
    avatar_color: str
    avatar_url: str | None = None
    owner_id: int | None
    member_count: int = Field(ge=0)
    average_rating: int = Field(ge=0)
    ratings_by_game: dict[str, int] = Field(default_factory=dict)
    points: int = Field(ge=0)
    gold: int = Field(ge=0)
    silver: int = Field(ge=0)
    bronze: int = Field(ge=0)
    podiums: int = Field(ge=0)
    best_pilot: HallOfFamePilotRead | None = None
    stats_by_game: dict[str, HallOfFameStatsRead] = Field(default_factory=dict)
    best_pilots_by_game: dict[str, HallOfFamePilotRead] = Field(default_factory=dict)


class HallOfFameRead(BaseModel):
    pilots: list[HallOfFamePilotRead]
    teams: list[HallOfFameTeamRead]


class DashboardStats(BaseModel):
    pilots: int
    completed_races: int
    open_races: int
    staff: int


class NotificationRead(BaseModel):
    id: int
    kind: str
    params: dict = Field(default_factory=dict)
    read_at: UtcDateTime | None = None
    created_at: UtcDateTime
    # Crew invitations only: whether it can still be accepted or declined.
    actionable: bool | None = None

    model_config = {"from_attributes": True}


class NotificationDeleteRequest(BaseModel):
    ids: list[int] = Field(min_length=1, max_length=10_000)


class NotificationUnreadCount(BaseModel):
    unread: int


class CrewPilotRead(BaseModel):
    id: int
    login: str
    nickname: str
    first_name: str
    last_name: str
    pilot_number: int
    country: str | None = None
    avatar_color: str | None = None
    avatar_url: str | None = None
    team_id: int | None = None
    rating: int | None = None
    game_ratings: dict = Field(default_factory=dict)
    exclude_from_rer: bool = False
    pilot_roles: list[dict] = Field(default_factory=list)


class CrewMemberRead(BaseModel):
    id: int
    user_id: int
    status: CrewMemberStatus
    is_creator: bool
    invited_at: UtcDateTime | None = None
    responded_at: UtcDateTime | None = None
    user: CrewPilotRead | None = None


class CrewEventRead(BaseModel):
    kind: Literal["race", "championship"]
    id: int
    name: str
    game: str
    crew_max_pilots: int


class CrewRead(BaseModel):
    id: int
    race_id: int | None = None
    championship_id: int | None = None
    creator_id: int | None = None
    name: str
    display_name: str
    car_model: str | None = None
    livery: str | None = None
    race_number: int | None = None
    status: TeamApplicationStatus
    ever_approved: bool
    replacement_slots: int = 0
    rejection_reason: str | None = None
    submitted_at: UtcDateTime
    resolved_at: UtcDateTime | None = None
    created_at: UtcDateTime
    updated_at: UtcDateTime
    members: list[CrewMemberRead] = Field(default_factory=list)
    history: list[dict] | None = None
    event: CrewEventRead | None = None


class CrewInvitationRead(BaseModel):
    member_id: int
    crew: CrewRead
    invited_by: CrewPilotRead | None = None


class CrewListRead(BaseModel):
    event: CrewEventRead
    registration_open: bool
    changes_open: bool
    crews: list[CrewRead] = Field(default_factory=list)
    my_crew_id: int | None = None
    my_invitations: list[CrewInvitationRead] = Field(default_factory=list)


class CrewCreate(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    car_model: str = Field(min_length=1, max_length=80)
    livery: Livery = None
    race_number: int = Field(ge=1, le=999)
    invite_user_ids: list[int] = Field(default_factory=list, max_length=CREW_MAX_PILOTS_LIMIT)

    @field_validator("invite_user_ids")
    @classmethod
    def unique_invites(cls, value: list[int]):
        if len(value) != len(set(value)):
            raise ValueError("Choose different pilots")
        return value


class CrewManualCreate(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    car_model: str = Field(min_length=1, max_length=80)
    race_number: int = Field(ge=1, le=999)
    creator_id: int = Field(ge=1)
    member_user_ids: list[int] = Field(default_factory=list, max_length=CREW_MAX_PILOTS_LIMIT)

    @field_validator("member_user_ids")
    @classmethod
    def unique_members(cls, value: list[int]):
        if len(value) != len(set(value)):
            raise ValueError("Choose different pilots")
        return value


class CrewUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    car_model: str | None = Field(default=None, min_length=1, max_length=80)
    livery: Livery = None
    race_number: int | None = Field(default=None, ge=1, le=999)


class CrewPilotRequest(BaseModel):
    user_id: int = Field(ge=1)


class CrewRejectRequest(BaseModel):
    reason: str = Field(max_length=500)

    @field_validator("reason")
    @classmethod
    def reason_required(cls, value: str):
        reason = value.strip()
        if len(reason) < 3:
            raise ValueError("Give the reason for the rejection")
        return reason


class CrewResultDriver(BaseModel):
    user_id: int = Field(ge=1)
    laps: int = Field(default=0, ge=0, le=MAX_RESULT_LAPS)
    best_lap_ms: int | None = Field(default=None, ge=0)


class ManualCrewResultRow(BaseModel):
    crew_id: int = Field(ge=1)
    finish_ms: int | None = Field(default=None, ge=0)
    lap_count: int = Field(default=0, ge=0, le=MAX_RESULT_LAPS)
    best_lap_ms: int | None = Field(default=None, ge=0)
    qualification_best_lap_ms: int | None = Field(default=None, ge=0)
    drivers: list[CrewResultDriver] = Field(min_length=1, max_length=CREW_MAX_PILOTS_LIMIT)

    @field_validator("drivers")
    @classmethod
    def unique_drivers(cls, value: list[CrewResultDriver]):
        ids = [item.user_id for item in value]
        if len(ids) != len(set(ids)):
            raise ValueError("A pilot is listed twice in one crew")
        return value


class ManualCrewResultsUpload(BaseModel):
    rows: list[ManualCrewResultRow] = Field(min_length=1)


class AcsmResultsUpload(BaseModel):
    qualification_results: dict | None = None
    race_results: dict
