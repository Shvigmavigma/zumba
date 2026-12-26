from datetime import datetime, time, timezone
from enum import StrEnum

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Table,
    Time,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import Enum as SQLEnum

from app.db import Base


DEFAULT_SR = 5.0
MIN_SR = 0.0
MAX_SR = 30.0
DEFAULT_RATING = 1000.0
MIN_RATING = 10.0
MAX_RATING = 10000.0
RACE_GAMES = ("ACC", "AC", "iRacing", "LMU")
DEFAULT_USER_GAMES = list(RACE_GAMES)
DEFAULT_GAME_RATINGS_SQL = "jsonb_build_object('ACC', jsonb_build_object('rating', 1000, 'race_count', 0), 'AC', jsonb_build_object('rating', 1000, 'race_count', 0), 'iRacing', jsonb_build_object('rating', 1000, 'race_count', 0), 'LMU', jsonb_build_object('rating', 1000, 'race_count', 0))"
DEFAULT_WEATHER_CHANCES_SQL = "jsonb_build_object('clear', 100, 'partly_cloudy', 0, 'overcast', 0, 'light_rain', 0, 'heavy_rain', 0, 'storm', 0)"


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def default_game_ratings() -> dict[str, dict[str, int]]:
    return {game: {"rating": int(DEFAULT_RATING), "race_count": 0} for game in RACE_GAMES}


def enum_column(enum_type: type[StrEnum], length: int = 30, **kwargs):
    return mapped_column(
        SQLEnum(
            enum_type,
            values_callable=lambda enum: [item.value for item in enum],
            native_enum=False,
            length=length,
        ),
        **kwargs,
    )


class Role(StrEnum):
    admin = "admin"
    moder = "moder"
    marshall = "marshall"
    smm = "smm"
    pilot = "pilot"


class PilotRoleDisplayMode(StrEnum):
    text = "text"
    text_image = "text_image"
    image = "image"


class MedalCode(StrEnum):
    """The medals an administrator can award; each one's artwork lives in the
    frontend (src/medals). Stored as text, so adding one needs no migration."""

    f4_s2_champion = "f4_s2_champion"
    nascar_champion = "nascar_champion"
    acc_s1_champion = "acc_s1_champion"
    acc_s2_champion = "acc_s2_champion"
    spa_4h_2026_winner = "spa_4h_2026_winner"
    le_mans_2_4h_winner = "le_mans_2_4h_winner"


class UserStatus(StrEnum):
    active = "active"
    banned = "banned"
    timeout = "timeout"
    unapproved = "unapproved"
    rejected = "rejected"


class RaceStatus(StrEnum):
    not_started = "not_started"
    registration_open = "registration_open"
    ongoing = "ongoing"
    finished = "finished"


class PenaltyType(StrEnum):
    time = "time"
    sr = "sr"
    combined = "combined"
    dq = "dq"


class PenaltyStatus(StrEnum):
    active = "active"
    appealed = "appealed"
    canceled = "canceled"


class AppealStatus(StrEnum):
    pending = "pending"
    approved = "approved"
    rejected = "rejected"


class TeamApplicationStatus(StrEnum):
    pending = "pending"
    approved = "approved"
    rejected = "rejected"


class CrewMemberStatus(StrEnum):
    """A seat in a crew. ``queued`` invitations wait for the crew's first
    approval; ``invited`` ones were sent and wait for the pilot's answer."""

    queued = "queued"
    invited = "invited"
    accepted = "accepted"
    declined = "declined"
    canceled = "canceled"


class ChampionshipScoringSystem(StrEnum):
    fia = "fia"
    endurance = "endurance"
    linear = "linear"


class BannerPosition(StrEnum):
    top = "top"
    bottom = "bottom"
    left = "left"
    right = "right"


