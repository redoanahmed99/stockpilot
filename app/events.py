"""A tiny publish/subscribe event bus (Behavioral -> Observer pattern).

Business services never import listeners directly. They publish domain events;
whoever cares subscribes. This keeps sales/inventory logic decoupled from
notifications and reporting.
"""

from __future__ import annotations

import threading
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

# Event names
SALE_COMPLETED = "sale.completed"
STOCK_LOW = "stock.low"
STOCK_CHANGED = "stock.changed"
USER_LOGGED_IN = "user.logged_in"


@dataclass(frozen=True)
class Event:
    name: str
    payload: dict[str, Any] = field(default_factory=dict)
    occurred_at: datetime = field(default_factory=lambda: datetime.now(UTC))


Handler = Callable[[Event], None]


class EventBus:
    """Synchronous in-process event bus."""

    _instance: EventBus | None = None
    _instance_lock = threading.Lock()

    def __init__(self) -> None:
        self._subscribers: dict[str, list[Handler]] = defaultdict(list)

    @classmethod
    def instance(cls) -> EventBus:
        if cls._instance is None:
            with cls._instance_lock:
                if cls._instance is None:
                    cls._instance = cls()
        return cls._instance

    @classmethod
    def reset(cls) -> None:
        """Drop the singleton and all subscriptions (used by tests)."""
        with cls._instance_lock:
            cls._instance = None

    def subscribe(self, event_name: str, handler: Handler) -> None:
        if handler not in self._subscribers[event_name]:
            self._subscribers[event_name].append(handler)

    def unsubscribe(self, event_name: str, handler: Handler) -> None:
        if handler in self._subscribers[event_name]:
            self._subscribers[event_name].remove(handler)

    def publish(self, event: Event) -> None:
        for handler in list(self._subscribers.get(event.name, [])):
            handler(event)

    def emit(self, name: str, **payload: Any) -> Event:
        event = Event(name=name, payload=payload)
        self.publish(event)
        return event

    def subscriber_count(self, event_name: str) -> int:
        return len(self._subscribers.get(event_name, []))
