"""Shared test fixtures.

Strategy:
- Use an in-memory SQLite DB (via aiosqlite) for the platform's own metadata,
  so tests are fully isolated and need no Postgres.
- Override `get_db` and `get_current_user` so API tests don't touch real auth
  or the real DB.
- Provide a `FakeCoolifyClient` that records calls and returns canned responses,
  so provisioning tests don't hit the real Coolify instance.
"""
from __future__ import annotations

import asyncio
import base64
import uuid
from typing import Any, Dict, List, Optional, Tuple
from unittest.mock import AsyncMock, MagicMock

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.db.base import Base
from app.db.models import Project, Resource, ResourceStatus, ResourceType, User
from app.db.session import get_db
from app.main import app


# ---------------------------------------------------------------------------
# Settings overrides — point at test-only values so we never touch real infra.
# ---------------------------------------------------------------------------
@pytest.fixture(autouse=True)
def _override_settings(monkeypatch):
    from app.core import config

    monkeypatch.setattr(config.settings, "database_url", "sqlite+aiosqlite:///:memory:", raising=False)
    monkeypatch.setattr(config.settings, "max_resources_per_user", 3)
    monkeypatch.setattr(config.settings, "root_domain", "test.example.com")
    monkeypatch.setattr(config.settings, "registry_host", "registry.test.example.com")
    monkeypatch.setattr(config.settings, "registry_user", "testuser")
    monkeypatch.setattr(config.settings, "registry_password", "testpass")
    monkeypatch.setattr(config.settings, "coolify_server_uuid", "test-server-uuid")
    monkeypatch.setattr(config.settings, "coolify_base_url", "https://coolify.test.example.com")
    monkeypatch.setattr(config.settings, "coolify_api_token", "test-token")
    yield


# ---------------------------------------------------------------------------
# Test database (in-memory SQLite, created fresh per test).
# ---------------------------------------------------------------------------
def _swap_types_for_sqlite():
    """Replace Postgres-only column types (JSONB, UUID) with dialect-agnostic
    equivalents so the same models can be used against in-memory SQLite in tests.
    Idempotent — skips columns already swapped to generic types.
    """
    from sqlalchemy import JSON, Uuid
    from sqlalchemy.dialects.postgresql import JSONB, UUID

    for table in Base.metadata.tables.values():
        for col in table.columns:
            t = col.type
            if type(t) is JSONB or (isinstance(t, JSONB) and not isinstance(t, JSON)):
                col.type = JSON()
            elif type(t) is UUID or (isinstance(t, UUID) and not isinstance(t, Uuid)):
                col.type = Uuid(as_uuid=True)


@pytest_asyncio.fixture
async def engine():
    _swap_types_for_sqlite()
    eng = create_async_engine("sqlite+aiosqlite:///:memory:", future=True)
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield eng
    await eng.dispose()


@pytest_asyncio.fixture
async def db_session(engine):
    SessionLocal = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    async with SessionLocal() as session:
        yield session


@pytest_asyncio.fixture
async def db_user(db_session: AsyncSession) -> User:
    user = User(google_sub="test-sub-123", email="tester@example.com", name="Tester")
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


# ---------------------------------------------------------------------------
# Override FastAPI dependencies to use the test DB + a fixed user.
# ---------------------------------------------------------------------------
@pytest_asyncio.fixture
async def app_client(db_session: AsyncSession, db_user: User):
    """An httpx AsyncClient wired to the app with test deps overridden."""

    async def _get_db():
        yield db_session

    async def _get_current_user():
        return db_user

    app.dependency_overrides[get_db] = _get_db
    app.dependency_overrides[
        __import__("app.core.security", fromlist=["get_current_user"]).get_current_user
    ] = _get_current_user
    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            yield client
    finally:
        app.dependency_overrides.clear()


