"""Postgres database creation route with credentials-display-once flow."""
from __future__ import annotations

import uuid
from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import enforce_resource_cap
from app.core.config import settings
from app.core.security import get_current_user
from app.coolify.client import CoolifyClient
from app.coolify.databases import build_connection_string, create_postgres
from app.coolify.helpers import generate_subdomain
from app.coolify.projects import ensure_coolify_project, get_project_for_user
from app.db.models import Resource, ResourceStatus, ResourceType, User
from app.db.session import get_db
from app.schemas.schemas import PostgresCreate, ResourceOut

router = APIRouter(prefix="/databases", tags=["databases"])


@router.post("/postgres", response_model=ResourceOut, status_code=status.HTTP_201_CREATED)
async def create_postgres_route(
    body: PostgresCreate,
    project_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await enforce_resource_cap(user, db)
    project = await get_project_for_user(db, project_id, user.id)

    # Postgres doesn't get a web domain; it gets a public host:port. We still
    # generate a subdomain-style name for the resource row's domain field for
    # display, but the real connection uses the VM IP + public port.
    domain = generate_subdomain(body.name, uuid.uuid4())

    resource = Resource(
        project_id=project.id,
        type=ResourceType.postgres_db,
        name=body.name,
        domain=domain,
        status=ResourceStatus.creating,
        config={},  # credentials are returned ONCE, not persisted in plaintext
    )
    db.add(resource)
    await db.flush()

    coolify = CoolifyClient()
    created_db_uuid: str | None = None
    try:
        coolify_project_uuid, env_name = await ensure_coolify_project(db, project, coolify)
        pg_db_obj, pg_user, pg_password, pg_db = await create_postgres(
            coolify,
            coolify_project_uuid,
            env_name,
            name=body.name,
            public_port=body.public_port,
            instant_deploy=True,
        )
        created_db_uuid = pg_db_obj.get("uuid")
        resource.coolify_resource_uuid = created_db_uuid
        resource.coolify_resource_kind = "database"
        resource.status = ResourceStatus.running

        # Parse the public host:port from the external_db_url Coolify returns
        # (it builds this once is_public=true is honored). Fall back to the VM IP.
        external_url = pg_db_obj.get("external_db_url") or ""
        public_host = settings.root_domain
        public_port = body.public_port
        if external_url:
            from urllib.parse import urlparse
            parsed = urlparse(external_url.replace("postgres://", "http://"))
            if parsed.hostname:
                public_host = parsed.hostname
            if parsed.port:
                public_port = parsed.port

        # Store non-sensitive metadata; the password is returned ONCE in the response
        # and not persisted in plaintext (§8).
        resource.config = {
            "postgres_user": pg_user,
            "postgres_db": pg_db,
            "public_host": public_host,
            "public_port": public_port,
            # NOTE: password intentionally NOT persisted here.
        }
        await db.commit()
        await db.refresh(resource)

        # Return credentials once via a custom response (not in the persisted config).
        conn_str = build_connection_string(
            pg_user, pg_password, public_host, public_port or 5432, pg_db
        )
        return JSONResponse(
            status_code=status.HTTP_201_CREATED,
            content={
                **ResourceOut.model_validate(resource).model_dump(mode="json"),
                "credentials": {
                    "connection_string": conn_str,
                    "user": pg_user,
                    "password": pg_password,
                    "db": pg_db,
                    "host": public_host,
                    "port": public_port,
                },
            },
        )
    except Exception as e:
        resource.status = ResourceStatus.failed
        # If the Coolify DB was created but something failed afterwards (e.g. a
        # bug in our post-processing), delete the orphaned DB so it doesn't
        # leak — and so a fixed public_port isn't left "already used".
        if created_db_uuid:
            try:
                await coolify.delete_database(created_db_uuid)
            except Exception:
                pass
        await db.commit()
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=f"Coolify error: {e}") from e
    finally:
        await coolify.aclose()
