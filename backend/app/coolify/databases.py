"""Postgres database provisioning with public exposure + generated credentials."""
from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional, Set, Tuple

from app.coolify.client import CoolifyClient
from app.coolify.helpers import generate_db_name, generate_password, generate_username
from app.core.config import settings

logger = logging.getLogger(__name__)

# Public port range for DBs/services exposed publicly (matches the VM firewall).
PUBLIC_PORT_MIN = 9000
PUBLIC_PORT_MAX = 9100


async def _used_public_ports(coolify: CoolifyClient) -> Set[int]:
    """Collect public ports already claimed by existing Coolify databases."""
    used: Set[int] = set()
    try:
        dbs: List[Dict[str, Any]] = await coolify.list_databases()
    except Exception as e:
        logger.warning("Could not list Coolify databases for port allocation: %s", e)
        return used
    for db in dbs:
        port = db.get("public_port")
        if isinstance(port, int):
            used.add(port)
    return used


async def _allocate_public_port(coolify: CoolifyClient) -> int:
    """Find a free public port in [PUBLIC_PORT_MIN, PUBLIC_PORT_MAX].

    Raises RuntimeError if the range is exhausted.
    """
    used = await _used_public_ports(coolify)
    for port in range(PUBLIC_PORT_MIN, PUBLIC_PORT_MAX + 1):
        if port not in used:
            return port
    raise RuntimeError(
        f"No free public port in range {PUBLIC_PORT_MIN}-{PUBLIC_PORT_MAX}."
    )


def generate_postgres_credentials() -> Tuple[str, str, str]:
    """Return (user, password, db_name) with cryptographically strong values.

    NOTE: the username prefix must NOT start with "pg_" — Postgres reserves
    that prefix for its own roles and initdb will reject it (the container
    then crash-loops as "exited:unhealthy").
    """
    return generate_username("user"), generate_password(32), generate_db_name("appdb")


async def create_postgres(
    coolify: CoolifyClient,
    project_uuid: str,
    env_name: str,
    *,
    name: str,
    public_port: Optional[int] = None,
    instant_deploy: bool = True,
) -> Tuple[Dict[str, Any], str, str, str]:
    """Create a publicly-exposed Postgres DB.

    Returns (coolify_db, postgres_user, postgres_password, postgres_db).
    Credentials are generated server-side and returned ONCE for display.

    The create response includes `external_db_url` (the public connection string)
    once is_public=true is honored — we use that to derive the public host:port.

    Coolify does NOT auto-assign a public port when one is omitted; it silently
    leaves is_public=false. So we always allocate one ourselves (either the
    caller's fixed choice or the next free port in the configured range).
    """
    pg_user, pg_password, pg_db = generate_postgres_credentials()

    if public_port is None:
        public_port = await _allocate_public_port(coolify)

    fields: Dict[str, Any] = {
        "project_uuid": project_uuid,
        "server_uuid": settings.coolify_server_uuid,
        "environment_name": env_name,
        "name": name,
        "postgres_user": pg_user,
        "postgres_password": pg_password,
        "postgres_db": pg_db,
        # Public exposure — resources are independent (§18), so expose by default.
        "is_public": True,
        "public_port": public_port,
        "instant_deploy": instant_deploy,
    }

    db = await coolify.create_postgres(**fields)
    return db, pg_user, pg_password, pg_db


async def start_db(coolify: CoolifyClient, uuid: str) -> Any:
    return await coolify.start_database(uuid)


async def stop_db(coolify: CoolifyClient, uuid: str) -> Any:
    return await coolify.stop_database(uuid)


async def restart_db(coolify: CoolifyClient, uuid: str) -> Any:
    return await coolify.restart_database(uuid)


async def delete_db(coolify: CoolifyClient, uuid: str) -> Any:
    return await coolify.delete_database(uuid)


def build_connection_string(user: str, password: str, host: str, port: int, db: str) -> str:
    return f"postgres://{user}:{password}@{host}:{port}/{db}"
