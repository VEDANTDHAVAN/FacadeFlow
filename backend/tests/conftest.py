"""Pytest fixtures for FacadeFlow backend tests.

By default tests run against a PostgreSQL test database (started via
``docker compose up db``). Set ``FF_TEST_DATABASE_URL`` to use a different
database, e.g. ``sqlite:///:memory:`` for an optional fast local mode.

The FastAPI ``get_db`` dependency is overridden to use the test session, and
the schema is recreated for every test function.
"""

import os
from typing import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool, NullPool

from app.core.db import Base, get_db
from app.core.config import settings
from app.main import app


<<<<<<< HEAD
def _default_postgres_test_url() -> str:
    configured = os.environ.get('DATABASE_URL') or settings.database_url
    url = make_url(configured)
    if url.get_backend_name() != 'postgresql':
        raise RuntimeError('Set FF_TEST_DATABASE_URL to PostgreSQL or SQLite for tests')
    host = 'localhost' if url.host in {'db', 'postgres'} else (url.host or 'localhost')
    database = url.database or 'facadeflow'
    if not database.endswith('_test'):
        database = f'{database}_test'
    return url.set(host=host, database=database).render_as_string(hide_password=False)


TEST_DATABASE_URL = os.environ.get('FF_TEST_DATABASE_URL') or _default_postgres_test_url()
IS_SQLITE = TEST_DATABASE_URL.startswith('sqlite')


def _ensure_postgres_database(url: str) -> None:
    """Create the test database on Postgres if it does not exist."""
    parsed_url = make_url(url)
    db_name = parsed_url.database
    admin_url = parsed_url.set(database='postgres').render_as_string(hide_password=False)
    admin = create_engine(admin_url, isolation_level='AUTOCOMMIT', poolclass=NullPool)
    with admin.connect() as conn:
        exists = conn.execute(
            text("SELECT 1 FROM pg_database WHERE datname = :name"),
            {'name': db_name},
        ).scalar()
        if not exists:
            quoted_name = admin.dialect.identifier_preparer.quote(db_name)
            conn.exec_driver_sql(f'CREATE DATABASE {quoted_name}')


def _build_test_engine(url: str):
    if IS_SQLITE:
        return create_engine(
            url,
            connect_args={'check_same_thread': False},
            poolclass=StaticPool,
        )
    return create_engine(url, poolclass=NullPool)


def _run_alembic_migration(operation: str) -> None:
    from alembic import command
    from alembic.config import Config
    from pathlib import Path

    cfg = Config(str(Path(__file__).resolve().parents[1] / 'alembic.ini'))
    cfg.set_main_option('script_location', str(Path(__file__).resolve().parents[1] / 'alembic'))
    cfg.set_main_option('sqlalchemy.url', TEST_DATABASE_URL)

    # env.py reads FF_DATABASE_URL before the Alembic config value.
    original_url = os.environ.get('FF_DATABASE_URL')
    os.environ['FF_DATABASE_URL'] = TEST_DATABASE_URL
    try:
        if operation == 'upgrade':
            command.upgrade(cfg, 'head')
        else:
            command.downgrade(cfg, 'base')
    finally:
        if original_url is None:
            os.environ.pop('FF_DATABASE_URL', None)
        else:
            os.environ['FF_DATABASE_URL'] = original_url


test_engine = _build_test_engine(TEST_DATABASE_URL)
TestingSessionLocal = sessionmaker(bind=test_engine, autoflush=False, autocommit=False)
=======
connect_args = {'check_same_thread': False} if TEST_DATABASE_URL.startswith('sqlite') else {}
test_engine = create_engine(
    TEST_DATABASE_URL,
    connect_args=connect_args,
    poolclass=StaticPool if TEST_DATABASE_URL.startswith('sqlite') else None,
)
TestingSessionLocal = sessionmaker(bind=test_engine, autoflush=False, autocommit=False, expire_on_commit=False)
>>>>>>> 97c5127 (feat: Stage 2 - order chain, traceability, allocations, revisions, deliveries)


def _override_get_db() -> Generator[Session, None, None]:
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = _override_get_db


@pytest.fixture(scope='session', autouse=True)
def _prepare_postgres_db() -> Generator:
    """Create the Postgres test database once per session (no-op for SQLite)."""
    if not IS_SQLITE:
        _ensure_postgres_database(TEST_DATABASE_URL)
    yield


@pytest.fixture(autouse=True)
def _create_schema() -> Generator:
    if IS_SQLITE:
        Base.metadata.create_all(bind=test_engine)
    else:
        _run_alembic_migration('upgrade')
    yield
    if IS_SQLITE:
        Base.metadata.drop_all(bind=test_engine)
    else:
        _run_alembic_migration('downgrade')


@pytest.fixture
def db() -> Generator[Session, None, None]:
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)
