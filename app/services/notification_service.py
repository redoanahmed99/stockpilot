"""Notification read/clear logic."""

from __future__ import annotations

from sqlalchemy.orm import Session

from ..models import Notification
from ..patterns.repositories import NotificationRepository


class NotificationService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.notifications = NotificationRepository(db)

    def latest(self, limit: int = 10) -> list[Notification]:
        return self.notifications.latest(limit)

    def unread_count(self) -> int:
        return self.notifications.unread_count()

    def mark_all_read(self) -> None:
        self.notifications.mark_all_read()
        self.db.commit()
