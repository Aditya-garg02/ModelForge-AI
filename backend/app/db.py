from pathlib import Path

from sqlalchemy import create_engine, event
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from .config import settings


class Base(DeclarativeBase):
    pass


def make_engine(raw_url: str, require_postgres_tls=False):
    if raw_url.startswith(("postgres://", "postgresql://")):
        raw_url = "postgresql+psycopg://" + raw_url.split("://", 1)[1]
    try:
        url = make_url(raw_url)
    except (ArgumentError, ValueError, TypeError):
        raise ValueError("MF_DATABASE_URL must be a valid database connection URL.") from None
    if require_postgres_tls and (url.get_backend_name() != "postgresql"
                                 or url.query.get("sslmode") not in ("require", "verify-ca", "verify-full")):
        raise ValueError("This profile needs PostgreSQL with TLS enabled through sslmode.")
    sqlite = url.get_backend_name() == "sqlite"
    if sqlite and url.database and url.database != ":memory:":
        Path(url.database).resolve().parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(
        url, pool_pre_ping=True, connect_args={"check_same_thread": False, "timeout": 15} if sqlite else {}
    )
    if sqlite:
        @event.listens_for(engine, "connect")
        def enable_constraints(connection, _record):
            connection.execute("PRAGMA foreign_keys=ON")
            connection.execute("PRAGMA journal_mode=WAL")

    return engine


engine = make_engine(settings().database_url, settings().require_postgres_tls)
SessionLocal = sessionmaker(engine, expire_on_commit=False)


def get_db():
    with SessionLocal() as db:
        yield db
