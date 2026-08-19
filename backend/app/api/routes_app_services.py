"""App Service creation route (docker image only)."""
from __future__ import annotations

import uuid
from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import enforce_resource_cap, get_owned_resource
from app.core.security import get_current_user
from app.coolify.applications import create_app_service
from app.coolify.client import CoolifyClient
from app.coolify.helpers import generate_subdomain
from app.coolify.projects import ensure_coolify_project, get_project_for_user
from app.db.models import Resource, ResourceStatus, ResourceType, User
from app.db.session import get_db
from app.schemas.schemas import AppServiceCreate, ResourceOut

router = APIRouter(prefix="/app-services", tags=["app-services"])


@router.post("", response_model=ResourceOut, status_code=status.HTTP_201_CREATED)
async def create_app_service_route(
    body: AppServiceCreate,
    project_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await enforce_resource_cap(user, db)
    project = await get_project_for_user(db, project_id, user.id)

    # Generate a domain (we set it explicitly so we know it; Coolify's autogenerate
    # would also work, but explicit is clearer for the resource row).
    domain = body.custom_domain or generate_subdomain(body.name, uuid.uuid4())

    resource = Resource(
        project_id=project.id,
        type=ResourceType.app_service,
        name=body.name,
        domain=domain,
        status=ResourceStatus.creating,
        config={
            "image_name": body.image_name,
            "image_tag": body.image_tag,
            "ports_exposes": body.ports_exposes,
            "env_vars": [e.model_dump() for e in body.env_vars],
        },
    )
    db.add(resource)
    await db.flush()

    coolify = CoolifyClient()
    try:
        coolify_project_uuid, env_name = await ensure_coolify_project(db, project, coolify)
        env_vars = [{"key": e.key, "value": e.value} for e in body.env_vars]
        app = await create_app_service(
            coolify,
            coolify_project_uuid,
            env_name,
            name=body.name,
            image_name=body.image_name,
            image_tag=body.image_tag,
            ports_exposes=body.ports_exposes,
            domains=domain,
            env_vars=env_vars,
            instant_deploy=True,
        )
        resource.coolify_resource_uuid = app.get("uuid")
        resource.coolify_resource_kind = "application"
        resource.status = ResourceStatus.running
        await db.commit()
        await db.refresh(resource)
        return resource
    except Exception as e:
        resource.status = ResourceStatus.failed
        await db.commit()
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=f"Coolify error: {e}") from e
    finally:
        await coolify.aclose()
