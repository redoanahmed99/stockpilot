"""Database layer.

`Database` is the application's Singleton: exactly one engine (and one session
factory) is created for the whole process. Repositories and services receive a
`Session` from this factory; they never build connections themselves.
"""

from __future__ import annotations

import threading
from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import StaticPool

from . import config


class Base(DeclarativeBase):
    """Declarative base for every ORM model."""


class Database:
    """Process-wide database singleton (Creational -> Singleton pattern)."""

    _instance: Database | None = None
    _lock = threading.Lock()

    def __init__(self, url: str) -> None:
        options: dict = {}
        if url.startswith("sqlite"):
            options["connect_args"] = {"check_same_thread": False}
            if url in ("sqlite://", "sqlite:///:memory:"):
                options["poolclass"] = StaticPool
        self.url = url
        self.engine = create_engine(url, future=True, **options)
        self.SessionLocal = sessionmaker(
            bind=self.engine,
            autoflush=False,
            autocommit=False,
            expire_on_commit=False,
        )

    @classmethod
    def instance(cls) -> Database:
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = cls(config.DATABASE_URL)
        return cls._instance

    @classmethod
    def configure(cls, url: str) -> Database:
        """Replace the singleton (used by the test suite and seed scripts)."""
        with cls._lock:
            cls._instance = cls(url)
        return cls._instance

    @classmethod
    def reset(cls) -> None:
        with cls._lock:
            if cls._instance is not None:
                cls._instance.engine.dispose()
            cls._instance = None

    def create_all(self) -> None:
        from . import models  # noqa: F401  (register mappers before create_all)

        Base.metadata.create_all(self.engine)

    def drop_all(self) -> None:
        from . import models  # noqa: F401

        Base.metadata.drop_all(self.engine)

    def session(self) -> Session:
        return self.SessionLocal()


def get_db() -> Iterator[Session]:
    """FastAPI dependency that yields a request-scoped session."""
    db = Database.instance().session()
    try:
        yield db
    finally:
        db.close()
