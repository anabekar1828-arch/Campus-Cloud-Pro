"""Shared resource routes: list, get, delete, lifecycle, env vars, custom domain, deployments."""
from __future__ import annotations

import uuid
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import coolify_for_resource, dispatch_lifecycle, get_owned_resource
from app.core.security import get_current_user
from app.coolify.client import CoolifyClient
from app.db.models import Deployment, DeploymentStatus, Resource, ResourceStatus, User
from app.db.session import get_db
from app.schemas.schemas import (
    CustomDomainRequest,
    DeploymentOut,
    EnvVarIn,
    EnvVarOut,
    LifecycleAction,
    ResourceOut,
)

router = APIRouter(prefix="/resources", tags=["resources"])


@router.get("", response_model=List[ResourceOut])
async def list_resources(
    project_id: Optional[uuid.UUID] = None,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List all resources for the user, optionally filtered by project."""
    stmt = (
        select(Resource)
        .join(Resource.project)
        .where(Resource.project.has(user_id=user.id))
        .order_by(Resource.created_at.desc())
    )
    if project_id is not None:
        stmt = stmt.where(Resource.project_id == project_id)
    res = await db.execute(stmt)
    return res.scalars().all()


@router.get("/{resource_id}", response_model=ResourceOut)
async def get_resource(
    resource_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    resource, _ = await get_owned_resource(resource_id, user, db)
    return resource


@router.delete("/{resource_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_resource(
    resource_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    resource, _ = await get_owned_resource(resource_id, user, db, for_update=True)
    resource.status = ResourceStatus.deleting
    await db.flush()

    coolify = coolify_for_resource(resource)
    try:
        cuuid = resource.coolify_resource_uuid
        if cuuid:
            kind = resource.coolify_resource_kind
            if kind == "application":
                await coolify.delete_application(cuuid)
            elif kind == "database":
                await coolify.delete_database(cuuid)
            elif kind == "service":
                await coolify.delete_service(cuuid)
    except Exception:
        # Best-effort: even if Coolify delete fails, drop our row so the user isn't stuck.
        pass
    finally:
        await coolify.aclose()

    await db.delete(resource)
    await db.commit()


@router.post("/{resource_id}/lifecycle", response_model=ResourceOut)
async def lifecycle(
    resource_id: uuid.UUID,
    body: LifecycleAction,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    resource, _ = await get_owned_resource(resource_id, user, db, for_update=True)
    action = body.action
    if action not in ("start", "stop", "restart", "redeploy"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Unknown action: {action}")

    coolify = coolify_for_resource(resource)
    try:
        await dispatch_lifecycle(coolify, resource, action)
        if action == "stop":
            resource.status = ResourceStatus.stopped
        elif action == "start":
            resource.status = ResourceStatus.running
        await db.commit()
        await db.refresh(resource)
    finally:
        await coolify.aclose()
    return resource


# --- Env vars (applications only) ---
@router.get("/{resource_id}/envs", response_model=List[EnvVarOut])
async def list_envs(
    resource_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    resource, _ = await get_owned_resource(resource_id, user, db)
    if resource.coolify_resource_kind != "application":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Env vars only apply to applications.")
    coolify = coolify_for_resource(resource)
    try:
        envs = await coolify.list_app_envs(resource.coolify_resource_uuid)
        # Coolify returns env rows with key/value; map to our schema.
        out = []
        for e in envs:
            out.append(EnvVarOut(key=e.get("key", ""), value=e.get("value", ""), is_shown_once=e.get("is_shown_once")))
        return out
    finally:
        await coolify.aclose()


@router.post("/{resource_id}/envs", response_model=EnvVarOut)
async def create_env(
    resource_id: uuid.UUID,
    body: EnvVarIn,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    resource, _ = await get_owned_resource(resource_id, user, db)
    if resource.coolify_resource_kind != "application":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Env vars only apply to applications.")
    coolify = coolify_for_resource(resource)
    try:
        await coolify.create_app_env(resource.coolify_resource_uuid, body.key, body.value)
        return EnvVarOut(key=body.key, value=body.value)
    finally:
        await coolify.aclose()


@router.put("/{resource_id}/envs", response_model=List[EnvVarOut])
async def replace_envs(
    resource_id: uuid.UUID,
    body: List[EnvVarIn],
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Bulk-replace all env vars (simple UX: send the full desired list)."""
    resource, _ = await get_owned_resource(resource_id, user, db)
    if resource.coolify_resource_kind != "application":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Env vars only apply to applications.")
    coolify = coolify_for_resource(resource)
    try:
        data = [{"key": e.key, "value": e.value} for e in body]
        await coolify.bulk_update_app_envs(resource.coolify_resource_uuid, data)
        return [EnvVarOut(key=e.key, value=e.value) for e in body]
    finally:
        await coolify.aclose()


# --- Custom domain ---
@router.post("/{resource_id}/domain", response_model=ResourceOut)
async def set_custom_domain(
    resource_id: uuid.UUID,
    body: CustomDomainRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    resource, _ = await get_owned_resource(resource_id, user, db, for_update=True)
    coolify = coolify_for_resource(resource)
    try:
        kind = resource.coolify_resource_kind
        cuuid = resource.coolify_resource_uuid
        # Ensure the domain has a scheme (Coolify requires https://).
        domains = body.domain
        if not domains.startswith("http"):
            domains = f"https://{domains}"
        if kind == "application":
            await coolify.update_application(cuuid, domains=domains, is_force_https_enabled=True)
        elif kind == "database":
            await coolify.update_database(cuuid, is_public=True)
        elif kind == "service":
            await coolify.update_service(cuuid, urls=[{"name": "minio", "url": domains}])
        resource.domain = domains
        await db.commit()
        # A redeploy is required for the domain change to take effect (§10.5 note).
        if kind == "application":
            await coolify.deploy(cuuid)
        return resource
    finally:
        await coolify.aclose()


# --- Deployments ---
@router.get("/{resource_id}/deployments", response_model=List[DeploymentOut])
async def list_resource_deployments(
    resource_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    resource, _ = await get_owned_resource(resource_id, user, db)
    res = await db.execute(
        select(Deployment)
        .where(Deployment.resource_id == resource.id)
        .order_by(Deployment.triggered_at.desc())
        .limit(50)
    )
    return res.scalars().all()
