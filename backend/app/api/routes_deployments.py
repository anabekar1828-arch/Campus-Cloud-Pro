"""Deployments routes: list all in-flight, get one by Coolify deployment UUID."""
from __future__ import annotations

import uuid
from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_owned_resource
from app.core.security import get_current_user
from app.coolify.client import CoolifyClient
from app.db.models import Deployment, User
from app.db.session import get_db
from app.schemas.schemas import DeploymentOut

router = APIRouter(prefix="/deployments", tags=["deployments"])


@router.get("", response_model=List[DeploymentOut])
async def list_deployments(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List all deployments for the user's resources (most recent first)."""
    stmt = (
        select(Deployment)
        .join(Deployment.resource)
        .join(Deployment.resource.project)
        .where(Deployment.resource.has(project_id=Deployment.resource.project_id))
        .order_by(Deployment.triggered_at.desc())
        .limit(100)
    )
    # Simpler: join through to user.
    from app.db.models import Project, Resource
    stmt = (
        select(Deployment)
        .join(Resource, Deployment.resource_id == Resource.id)
        .join(Project, Resource.project_id == Project.id)
        .where(Project.user_id == user.id)
        .order_by(Deployment.triggered_at.desc())
        .limit(100)
    )
    res = await db.execute(stmt)
    return res.scalars().all()


@router.get("/{deployment_id}", response_model=DeploymentOut)
async def get_deployment(
    deployment_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from app.db.models import Project, Resource
    stmt = (
        select(Deployment)
        .join(Resource, Deployment.resource_id == Resource.id)
        .join(Project, Resource.project_id == Project.id)
        .where(Deployment.id == deployment_id, Project.user_id == user.id)
    )
    res = await db.execute(stmt)
    dep = res.scalar_one_or_none()
    if dep is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Deployment not found.")
    return dep


@router.post("/{deployment_id}/refresh", response_model=DeploymentOut)
async def refresh_deployment_status(
    deployment_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Force-refresh a deployment's status from Coolify (on-demand poll)."""
    from app.db.models import Project, Resource
    from datetime import datetime, timezone

    stmt = (
        select(Deployment)
        .join(Resource, Deployment.resource_id == Resource.id)
        .join(Project, Resource.project_id == Project.id)
        .where(Deployment.id == deployment_id, Project.user_id == user.id)
    )
    res = await db.execute(stmt)
    dep = res.scalar_one_or_none()
    if dep is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Deployment not found.")
    if not dep.coolify_deployment_uuid:
        return dep

    coolify = CoolifyClient()
    try:
        info = await coolify.get_deployment(dep.coolify_deployment_uuid)
        # Coolify deployment status is a string; map to our enum.
        raw_status = info.get("status", "").lower()
        if raw_status in ("success", "finished"):
            dep.status = DeploymentStatus.success
            dep.finished_at = dep.finished_at or datetime.now(timezone.utc)
        elif raw_status in ("failed", "error"):
            dep.status = DeploymentStatus.failed
            dep.finished_at = dep.finished_at or datetime.now(timezone.utc)
        elif raw_status in ("in_progress", "in_progress", "queued", "pending"):
            dep.status = DeploymentStatus.in_progress if "progress" in raw_status else DeploymentStatus.queued
        await db.commit()
        await db.refresh(dep)
        return dep
    finally:
        await coolify.aclose()