# ---------------------------------------------------------------------------
# Fake Coolify client — records calls, returns canned responses.
# ---------------------------------------------------------------------------
class FakeCoolifyClient:
    """A stand-in for CoolifyClient that records every call and returns canned data.

    Tests can inspect `.calls` to assert on the fields sent to Coolify, and can
    set `.responses[<method_name>]` to a value or Exception to control behavior.
    """

    def __init__(self):
        self.calls: List[Dict[str, Any]] = []
        self.responses: Dict[str, Any] = {}
        self._next_uuid = 0

    def _uuid(self) -> str:
        self._next_uuid += 1
        return f"fake-uuid-{self._next_uuid:04d}"

    async def aclose(self):
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        pass

    def _record(self, method: str, path: str, **kwargs) -> Dict[str, Any]:
        call = {"method": method, "path": path, **kwargs}
        self.calls.append(call)
        return call

    def _respond(self, key: str, default: Any):
        resp = self.responses.get(key)
        if isinstance(resp, Exception):
            raise resp
        return resp if resp is not None else default

    # --- projects ---
    async def get_project(self, uuid: str):
        self._record("GET", f"/projects/{uuid}")
        return self._respond("get_project", {"uuid": uuid, "name": "fake-project"})

    async def create_project(self, name: str, description: Optional[str] = None):
        u = self._uuid()
        self._record("POST", "/projects", name=name, description=description)
        return self._respond("create_project", {"uuid": u, "name": name})

    async def create_environment(self, project_uuid: str, name: str):
        self._record("POST", f"/projects/{project_uuid}/environments", name=name)
        return self._respond("create_environment", {"name": name, "uuid": self._uuid()})

    # --- applications ---
    async def create_dockerimage_app(self, **fields):
        u = self._uuid()
        self._record("POST", "/applications/dockerimage", **fields)
        return self._respond("create_dockerimage_app", {"uuid": u, **fields})

    async def create_public_app(self, **fields):
        u = self._uuid()
        self._record("POST", "/applications/public", **fields)
        return self._respond("create_public_app", {"uuid": u, **fields})

    async def delete_application(self, uuid: str):
        self._record("DELETE", f"/applications/{uuid}")
        return self._respond("delete_application", None)

    async def start_application(self, uuid: str):
        self._record("GET", f"/applications/{uuid}/start")
        return None

    async def stop_application(self, uuid: str):
        self._record("GET", f"/applications/{uuid}/stop")
        return None

    async def restart_application(self, uuid: str):
        self._record("GET", f"/applications/{uuid}/restart")
        return None

    async def deploy(self, uuid: str, force: bool = False):
        self._record("POST", "/deploy", uuid=uuid, force=force)
        return self._respond("deploy", {"deployments": [{"resource_uuid": uuid, "deployment_uuid": self._uuid()}]})

    # --- databases ---
    async def create_postgres(self, **fields):
        u = self._uuid()
        self._record("POST", "/databases/postgresql", **fields)
        return self._respond(
            "create_postgres",
            {
                "uuid": u,
                "external_db_url": f"postgres://user:pass@1.2.3.4:{fields.get('public_port', 9000)}/db",
            },
        )

    async def list_databases(self):
        self._record("GET", "/databases")
        return self._respond("list_databases", [])

    async def delete_database(self, uuid: str):
        self._record("DELETE", f"/databases/{uuid}")
        return None

    async def start_database(self, uuid: str):
        self._record("GET", f"/databases/{uuid}/start")
        return None

    async def stop_database(self, uuid: str):
        self._record("GET", f"/databases/{uuid}/stop")
        return None

    async def restart_database(self, uuid: str):
        self._record("GET", f"/databases/{uuid}/restart")
        return None

    # --- services ---
    async def create_service(self, **fields):
        u = self._uuid()
        self._record("POST", "/services", **fields)
        return self._respond("create_service", {"uuid": u, **fields})

    async def delete_service(self, uuid: str):
        self._record("DELETE", f"/services/{uuid}")
        return None

    async def start_service(self, uuid: str):
        self._record("GET", f"/services/{uuid}/start")
        return None

    async def stop_service(self, uuid: str):
        self._record("GET", f"/services/{uuid}/stop")
        return None

    async def restart_service(self, uuid: str):
        self._record("GET", f"/services/{uuid}/restart")
        return None

    # --- envs ---
    async def list_app_envs(self, uuid: str):
        self._record("GET", f"/applications/{uuid}/envs")
        return self._respond("list_app_envs", [])

    async def bulk_update_app_envs(self, uuid: str, data: List[Dict[str, str]]):
        self._record("PATCH", f"/applications/{uuid}/envs/bulk", data=data)
        return None

    # --- deployments ---
    async def get_application_deployments(self, app_uuid: str):
        self._record("GET", f"/deployments/applications/{app_uuid}")
        return self._respond("get_application_deployments", [])


@pytest.fixture
def fake_coolify():
    return FakeCoolifyClient()
