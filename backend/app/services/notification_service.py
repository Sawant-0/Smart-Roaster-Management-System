from typing import Optional
from sqlalchemy.orm import Session
from app.models.user import Notification


def create_notification(
    db: Session,
    category: str,
    title: str,
    message: str,
    user_id: Optional[int] = None,
    target_role: Optional[str] = None,
    entity_type: Optional[str] = None,
    entity_id: Optional[int] = None,
) -> Notification:
    notif = Notification(
        user_id=user_id,
        target_role=target_role,
        category=category,
        title=title,
        message=message,
        related_entity_type=entity_type,
        related_entity_id=entity_id,
        is_read=False,
    )
    db.add(notif)
    return notif
