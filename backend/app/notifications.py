"""On-site notifications. The text is built by the frontend from ``kind`` and
``params`` (src/messages.js, ``notifications.kinds``), so it reads in the
viewer's language."""

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Notification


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
