"""Tests for Coolify provisioning modules: databases, storage, applications.

These use the FakeCoolifyClient to verify the right fields are sent to Coolify
and that credentials are generated correctly — without hitting the real API.
"""
from __future__ import annotations

import base64
from unittest.mock import AsyncMock, patch

import pytest
import yaml

from app.coolify.applications import create_app_service, create_static_site_git
from app.coolify.databases import (
    PUBLIC_PORT_MAX,
    PUBLIC_PORT_MIN,
    _allocate_public_port,
    create_postgres,
    generate_postgres_credentials,
)
from app.coolify.storage import (
    MINIO_IMAGE,
    build_minio_compose,
    create_minio,
    generate_minio_credentials,
)
from tests.conftest import FakeCoolifyClient


# ===========================================================================
# Postgres provisioning
# ===========================================================================
@pytest.mark.asyncio
async def test_generate_postgres_credentials_no_pg_prefix():
    user, password, db = generate_postgres_credentials()
    assert not user.startswith("pg_"), "Postgres rejects the pg_ role prefix"
    assert "-" not in user, "Coolify rejects hyphens in postgres_user"
    assert len(password) >= 32
    assert db.startswith("appdb_")


@pytest.mark.asyncio
async def test_create_postgres_sends_is_public_and_port():
    fake = FakeCoolifyClient()
    fake.responses["list_databases"] = []  # no ports used
    db, user, password, db_name = await create_postgres(
        fake, "proj-uuid", "production", name="mydb", public_port=9005
    )
    assert db["uuid"].startswith("fake-uuid-")
    # The create call must include is_public=True and the public_port.
    create_call = next(c for c in fake.calls if c["path"] == "/databases/postgresql")
    assert create_call["is_public"] is True
    assert create_call["public_port"] == 9005
    assert create_call["postgres_user"] == user
    assert create_call["postgres_password"] == password
    assert create_call["postgres_db"] == db_name
    assert create_call["server_uuid"] == "test-server-uuid"


@pytest.mark.asyncio
async def test_create_postgres_auto_allocates_port_when_omitted():
    fake = FakeCoolifyClient()
    # Simulate ports 9000 and 9001 already in use.
    fake.responses["list_databases"] = [{"public_port": 9000}, {"public_port": 9001}]
    db, *_ = await create_postgres(fake, "proj", "prod", name="db")
    create_call = next(c for c in fake.calls if c["path"] == "/databases/postgresql")
    # Should pick the first free port after 9001, i.e. 9002.
    assert create_call["public_port"] == 9002
    assert create_call["is_public"] is True


@pytest.mark.asyncio
async def test_allocate_public_port_skips_used():
    fake = FakeCoolifyClient()
    fake.responses["list_databases"] = [{"public_port": 9000}, {"public_port": 9005}]
    port = await _allocate_public_port(fake)
    assert port == 9001  # first free in range


@pytest.mark.asyncio
async def test_allocate_public_port_exhausts_range():
    fake = FakeCoolifyClient()
    # Mark every port in range as used.
    fake.responses["list_databases"] = [{"public_port": p} for p in range(PUBLIC_PORT_MIN, PUBLIC_PORT_MAX + 1)]
    with pytest.raises(RuntimeError, match="No free public port"):
        await _allocate_public_port(fake)


@pytest.mark.asyncio
async def test_allocate_public_port_ignores_non_int_ports():
    fake = FakeCoolifyClient()
    fake.responses["list_databases"] = [{"public_port": None}, {"public_port": "bad"}, {"public_port": 9000}]
    port = await _allocate_public_port(fake)
    assert port == 9001


# ===========================================================================
# MinIO / blob storage provisioning
# ===========================================================================
def test_generate_minio_credentials_format():
    access_key, secret_key = generate_minio_credentials()
    assert access_key.startswith("minio_")
    assert "-" not in access_key
    assert len(secret_key) >= 40


def test_build_minio_compose_without_domain_has_no_traefik_labels():
    compose = build_minio_compose("ak", "sk")
    assert "traefik.enable" not in compose
    assert "MINIO_ROOT_USER=ak" in compose
    assert "minio-data:/data" in compose
    assert MINIO_IMAGE in compose


