"""Pytest setup: isolated SQLite DB and schema before importing the app."""

from __future__ import annotations

import asyncio
import os
import sys
import tempfile
from pathlib import Path

import pytest

_BACKEND_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_BACKEND_ROOT))
os.chdir(_BACKEND_ROOT)

_tmp_db = Path(tempfile.gettempdir()) / f"resumeforge_pytest_{os.getpid()}.db"
if _tmp_db.exists():
    _tmp_db.unlink()
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{_tmp_db.as_posix()}"


@pytest.fixture(scope="session", autouse=True)
def _create_schema() -> None:
    """Register models, create tables, run SQLite migrations."""
    import app.models  # noqa: F401 — register metadata

    from app.database import Base, engine
    from app.main import _migrate_sqlite_schema

    async def setup() -> None:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        await _migrate_sqlite_schema()

    asyncio.run(setup())


import pytest_asyncio
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


@pytest.fixture
def app_and_version(client: TestClient) -> tuple[str, str]:
    from tests.test_export_route import _seed_profile_bullet_app_version

    return _seed_profile_bullet_app_version(client)


@pytest.fixture
def test_application_id(app_and_version: tuple[str, str]) -> str:
    return app_and_version[0]


@pytest.fixture
def test_version_id(app_and_version: tuple[str, str]) -> str:
    return app_and_version[1]


@pytest_asyncio.fixture
async def db_session():
    from app.database import AsyncSessionLocal

    async with AsyncSessionLocal() as session:
        yield session
        await session.rollback()
