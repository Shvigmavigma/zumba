"""iRacing Customer IDs: ``User.iracing_id`` holds a confirmed ID only, a
requested one waits in ``User.pending_profile_changes``."""

from collections.abc import Iterable

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.errors import CodedError
from app.models import Race, User


def pending_iracing_id(user: User) -> str | None:
    changes = user.pending_profile_changes
    return changes.get("iracing_id") if isinstance(changes, dict) else None


async def ensure_iracing_id_free(session: AsyncSession, iracing_id: str, user_id: int, include_pending: bool = True) -> None:
    # Until the commit nobody else may claim an ID: a requested one has no unique index of its own.
    await session.execute(select(func.pg_advisory_xact_lock(func.hashtext("bmrl:iracing_id"))))
    claims = [User.iracing_id == iracing_id]
    if include_pending:
        claims.append(User.pending_profile_changes["iracing_id"].astext == iracing_id)
    if await session.scalar(select(User.id).where(or_(*claims), User.id != user_id).limit(1)) is not None:
        raise CodedError(409, "iracing_id_taken", "iRacing Customer ID already belongs to another account", iracing_id=iracing_id)


def ensure_can_enter_race(race: Race | None, users: Iterable[User]) -> None:
    """Everybody in a standalone iRacing race needs a confirmed ID. Championships
    take no iRacing import yet, so they do not ask for one."""
    if race is None or race.game != "iRacing" or race.championship_id is not None:
        return
    without_id = [user for user in users if user.iracing_id is None]
    if not without_id:
        return
    pending = [user.id for user in without_id if pending_iracing_id(user)]
    missing = [user.id for user in without_id if user.id not in pending]
    code, detail = (
        ("iracing_id_required", "iRacing Customer ID is not linked")
        if missing
        else ("iracing_id_pending", "iRacing Customer ID is waiting for moderation")
    )
    raise CodedError(403, code, detail, missing_user_ids=missing, pending_user_ids=pending)
