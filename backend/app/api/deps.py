"""Shared API helpers: resource ownership checks, resource caps, lifecycle dispatch."""
from __future__ import annotations

import uuid
from typing import Tuple

from fastapi import Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import get_current_user
from app.coolify.client import CoolifyClient
from app.coolify.projects import get_project_for_user
from app.db.models import Project, Resource, ResourceStatus, ResourceType, User
from app.db.session import get_db


async def get_owned_resource(
    resource_id: uuid.UUID,
    user: User,
    db: AsyncSession,
    *,
    for_update: bool = False,
) -> Tuple[Resource, Project]:
    """Load a resource + its project, verifying ownership through the project.

    This is the entire multi-tenancy boundary (§18): every route must go through
    this before touching Coolify.
    """
    stmt = (
        select(Resource, Project)
        .join(Project, Resource.project_id == Project.id)
        .where(Resource.id == resource_id, Project.user_id == user.id)
    )
    if for_update:
        stmt = stmt.with_for_update()
    res = await db.execute(stmt)
    row = res.first()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resource not found.")
    return row[0], row[1]


async def enforce_resource_cap(user: User, db: AsyncSession) -> None:
    """Soft per-user resource cap (§18). Prevents a UI bug/loop from taking the VM down."""
    res = await db.execute(
        select(func.count(Resource.id))
        .join(Project, Resource.project_id == Project.id)
        .where(Project.user_id == user.id)
    )
    count = res.scalar_one()
    if count >= settings.max_resources_per_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Resource cap reached ({settings.max_resources_per_user} per user). Delete a resource before creating more.",
        )


def coolify_for_resource(resource: Resource) -> CoolifyClient:
    """Return a CoolifyClient. All resources use the same token/server."""
    return CoolifyClient()


async def dispatch_lifecycle(coolify: CoolifyClient, resource: Resource, action: str) -> None:
    """Start/stop/restart/redeploy a resource via the right Coolify endpoint."""
    kind = resource.coolify_resource_kind
    cuuid = resource.coolify_resource_uuid
    if not cuuid:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Resource has no Coolify UUID yet.")

    if action == "redeploy":
        await coolify.deploy(cuuid)
        return

    if kind == "application":
        if action == "start":
            await coolify.start_application(cuuid)
        elif action == "stop":
            await coolify.stop_application(cuuid)
        elif action == "restart":
            await coolify.restart_application(cuuid)
        else:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Unknown action: {action}")
    elif kind == "database":
        if action == "start":
            await coolify.start_database(cuuid)
        elif action == "stop":
            await coolify.stop_database(cuuid)
        elif action == "restart":
            await coolify.restart_database(cuuid)
        else:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Unknown action: {action}")
    elif kind == "service":
        if action == "start":
            await coolify.start_service(cuuid)
        elif action == "stop":
            await coolify.stop_service(cuuid)
        elif action == "restart":
            await coolify.restart_service(cuuid)
        else:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Unknown action: {action}")
    else:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Unknown resource kind: {kind}")
