"""On-site notifications. The text is built by the frontend from ``kind`` and
``params`` (src/messages.js, ``notifications.kinds``), so it reads in the
viewer's language."""

from datetime import timedelta

from sqlalchemy import and_, delete, or_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Notification, utc_now
from app.privacy import READ_NOTIFICATION_RETENTION_DAYS, UNREAD_NOTIFICATION_RETENTION_DAYS


class NotificationKind:
    crew_invitation = "crew_invitation"
    crew_invitation_accepted = "crew_invitation_accepted"
    crew_invitation_declined = "crew_invitation_declined"
    crew_approved = "crew_approved"
    crew_rejected = "crew_rejected"
    crew_member_added = "crew_member_added"
    crew_member_removed = "crew_member_removed"
    crew_deleted = "crew_deleted"


def notify(session: AsyncSession, user_id: int | None, kind: str, params: dict | None = None) -> Notification | None:
    """Queue a notification in the caller's transaction."""
    if user_id is None:
        return None
    notification = Notification(user_id=user_id, kind=kind, params=dict(params or {}))
    session.add(notification)
    return notification


async def purge_expired_notifications(session: AsyncSession) -> None:
    """Read ones expire counting from the reading, unread ones from their
    creation. An invitation still open stays on its event's page."""
    now = utc_now()
    await session.execute(
        delete(Notification).where(
            or_(
                Notification.read_at < now - timedelta(days=READ_NOTIFICATION_RETENTION_DAYS),
                and_(Notification.read_at.is_(None), Notification.created_at < now - timedelta(days=UNREAD_NOTIFICATION_RETENTION_DAYS)),
            )
        )
    )