pilot_role_assignments = Table(
    "pilot_role_assignments",
    Base.metadata,
    Column("user_id", ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
    Column("role_id", ForeignKey("pilot_role_badges.id", ondelete="CASCADE"), primary_key=True),
)


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(f"sr >= {MIN_SR} AND sr <= {MAX_SR}", name="ck_users_sr_range"),
        CheckConstraint(f"rating >= {MIN_RATING} AND rating <= {MAX_RATING}", name="ck_users_rating_range"),
        CheckConstraint("rating_race_count >= 0", name="ck_users_rating_race_count"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    login: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    first_name: Mapped[str] = mapped_column(String(50))
    last_name: Mapped[str] = mapped_column(String(50))
    nickname: Mapped[str] = mapped_column(String(80), index=True)
    pilot_number: Mapped[int] = mapped_column(Integer, index=True)
    country: Mapped[str | None] = mapped_column(String(50), index=True)
    sr: Mapped[float] = mapped_column(Numeric(3, 1), default=DEFAULT_SR, server_default=str(DEFAULT_SR))
    rating: Mapped[float] = mapped_column(Numeric(8, 2), default=DEFAULT_RATING, server_default=str(DEFAULT_RATING), index=True)
    rating_race_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    game_ratings: Mapped[dict] = mapped_column(JSONB, default=default_game_ratings, server_default=text(DEFAULT_GAME_RATINGS_SQL))
    # Undated RER adjustments made before manual_adjustments existed. Read only.
    rating_adjustments: Mapped[dict] = mapped_column(JSONB, default=dict, server_default=text("'{}'::jsonb"))
    # Ratings changed by hand: [{"at": ISO time, "target": game code or "SR", "delta": number}].
    manual_adjustments: Mapped[list] = mapped_column(JSONB, default=list, server_default=text("'[]'::jsonb"))
    discord: Mapped[str | None] = mapped_column(String(100))
    steam_id: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    # The confirmed iRacing Customer ID; a requested one waits in pending_profile_changes.
    iracing_id: Mapped[str | None] = mapped_column(String(20), unique=True, index=True)
    role: Mapped[Role] = enum_column(Role)
    status: Mapped[UserStatus] = enum_column(UserStatus)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)
    ban_end: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    timeout_start: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    timeout_end: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    avatar_color: Mapped[str] = mapped_column(String(7), default="#2563eb")
    avatar_url: Mapped[str | None] = mapped_column(String(255))
    show_pilot_roles: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true", nullable=False)
    # The look the pilot chose for their card (see app/pilot_roles.py).
    card_look: Mapped[str | None] = mapped_column(String(20))
    exclude_from_rer: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false", nullable=False)
    avatar_upload_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    avatar_upload_window_start: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    device_fingerprint: Mapped[str | None] = mapped_column(String(64), index=True)
    device_label: Mapped[str | None] = mapped_column(String(120))
    ip_fingerprint: Mapped[str | None] = mapped_column(String(64), index=True)
    games: Mapped[list[str]] = mapped_column(JSONB, default=lambda: list(DEFAULT_USER_GAMES), server_default=text("""'["ACC", "AC", "iRacing", "LMU"]'::jsonb"""))
    favorite_car: Mapped[str | None] = mapped_column(String(80), index=True)
    team_id: Mapped[int | None] = mapped_column(
        ForeignKey("teams.id", ondelete="SET NULL", use_alter=True, name="fk_users_team_id"),
        index=True,
    )
    # Store an empty moderation state as SQL NULL rather than JSON ``null``.
    # JSONB's default serializer otherwise turns Python None into a JSON value,
    # which still matches ``IS NOT NULL`` filters.
    pending_profile_changes: Mapped[dict | None] = mapped_column(JSONB(none_as_null=True))
    last_rejection: Mapped[dict | None] = mapped_column(JSONB(none_as_null=True))
    data_processing_consent_version: Mapped[str | None] = mapped_column(String(32))
    data_processing_consent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    terms_version: Mapped[str | None] = mapped_column(String(32))
    terms_accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    created_races: Mapped[list["Race"]] = relationship(back_populates="creator", foreign_keys="Race.creator_id")
    team: Mapped["Team | None"] = relationship(back_populates="members", foreign_keys=[team_id])
    owned_teams: Mapped[list["Team"]] = relationship(back_populates="owner", foreign_keys="Team.owner_id")
    pilot_roles: Mapped[list["PilotRoleBadge"]] = relationship(
        secondary=pilot_role_assignments,
        back_populates="pilots",
        lazy="selectin",
    )
    medals: Mapped[list["PilotMedal"]] = relationship(
        back_populates="user",
        foreign_keys="PilotMedal.user_id",
        lazy="selectin",
        order_by="PilotMedal.awarded_at",
        cascade="all, delete-orphan",
    )


class PilotRoleBadge(Base):
    """A small public badge that can be attached to one or more pilots."""

    __tablename__ = "pilot_role_badges"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    image_url: Mapped[str | None] = mapped_column(String(255))
    display_mode: Mapped[PilotRoleDisplayMode] = enum_column(PilotRoleDisplayMode, length=20, default=PilotRoleDisplayMode.text, server_default=PilotRoleDisplayMode.text.value)
    border_color: Mapped[str] = mapped_column(String(7), default="#2563eb", server_default="#2563eb")
    # The simulator a title was won in; empty = the site's default for that title (frontend pilotTitle.js).
    game: Mapped[str | None] = mapped_column(String(20))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)

    pilots: Mapped[list[User]] = relationship(
        secondary=pilot_role_assignments,
        back_populates="pilot_roles",
        lazy="selectin",
    )


