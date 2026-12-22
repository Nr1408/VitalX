from __future__ import annotations

import os

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from sqlalchemy.pool import NullPool

from app.config import settings

connect_args = (
    {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}
)

if settings.serverless and not os.getenv("VITALX_DATABASE_URL"):
    raise RuntimeError("Serverless mode requires a persistent VITALX_DATABASE_URL.")

engine_options = {"poolclass": NullPool} if settings.serverless else {}
engine = create_engine(settings.database_url, connect_args=connect_args, future=True, **engine_options)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
