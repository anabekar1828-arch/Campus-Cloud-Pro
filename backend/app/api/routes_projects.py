"""Project CRUD routes. Lazily creates the backing Coolify project/environment."""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import get_current_user
from app.coolify.client import CoolifyClient
from app.coolify.projects import ensure_coolify_project
from app.db.models import Project, Resource, User
from app.db.session import get_db
from app.schemas.schemas import ProjectCreate, ProjectOut

router = APIRouter(prefix="/projects", tags=["projects"])


def _coolify() -> CoolifyClient:
    return CoolifyClient()


@router.get("", response_model=list[ProjectOut])
async def list_projects(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    res = await db.execute(
        select(Project).where(Project.user_id == user.id).order_by(Project.created_at.desc())
    )
    projects = res.scalars().all()
    out = []
    for p in projects:
        # Count resources per project in one go would be nicer, but this is fine for a prototype.
        count_res = await db.execute(
            select(func.count(Resource.id)).where(Resource.project_id == p.id)
        )
        count = count_res.scalar_one()
        out.append(ProjectOut.model_validate({**p.__dict__, "resource_count": count}))
    return out


@router.post("", response_model=ProjectOut, status_code=status.HTTP_201_CREATED)
async def create_project(
    body: ProjectCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    project = Project(user_id=user.id, name=body.name, coolify_environment_name=body.coolify_environment_name)
    db.add(project)
    await db.flush()

    # Lazily create the backing Coolify project + environment now, so the row is usable.
    async with _coolify() as coolify:
        await ensure_coolify_project(db, project, coolify)

    await db.commit()
    await db.refresh(project)
    return ProjectOut.model_validate({**project.__dict__, "resource_count": 0})


@router.get("/{project_id}", response_model=ProjectOut)
async def get_project(
    project_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(
        select(Project).where(Project.id == project_id, Project.user_id == user.id)
    )
    project = res.scalar_one_or_none()
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")
    count_res = await db.execute(
        select(func.count(Resource.id)).where(Resource.project_id == project.id)
    )
    count = count_res.scalar_one()
    return ProjectOut.model_validate({**project.__dict__, "resource_count": count})


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_project(
    project_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(
        select(Project).where(Project.id == project_id, Project.user_id == user.id)
    )
    project = res.scalar_one_or_none()
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")

    # Delete the backing Coolify project (cascades to its resources there too).
    if project.coolify_project_uuid:
        async with _coolify() as coolify:
            try:
                await coolify.delete_project(project.coolify_project_uuid)
            except Exception:
                pass  # best-effort

    await db.delete(project)
    await db.commit()