class PilotMedal(Base):
    """A medal an administrator awarded to a pilot (one of each kind per pilot)."""

    __tablename__ = "pilot_medals"
    __table_args__ = (UniqueConstraint("user_id", "medal", name="uq_pilot_medals_user_medal"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    medal: Mapped[MedalCode] = enum_column(MedalCode, length=40)
    awarded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    awarded_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))

    user: Mapped[User] = relationship(back_populates="medals", foreign_keys=[user_id])


class SteamBlacklistEntry(Base):
    __tablename__ = "steam_blacklist_entries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    steam_id: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    reason: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)


class ModerationHistory(Base):
    __tablename__ = "moderation_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    request_type: Mapped[str] = mapped_column(String(30), index=True)
    resolution: Mapped[str] = mapped_column(String(30), index=True)
    login: Mapped[str] = mapped_column(String(50))
    first_name: Mapped[str] = mapped_column(String(50))
    last_name: Mapped[str] = mapped_column(String(50))
    nickname: Mapped[str] = mapped_column(String(80))
    pilot_number: Mapped[int] = mapped_column(Integer)
    steam_id: Mapped[str] = mapped_column(String(50), index=True)
    device_fingerprint: Mapped[str | None] = mapped_column(String(64), index=True)
    device_label: Mapped[str | None] = mapped_column(String(120))
    ip_fingerprint: Mapped[str | None] = mapped_column(String(64), index=True)
    pending_profile_changes: Mapped[dict | None] = mapped_column(JSONB(none_as_null=True))
    rejection_reason: Mapped[str | None] = mapped_column(Text)
    request_snapshot: Mapped[dict | None] = mapped_column(JSONB(none_as_null=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    resolved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    resolved_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)


class UserConsent(Base):
    """An immutable consent trail, with withdrawal recorded on the row."""

    __tablename__ = "user_consents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(40), index=True)
    document_version: Mapped[str] = mapped_column(String(32))
    consented_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    withdrawn_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Team(Base):
    __tablename__ = "teams"
    __table_args__ = (
        CheckConstraint("abbreviation ~ '^[A-Z]{3}$'", name="ck_teams_abbreviation_format"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    abbreviation: Mapped[str] = mapped_column(String(3), unique=True, index=True)
    description: Mapped[str] = mapped_column(Text, default="")
    avatar_color: Mapped[str] = mapped_column(String(7), default="#dc2626")
    avatar_url: Mapped[str | None] = mapped_column(String(255))
    avatar_upload_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    avatar_upload_window_start: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # A team that stood at the origins of BMRL: its card wears an aura in the
    # team colour and a LEGACY mark. Administrators set it.
    is_legacy: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false", nullable=False)
    owner_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL", use_alter=True, name="fk_teams_owner_id"),
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)

    owner: Mapped[User | None] = relationship(back_populates="owned_teams", foreign_keys=[owner_id])
    members: Mapped[list[User]] = relationship(back_populates="team", foreign_keys="User.team_id")
    applications: Mapped[list["TeamApplication"]] = relationship(back_populates="team", cascade="all, delete-orphan")
    livery_images: Mapped[list["TeamLiveryImage"]] = relationship(back_populates="team", cascade="all, delete-orphan")
    livery_archive: Mapped["TeamLiveryArchive | None"] = relationship(
        back_populates="team",
        uselist=False,
        cascade="all, delete-orphan",
        single_parent=True,
    )


class TeamLiveryImage(Base):
    __tablename__ = "team_livery_images"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    team_id: Mapped[int] = mapped_column(ForeignKey("teams.id", ondelete="CASCADE"), index=True)
    image_url: Mapped[str] = mapped_column(String(255))
    original_filename: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    team: Mapped[Team] = relationship(back_populates="livery_images")


class TeamLiveryArchive(Base):
    __tablename__ = "team_livery_archives"
    __table_args__ = (UniqueConstraint("team_id", name="uq_team_livery_archives_team"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    team_id: Mapped[int] = mapped_column(ForeignKey("teams.id", ondelete="CASCADE"), index=True)
    archive_filename: Mapped[str] = mapped_column(String(255))
    size_bytes: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    team: Mapped[Team] = relationship(back_populates="livery_archive")


class UserLivery(Base):
    __tablename__ = "user_liveries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, index=True)
    package_id: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    custom_skin_name: Mapped[str] = mapped_column(String(160))
    cars_archive_size: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    liveries_archive_size: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    images: Mapped[list["UserLiveryImage"]] = relationship(
        back_populates="livery",
        cascade="all, delete-orphan",
        lazy="selectin",
    )


class UserLiveryImage(Base):
    __tablename__ = "user_livery_images"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    livery_id: Mapped[int] = mapped_column(ForeignKey("user_liveries.id", ondelete="CASCADE"), index=True)
    image_url: Mapped[str] = mapped_column(String(512))
    original_filename: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    livery: Mapped[UserLivery] = relationship(back_populates="images")


class TeamCreationRequest(Base):
    __tablename__ = "team_creation_requests"
    __table_args__ = (
        CheckConstraint("abbreviation ~ '^[A-Z]{3}$'", name="ck_team_creation_requests_abbreviation_format"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    requester_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(80))
    abbreviation: Mapped[str] = mapped_column(String(3))
    description: Mapped[str] = mapped_column(Text, default="")
    avatar_color: Mapped[str] = mapped_column(String(7), default="#dc2626")
    status: Mapped[TeamApplicationStatus] = enum_column(TeamApplicationStatus)
    team_id: Mapped[int | None] = mapped_column(ForeignKey("teams.id", ondelete="SET NULL"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    resolved_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)

    requester: Mapped[User] = relationship(foreign_keys=[requester_id])
    resolver: Mapped[User | None] = relationship(foreign_keys=[resolved_by])
    team: Mapped[Team | None] = relationship()


class TeamApplication(Base):
    __tablename__ = "team_applications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    team_id: Mapped[int] = mapped_column(ForeignKey("teams.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    status: Mapped[TeamApplicationStatus] = enum_column(TeamApplicationStatus)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    resolved_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)

    team: Mapped[Team] = relationship(back_populates="applications")
    user: Mapped[User] = relationship(foreign_keys=[user_id])
    resolver: Mapped[User | None] = relationship(foreign_keys=[resolved_by])


class Championship(Base):
    __tablename__ = "championships"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120), index=True)
    description: Mapped[str] = mapped_column(Text, default="")
    classes: Mapped[list[str]] = mapped_column(JSONB, default=list, server_default=text("'[]'::jsonb"))
    registration_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    registration_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    championship_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    championship_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    video_url: Mapped[str | None] = mapped_column(String(255))
    game: Mapped[str] = mapped_column(String(20), default="ACC", server_default="ACC")
    car_change_allowed: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    default_car: Mapped[str | None] = mapped_column(String(80))
    scoring_system: Mapped[ChampionshipScoringSystem] = enum_column(
        ChampionshipScoringSystem,
        length=20,
        default=ChampionshipScoringSystem.fia,
        server_default=ChampionshipScoringSystem.fia.value,
    )
    pole_bonus_enabled: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    is_team_event: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    # Crew format: pilots from any team share one car; crew_max_pilots is the crew size limit.
    is_crew_event: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    crew_max_pilots: Mapped[int | None] = mapped_column(Integer)
    is_published: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false", index=True)
    creator_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)

    creator: Mapped[User] = relationship(foreign_keys=[creator_id])
    stages: Mapped[list["Race"]] = relationship(back_populates="championship")
    registrations: Mapped[list["ChampionshipRegistration"]] = relationship(back_populates="championship", cascade="all, delete-orphan")


class ChampionshipRegistration(Base):
    __tablename__ = "championship_registrations"
    __table_args__ = (
        UniqueConstraint("championship_id", "user_id", name="uq_championship_registration_user"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    championship_id: Mapped[int] = mapped_column(ForeignKey("championships.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    status: Mapped[TeamApplicationStatus] = enum_column(TeamApplicationStatus)
    car_model: Mapped[str | None] = mapped_column(String(80))
    # Assetto Corsa: the skin folder the pilot named, for SKIN of entry_list.ini.
    livery: Mapped[str | None] = mapped_column(String(160))
    pilot_number: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    resolved_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)

    championship: Mapped[Championship] = relationship(back_populates="registrations")
    user: Mapped[User] = relationship(foreign_keys=[user_id])
    resolver: Mapped[User | None] = relationship(foreign_keys=[resolved_by])


class Race(Base):
    __tablename__ = "races"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100), index=True)
    description: Mapped[str] = mapped_column(Text)
    server_link: Mapped[str] = mapped_column(String(255))
    lmu_results_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    registration_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, default=utc_now, server_default=text("CURRENT_TIMESTAMP"))
    datetime_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    datetime_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    practice_start_time: Mapped[time | None] = mapped_column(Time)
    practice_end_time: Mapped[time | None] = mapped_column(Time)
    qualification_start_time: Mapped[time | None] = mapped_column(Time)
    qualification_end_time: Mapped[time | None] = mapped_column(Time)
    race_session_start_time: Mapped[time | None] = mapped_column(Time)
    race_session_end_time: Mapped[time | None] = mapped_column(Time)
    briefing_start_time: Mapped[time | None] = mapped_column(Time)
    briefing_end_time: Mapped[time | None] = mapped_column(Time)
    required_pit_stops: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    max_pilots: Mapped[int] = mapped_column(Integer)
    car_class: Mapped[str] = mapped_column("class", String(50), index=True)
    track: Mapped[str] = mapped_column(String(100), index=True)
    track_id: Mapped[str | None] = mapped_column(String(80), index=True)
    mods_pack: Mapped[list[str]] = mapped_column(JSONB, default=list)
    allowed_cars: Mapped[list[str]] = mapped_column(JSONB, default=list)
    # A multiclass race: [{"name", "cars"}], two or more; empty in the other races.
    car_classes: Mapped[list[dict]] = mapped_column(JSONB, default=list, server_default=text("'[]'::jsonb"))
    weather_chances: Mapped[dict] = mapped_column(JSONB, default=dict, server_default=text(DEFAULT_WEATHER_CHANCES_SQL))
    track_temperature: Mapped[float | None] = mapped_column(Numeric(5, 1))
    status: Mapped[RaceStatus] = enum_column(RaceStatus)
    is_passed: Mapped[bool] = mapped_column(Boolean, default=False)
    results: Mapped[dict | list | None] = mapped_column(JSONB)
    rating_applied: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    video_url: Mapped[str | None] = mapped_column(String(255))
    video_filename: Mapped[str | None] = mapped_column(String(255))
    video_uploaded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    fan_vote_options: Mapped[list[int]] = mapped_column(JSONB, default=list, server_default=text("'[]'::jsonb"))
    fan_vote_started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    game: Mapped[str] = mapped_column(String(20), default="ACC", server_default="ACC")
    has_qualification: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    scoring_system: Mapped[ChampionshipScoringSystem] = enum_column(
        ChampionshipScoringSystem,
        length=20,
        default=ChampionshipScoringSystem.fia,
        server_default=ChampionshipScoringSystem.fia.value,
    )
    pole_bonus_enabled: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    is_team_event: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    is_crew_event: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    crew_max_pilots: Mapped[int | None] = mapped_column(Integer)
    championship_id: Mapped[int | None] = mapped_column(ForeignKey("championships.id", ondelete="CASCADE"), index=True)
    championship_round: Mapped[int | None] = mapped_column(Integer)
    creator_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), index=True)
    is_official: Mapped[bool] = mapped_column(Boolean, default=False)
    registered_pilots: Mapped[list[dict]] = mapped_column(JSONB, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)

    creator: Mapped[User] = relationship(back_populates="created_races", foreign_keys=[creator_id])
    championship: Mapped[Championship | None] = relationship(back_populates="stages")
    registrations: Mapped[list["RaceRegistration"]] = relationship(back_populates="race", cascade="all, delete-orphan")
    penalties: Mapped[list["Penalty"]] = relationship(back_populates="race", cascade="all, delete-orphan")
    appeals: Mapped[list["Appeal"]] = relationship(back_populates="race", cascade="all, delete-orphan")
    fan_votes: Mapped[list["RaceFanVote"]] = relationship(back_populates="race", cascade="all, delete-orphan")
    team_registrations: Mapped[list["TeamRaceRegistration"]] = relationship(back_populates="race", cascade="all, delete-orphan")


