"""Project provisioning: lazily create the backing Coolify project + environment."""
from __future__ import annotations

import uuid
from typing import Tuple

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.coolify.client import CoolifyClient
from app.db.models import Project


async def ensure_coolify_project(
    db: AsyncSession,
    project: Project,
    coolify: CoolifyClient,
) -> Tuple[str, str]:
    """Ensure the Coolify project + environment exist for this Simpli project.

    Returns (coolify_project_uuid, environment_name). Idempotent: if the project
    row already has a coolify_project_uuid, we just make sure the environment exists.
    """
    env_name = project.coolify_environment_name or "production"

    if project.coolify_project_uuid:
        # Verify it still exists; if not, recreate.
        try:
            await coolify.get_project(project.coolify_project_uuid)
            return project.coolify_project_uuid, env_name
        except Exception:
            # Fall through to recreate.
            project.coolify_project_uuid = None

    # Create a Coolify project with a unique name (slug + last 8 of project id).
    # NOTE: Coolify's description field rejects colons and many other punctuation
    # marks. Only letters, numbers, spaces, and - _ . , ! ? ( ) ' " + = * / @ & are allowed.
    coolify_name = f"sc-{str(project.id)[:8]}"
    safe_desc = f"CampusCloud Pro project - {project.name}"
    created = await coolify.create_project(name=coolify_name, description=safe_desc)
    coolify_project_uuid = created["uuid"]

    # Create the environment (default "production").
    try:
        await coolify.create_environment(coolify_project_uuid, env_name)
    except Exception:
        # Environment may already exist; ignore.
        pass

    project.coolify_project_uuid = coolify_project_uuid
    await db.flush()
    return coolify_project_uuid, env_name


async def get_project_for_user(db: AsyncSession, project_id: uuid.UUID, user_id: uuid.UUID) -> Project:
    """Load a project and verify ownership. Raises if not found / not owned."""
    res = await db.execute(
        select(Project).where(Project.id == project_id, Project.user_id == user_id)
    )
    project = res.scalar_one_or_none()
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")
    return project