def test_build_minio_compose_with_domain_has_traefik_labels():
    domain = "https://my-blob.test.example.com"
    compose = build_minio_compose("ak", "sk", domain=domain)
    assert "traefik.enable=true" in compose
    assert "traefik.http.routers.minio-https.tls=true" in compose
    assert "traefik.http.routers.minio-https.tls.certresolver=letsencrypt" in compose
    # Host rule uses the bare hostname (no scheme).
    assert "Host(`my-blob.test.example.com`)" in compose
    # Load balancer points at MinIO's S3 API port.
    assert "traefik.http.services.minio.loadbalancer.server.port=9000" in compose


def test_build_minio_compose_is_valid_yaml():
    compose = build_minio_compose("ak", "sk", "https://blob.test.example.com")
    parsed = yaml.safe_load(compose)
    assert "services" in parsed
    assert "minio" in parsed["services"]
    assert parsed["services"]["minio"]["image"] == MINIO_IMAGE
    assert isinstance(parsed["services"]["minio"]["labels"], list)


@pytest.mark.asyncio
async def test_create_minio_sends_compose_and_urls():
    fake = FakeCoolifyClient()
    service, access_key, secret_key = await create_minio(
        fake, "proj", "prod", name="myblob", domain="https://blob.test.example.com"
    )
    assert service["uuid"].startswith("fake-uuid-")
    create_call = next(c for c in fake.calls if c["path"] == "/services")
    # docker_compose_raw must be base64-encoded YAML.
    decoded = base64.b64decode(create_call["docker_compose_raw"]).decode()
    assert "minio" in decoded
    assert access_key in decoded
    assert secret_key in decoded
    # urls array maps the service name to the domain.
    assert create_call["urls"] == [{"name": "minio", "url": "https://blob.test.example.com"}]


@pytest.mark.asyncio
async def test_create_minio_without_domain_omits_urls():
    fake = FakeCoolifyClient()
    service, *_ = await create_minio(fake, "proj", "prod", name="myblob")
    create_call = next(c for c in fake.calls if c["path"] == "/services")
    assert "urls" not in create_call


# ===========================================================================
# App service / static site provisioning
# ===========================================================================
@pytest.mark.asyncio
async def test_create_app_service_sends_required_fields():
    fake = FakeCoolifyClient()
    app = await create_app_service(
        fake, "proj", "prod",
        name="myapp",
        image_name="nginx",
        image_tag="alpine",
        ports_exposes="80",
        domains="https://myapp.test.example.com",
    )
    assert app["uuid"].startswith("fake-uuid-")
    call = next(c for c in fake.calls if c["path"] == "/applications/dockerimage")
    assert call["docker_registry_image_name"] == "nginx"
    assert call["docker_registry_image_tag"] == "alpine"
    assert call["ports_exposes"] == "80"
    assert call["domains"] == "https://myapp.test.example.com"
    assert call["is_force_https_enabled"] is True
    assert call["instant_deploy"] is True
    assert call["server_uuid"] == "test-server-uuid"


@pytest.mark.asyncio
async def test_create_app_service_sets_env_vars_after_creation():
    fake = FakeCoolifyClient()
    env_vars = [{"key": "FOO", "value": "bar"}, {"key": "BAZ", "value": "qux"}]
    await create_app_service(
        fake, "proj", "prod",
        name="myapp", image_name="nginx", image_tag="alpine",
        env_vars=env_vars,
    )
    # Should have made a bulk env update call.
    env_call = next(c for c in fake.calls if c["path"].endswith("/envs/bulk"))
    assert env_call["data"] == env_vars


@pytest.mark.asyncio
async def test_create_static_site_git_sends_build_pack_static():
    fake = FakeCoolifyClient()
    app = await create_static_site_git(
        fake, "proj", "prod",
        name="mysite",
        git_repository="https://github.com/user/repo",
        git_branch="main",
        is_spa=True,
        domains="https://mysite.test.example.com",
    )
    assert app["uuid"].startswith("fake-uuid-")
    call = next(c for c in fake.calls if c["path"] == "/applications/public")
    assert call["build_pack"] == "static"
    assert call["is_static"] is True
    assert call["is_spa"] is True
    assert call["git_repository"] == "https://github.com/user/repo"
    assert call["git_branch"] == "main"
    assert call["ports_exposes"] == "80"
