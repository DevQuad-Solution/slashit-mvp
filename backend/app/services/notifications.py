from typing import Iterable

from sqlalchemy.orm import Session

from app.models.entities import Notification
from app.models.enums import NotificationType


def notify_user(
    db: Session,
    *,
    user_id: int,
    title: str,
    message: str,
    notification_type: NotificationType = NotificationType.GENERAL,
) -> Notification:
    """Create an in-app notification. Structured so email/WhatsApp dispatchers can hook in later."""
    notif = Notification(
        user_id=user_id,
        title=title,
        message=message,
        notification_type=notification_type,
    )
    db.add(notif)
    return notif


def notify_users(
    db: Session,
    *,
    user_ids: Iterable[int],
    title: str,
    message: str,
    notification_type: NotificationType = NotificationType.GENERAL,
) -> None:
    seen: set[int] = set()
    for uid in user_ids:
        if uid in seen:
            continue
        seen.add(uid)
        notify_user(db, user_id=uid, title=title, message=message, notification_type=notification_type)
