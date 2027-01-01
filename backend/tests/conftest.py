"""Pytest fixtures for FacadeFlow backend tests.

Tests run against a SQLite in-memory database so no Postgres instance is
required. The FastAPI ``get_db`` dependency is overridden to use the test
session, and the schema is recreated for every test function.
"""

import os
from typing import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.db import Base, get_db
from app.main import app

TEST_DATABASE_URL = os.environ.get('FF_TEST_DATABASE_URL', 'sqlite:///:memory:')

connect_args = {'check_same_thread': False} if TEST_DATABASE_URL.startswith('sqlite') else {}
test_engine = create_engine(
    TEST_DATABASE_URL,
    connect_args=connect_args,
    poolclass=StaticPool if TEST_DATABASE_URL.startswith('sqlite') else None,
)
TestingSessionLocal = sessionmaker(bind=test_engine, autoflush=False, autocommit=False)


def _override_get_db() -> Generator[Session, None, None]:
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = _override_get_db


@pytest.fixture(autouse=True)
def _create_schema() -> Generator:
    Base.metadata.create_all(bind=test_engine)
    yield
    Base.metadata.drop_all(bind=test_engine)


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