class TeamRaceRegistration(Base):
    __tablename__ = "team_race_registrations"
    __table_args__ = (
        UniqueConstraint("race_id", "team_id", name="uq_team_race_registration_race_team"),
        UniqueConstraint("race_id", "race_number", name="uq_team_race_registration_race_number"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    race_id: Mapped[int] = mapped_column(ForeignKey("races.id", ondelete="CASCADE"), index=True)
    team_id: Mapped[int] = mapped_column(ForeignKey("teams.id", ondelete="CASCADE"), index=True)
    car_model: Mapped[str] = mapped_column(String(80))
    # Assetto Corsa: the skin folder the pilot named, for SKIN of entry_list.ini.
    livery: Mapped[str | None] = mapped_column(String(160))
    race_number: Mapped[int] = mapped_column(Integer)
    drivers: Mapped[list[dict]] = mapped_column(JSONB, default=list, server_default=text("'[]'::jsonb"))
    registered_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    registered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)

    race: Mapped[Race] = relationship(back_populates="team_registrations")
    team: Mapped[Team] = relationship()
    registrar: Mapped[User | None] = relationship(foreign_keys=[registered_by])

    @property
    def team_name(self) -> str | None:
        return self.team.name if self.team else None

    @property
    def team_abbreviation(self) -> str | None:
        return self.team.abbreviation if self.team else None

    @property
    def team_avatar_color(self) -> str | None:
        return self.team.avatar_color if self.team else None

    @property
    def team_avatar_url(self) -> str | None:
        return self.team.avatar_url if self.team else None


class RaceRegistration(Base):
    __tablename__ = "race_registrations"
    __table_args__ = (
        UniqueConstraint("race_id", "user_id", name="uq_race_registration_race_user"),
        UniqueConstraint("race_id", "pilot_number", name="uq_race_registration_race_pilot_number"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    race_id: Mapped[int] = mapped_column(ForeignKey("races.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    car_model: Mapped[str] = mapped_column(String(80))
    # Assetto Corsa: the skin folder the pilot named, for SKIN of entry_list.ini.
    livery: Mapped[str | None] = mapped_column(String(160))
    pilot_number: Mapped[int] = mapped_column(Integer)
    registered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    race: Mapped[Race] = relationship(back_populates="registrations")
    user: Mapped[User] = relationship()


class Crew(Base):
    """A crew of pilots from any teams sharing one car.

    A crew belongs either to a standalone race or to a whole championship
    (then it starts in every stage). ``name`` is the name the creator typed;
    the "#N" suffix for duplicate names is computed when the crew is read.
    """

    __tablename__ = "crews"
    __table_args__ = (
        CheckConstraint("(race_id IS NULL) <> (championship_id IS NULL)", name="ck_crews_one_event"),
        CheckConstraint("replacement_slots >= 0", name="ck_crews_replacement_slots"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    race_id: Mapped[int | None] = mapped_column(ForeignKey("races.id", ondelete="CASCADE"), index=True)
    championship_id: Mapped[int | None] = mapped_column(ForeignKey("championships.id", ondelete="CASCADE"), index=True)
    creator_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    name: Mapped[str] = mapped_column(String(24))
    name_key: Mapped[str] = mapped_column(String(24), index=True)
    car_model: Mapped[str | None] = mapped_column(String(80))
    # Assetto Corsa: the skin folder the pilot named, for SKIN of entry_list.ini.
    livery: Mapped[str | None] = mapped_column(String(160))
    race_number: Mapped[int | None] = mapped_column(Integer)
    status: Mapped[TeamApplicationStatus] = enum_column(TeamApplicationStatus)
    ever_approved: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false", nullable=False)
    # Seats freed by declined invitations: inviting into one skips moderation.
    replacement_slots: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    rejection_reason: Mapped[str | None] = mapped_column(Text)
    # Changes of the crew for the race direction: who changed what and when.
    history: Mapped[list[dict]] = mapped_column(JSONB, default=list, server_default=text("'[]'::jsonb"))
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    resolved_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)

    members: Mapped[list["CrewMember"]] = relationship(
        back_populates="crew",
        cascade="all, delete-orphan",
        order_by="CrewMember.id",
        lazy="selectin",
    )


class CrewMember(Base):
    __tablename__ = "crew_members"
    __table_args__ = (UniqueConstraint("crew_id", "user_id", name="uq_crew_members_crew_user"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    crew_id: Mapped[int] = mapped_column(ForeignKey("crews.id", ondelete="CASCADE"), index=True)
    # Copied from the crew so that one pilot can hold one accepted seat per event.
    race_id: Mapped[int | None] = mapped_column(ForeignKey("races.id", ondelete="CASCADE"), index=True)
    championship_id: Mapped[int | None] = mapped_column(ForeignKey("championships.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    status: Mapped[CrewMemberStatus] = enum_column(CrewMemberStatus, length=20)
    is_creator: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false", nullable=False)
    invited_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    invited_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    responded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)

    crew: Mapped[Crew] = relationship(back_populates="members")
    user: Mapped[User] = relationship(foreign_keys=[user_id], lazy="selectin")


class Notification(Base):
    """A message on the site for one pilot. The text is built by the frontend
    from ``kind`` and ``params``, so it follows the reader's language."""

    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(40))
    params: Mapped[dict] = mapped_column(JSONB, default=dict, server_default=text("'{}'::jsonb"))
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class RaceFanVote(Base):
    __tablename__ = "race_fan_votes"
    __table_args__ = (UniqueConstraint("race_id", "user_id", name="uq_race_fan_vote_race_user"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    race_id: Mapped[int] = mapped_column(ForeignKey("races.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    target_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)

    race: Mapped[Race] = relationship(back_populates="fan_votes")
    user: Mapped[User] = relationship(foreign_keys=[user_id])
    target: Mapped[User] = relationship(foreign_keys=[target_id])


class Penalty(Base):
    __tablename__ = "penalties"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    race_id: Mapped[int] = mapped_column(ForeignKey("races.id", ondelete="CASCADE"), index=True)
    issuer_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), index=True)
    target_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), index=True)
    penalty_type: Mapped[PenaltyType] = enum_column(PenaltyType, length=10)
    penalty_value: Mapped[float] = mapped_column(Numeric)
    time_penalty_ms: Mapped[float] = mapped_column(Numeric, default=0, server_default="0")
    sr_penalty_value: Mapped[float] = mapped_column(Numeric, default=0, server_default="0")
    status: Mapped[PenaltyStatus] = enum_column(PenaltyStatus)
    description: Mapped[str] = mapped_column(Text)
    is_applied: Mapped[bool] = mapped_column(Boolean, default=False)
    sr_applied_value: Mapped[float] = mapped_column(Numeric, default=0, server_default="0")

    race: Mapped[Race] = relationship(back_populates="penalties")
    issuer: Mapped[User] = relationship(foreign_keys=[issuer_id])
    target: Mapped[User] = relationship(foreign_keys=[target_id])
    appeals: Mapped[list["Appeal"]] = relationship(back_populates="penalty")


class Appeal(Base):
    __tablename__ = "appeals"
    __table_args__ = (UniqueConstraint("user_id", "penalty_id", name="uq_appeal_user_penalty"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    race_id: Mapped[int] = mapped_column(ForeignKey("races.id", ondelete="CASCADE"), index=True)
    penalty_id: Mapped[int] = mapped_column(ForeignKey("penalties.id", ondelete="CASCADE"), index=True)
    proof_link: Mapped[str] = mapped_column(String(255))
    description: Mapped[str] = mapped_column(Text)
    rejection_reason: Mapped[str | None] = mapped_column(Text)
    status: Mapped[AppealStatus] = enum_column(AppealStatus)
    moderator_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)

    user: Mapped[User] = relationship(foreign_keys=[user_id])
    moderator: Mapped[User | None] = relationship(foreign_keys=[moderator_id])
    race: Mapped[Race] = relationship(back_populates="appeals")
    penalty: Mapped[Penalty] = relationship(back_populates="appeals")


class Setup(Base):
    __tablename__ = "setups"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    race_id: Mapped[int | None] = mapped_column(ForeignKey("races.id", ondelete="SET NULL"), index=True)
    car_model: Mapped[str] = mapped_column(String(50), index=True)
    setup_data: Mapped[str] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    user: Mapped[User] = relationship()
    race: Mapped[Race | None] = relationship()


class Banner(Base):
    __tablename__ = "banners"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    position: Mapped[BannerPosition] = enum_column(BannerPosition, length=20)
    image_url: Mapped[str] = mapped_column(String(255))
    link_url: Mapped[str] = mapped_column(String(255), default="#")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)
    updated_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)

    editor: Mapped[User | None] = relationship()


class NewsItem(Base):
    __tablename__ = "news_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(120))
    body: Mapped[str] = mapped_column(Text)
    image_url: Mapped[str] = mapped_column(String(255))
    is_published: Mapped[bool] = mapped_column(Boolean, default=True)
    is_pinned: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)

    author: Mapped[User | None] = relationship()


class AppSetting(Base):
    __tablename__ = "app_settings"

    key: Mapped[str] = mapped_column(String(80), primary_key=True)
    value: Mapped[dict] = mapped_column(JSONB, default=dict)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)


class MediaCompetition(Base):
    """Staff-managed image voting or tournament persisted as one JSON document.

    Keeping the mutable bracket in JSONB makes the feature additive to the
    existing schema and lets a competition be exported/imported as one unit.
    """

    __tablename__ = "media_competitions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(160), index=True)
    kind: Mapped[str] = mapped_column(String(20), default="vote", server_default="vote", index=True)
    status: Mapped[str] = mapped_column(String(20), default="draft", server_default="draft", index=True)
    public_token: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    data: Mapped[dict] = mapped_column(JSONB, default=dict, server_default=text("'{}'::jsonb"))
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)

    creator: Mapped[User] = relationship(foreign_keys=[created_by])


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, index=True)
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    actor_role: Mapped[str | None] = mapped_column(String(20), index=True)
    method: Mapped[str] = mapped_column(String(10))
    path: Mapped[str] = mapped_column(String(255))
    status_code: Mapped[int] = mapped_column(Integer)
    action: Mapped[str] = mapped_column(String(140))
    details: Mapped[dict] = mapped_column(JSONB, default=dict, server_default=text("'{}'::jsonb"))

    actor: Mapped[User | None] = relationship()


Index("ix_users_role_status", User.role, User.status)
Index("ix_users_games_gin", User.games, postgresql_using="gin")
Index("ix_users_team_status", User.team_id, User.status)
Index("ix_teams_owner_created", Team.owner_id, Team.created_at)
Index("ix_team_creation_requests_status_created", TeamCreationRequest.status, TeamCreationRequest.created_at)
Index("ix_team_creation_requests_requester_status", TeamCreationRequest.requester_id, TeamCreationRequest.status)
Index(
    "uq_team_creation_request_pending_user",
    TeamCreationRequest.requester_id,
    unique=True,
    postgresql_where=text("status = 'pending'"),
)
Index(
    "uq_team_creation_request_pending_name",
    TeamCreationRequest.name,
    unique=True,
    postgresql_where=text("status = 'pending'"),
)
Index("ix_team_applications_team_status_created", TeamApplication.team_id, TeamApplication.status, TeamApplication.created_at)
Index("ix_team_applications_user_status", TeamApplication.user_id, TeamApplication.status)
Index("ix_audit_logs_created_id", AuditLog.created_at, AuditLog.id)
Index(
    "uq_team_application_pending_team_user",
    TeamApplication.team_id,
    TeamApplication.user_id,
    unique=True,
    postgresql_where=text("status = 'pending'"),
)
Index("ix_races_status_dates", Race.status, Race.datetime_start, Race.datetime_end)
Index("ix_races_game_status_dates", Race.game, Race.status, Race.datetime_start)
Index("ix_races_registered_pilots_gin", Race.registered_pilots, postgresql_using="gin")
Index("ix_races_mods_pack_gin", Race.mods_pack, postgresql_using="gin")
Index("ix_race_registrations_race_registered_at", RaceRegistration.race_id, RaceRegistration.registered_at)
Index("ix_race_registrations_user_registered_at", RaceRegistration.user_id, RaceRegistration.registered_at)
Index("ix_team_race_registrations_race_registered_at", TeamRaceRegistration.race_id, TeamRaceRegistration.registered_at)
Index("ix_team_race_registrations_team_registered_at", TeamRaceRegistration.team_id, TeamRaceRegistration.registered_at)
Index(
    "uq_championship_registration_pilot_number",
    ChampionshipRegistration.championship_id,
    ChampionshipRegistration.pilot_number,
    unique=True,
    postgresql_where=text("status <> 'rejected'"),
)
Index(
    "uq_crew_members_race_accepted_user",
    CrewMember.race_id,
    CrewMember.user_id,
    unique=True,
    postgresql_where=text("status = 'accepted' AND race_id IS NOT NULL"),
)
Index(
    "uq_crew_members_championship_accepted_user",
    CrewMember.championship_id,
    CrewMember.user_id,
    unique=True,
    postgresql_where=text("status = 'accepted' AND championship_id IS NOT NULL"),
)
Index("ix_crew_members_user_status", CrewMember.user_id, CrewMember.status)
Index(
    "uq_crews_race_number_race",
    Crew.race_id,
    Crew.race_number,
    unique=True,
    postgresql_where=text("race_id IS NOT NULL AND race_number IS NOT NULL"),
)
Index(
    "uq_crews_race_number_championship",
    Crew.championship_id,
    Crew.race_number,
    unique=True,
    postgresql_where=text("championship_id IS NOT NULL AND race_number IS NOT NULL"),
)
Index("ix_crews_status_submitted", Crew.status, Crew.submitted_at)
Index("ix_notifications_user_created", Notification.user_id, Notification.created_at)
Index("ix_notifications_user_unread", Notification.user_id, postgresql_where=text("read_at IS NULL"))
Index("ix_race_fan_votes_race_target", RaceFanVote.race_id, RaceFanVote.target_id)
Index("ix_race_fan_votes_user_created", RaceFanVote.user_id, RaceFanVote.created_at)
Index("ix_penalties_race_target_status", Penalty.race_id, Penalty.target_id, Penalty.status)
Index("ix_appeals_status_created", Appeal.status, Appeal.created_at)
Index("uq_banners_position", Banner.position, unique=True)
Index("ix_news_items_published_created", NewsItem.is_published, NewsItem.created_at)
