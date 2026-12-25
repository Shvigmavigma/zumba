from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_session
from app.deps import get_current_user
from app.models import Crew, CrewMember, CrewMemberStatus, Notification, TeamApplicationStatus, User
from app.notifications import NotificationKind
from app.routers.crews import crew_event
from app.rate_limit import limiter
from app.schemas import NotificationDeleteRequest, NotificationRead, NotificationUnreadCount


router = APIRouter()

NOTIFICATIONS_PAGE_LIMIT = 100


@router.get("", response_model=list[NotificationRead])
@limiter.limit("600/minute")
async def list_notifications(
    request: Request,
    offset: int = 0,
    limit: int = 30,
    unread_only: bool = False,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    stmt = select(Notification).where(Notification.user_id == user.id)
    if unread_only:
        stmt = stmt.where(Notification.read_at.is_(None))
    stmt = stmt.order_by(Notification.created_at.desc(), Notification.id.desc()).offset(max(0, offset)).limit(max(1, min(limit, NOTIFICATIONS_PAGE_LIMIT)))
    notifications = list((await session.scalars(stmt)).all())
    open_ids = await open_invitation_ids(session, user, notifications)
    result = []
    for notification in notifications:
        item = NotificationRead.model_validate(notification)
        if notification.kind == NotificationKind.crew_invitation:
            item.actionable = invitation_member_id(notification) in open_ids
        result.append(item)
    return result


def invitation_member_id(notification: Notification) -> int | None:
    value = (notification.params or {}).get("member_id")
    return value if isinstance(value, int) else None


async def open_invitation_ids(session: AsyncSession, user: User, notifications: list[Notification]) -> set[int]:
    """Member ids of the listed invitations the pilot can still answer: the
    seat is still an invitation to them, the crew is not rejected and its
    event still takes crew changes."""
    member_ids = {
        member_id
        for notification in notifications
        if notification.kind == NotificationKind.crew_invitation and (member_id := invitation_member_id(notification)) is not None
    }
    if not member_ids:
        return set()
    members = (
        await session.scalars(
            select(CrewMember).where(CrewMember.id.in_(member_ids), CrewMember.user_id == user.id, CrewMember.status == CrewMemberStatus.invited)
        )
    ).all()
    open_ids = set()
    for member in members:
        crew = await session.get(Crew, member.crew_id)
        if crew is None or crew.status == TeamApplicationStatus.rejected:
            continue
        if (await crew_event(session, crew)).changes_open:
            open_ids.add(member.id)
    return open_ids


@router.get("/unread-count", response_model=NotificationUnreadCount)
@limiter.limit("1200/minute")
async def unread_notification_count(
    request: Request,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    return await unread_count(session, user)


async def unread_count(session: AsyncSession, user: User) -> dict:
    count = await session.scalar(
        select(func.count()).select_from(Notification).where(Notification.user_id == user.id, Notification.read_at.is_(None))
    )
    return {"unread": int(count or 0)}


@router.delete("", response_model=NotificationUnreadCount)
@limiter.limit("120/minute")
async def delete_all_notifications(
    request: Request,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    await session.execute(delete(Notification).where(Notification.user_id == user.id))
    await session.commit()
    return await unread_count(session, user)


@router.post("/delete", response_model=NotificationUnreadCount)
@limiter.limit("120/minute")
async def delete_notifications(
    request: Request,
    payload: NotificationDeleteRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    await session.execute(delete(Notification).where(Notification.user_id == user.id, Notification.id.in_(payload.ids)))
    await session.commit()
    return await unread_count(session, user)


@router.post("/read-all", response_model=NotificationUnreadCount)
@limiter.limit("120/minute")
async def mark_all_notifications_read(
    request: Request,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    await session.execute(
        update(Notification)
        .where(Notification.user_id == user.id, Notification.read_at.is_(None))
        .values(read_at=datetime.now(timezone.utc))
    )
    await session.commit()
    return {"unread": 0}


@router.post("/{notification_id}/read", response_model=NotificationRead)
@limiter.limit("600/minute")
async def mark_notification_read(
    notification_id: int,
    request: Request,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    notification = await session.get(Notification, notification_id)
    # Someone else's notification is reported as missing, not as forbidden.
    if notification is None or notification.user_id != user.id:
        raise HTTPException(status_code=404, detail="Notification not found")
    if notification.read_at is None:
        notification.read_at = datetime.now(timezone.utc)
        await session.commit()
        await session.refresh(notification)
    return notification
