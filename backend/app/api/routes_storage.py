"""Blob storage (MinIO, S3 API only) creation route with credentials-display-once."""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import enforce_resource_cap
from app.core.config import settings
from app.core.security import get_current_user
from app.coolify.client import CoolifyClient
from app.coolify.helpers import generate_subdomain
from app.coolify.projects import ensure_coolify_project, get_project_for_user
from app.coolify.storage import create_minio
from app.db.models import Resource, ResourceStatus, ResourceType, User
from app.db.session import get_db
from app.schemas.schemas import ResourceOut, StorageCreate

router = APIRouter(prefix="/storage", tags=["storage"])


@router.post("", response_model=ResourceOut, status_code=status.HTTP_201_CREATED)
async def create_storage_route(
    body: StorageCreate,
    project_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await enforce_resource_cap(user, db)
    project = await get_project_for_user(db, project_id, user.id)

    domain = body.custom_domain or generate_subdomain(body.name, uuid.uuid4())

    resource = Resource(
        project_id=project.id,
        type=ResourceType.blob_storage,
        name=body.name,
        domain=domain,
        status=ResourceStatus.creating,
        config={},  # secret_key returned ONCE, not persisted in plaintext
    )
    db.add(resource)
    await db.flush()

    coolify = CoolifyClient()
    try:
        coolify_project_uuid, env_name = await ensure_coolify_project(db, project, coolify)
        service, access_key, secret_key = await create_minio(
            coolify,
            coolify_project_uuid,
            env_name,
            name=body.name,
            domain=domain,
            instant_deploy=True,
        )
        resource.coolify_resource_uuid = service.get("uuid")
        resource.coolify_resource_kind = "service"
        resource.status = ResourceStatus.running
        # Store non-sensitive metadata; secret_key returned ONCE.
        resource.config = {
            "access_key": access_key,
            "endpoint": domain,  # domain already includes https://
            # NOTE: secret_key intentionally NOT persisted here.
        }
        await db.commit()
        await db.refresh(resource)

        return JSONResponse(
            status_code=status.HTTP_201_CREATED,
            content={
                **ResourceOut.model_validate(resource).model_dump(mode="json"),
                "credentials": {
                    "endpoint": domain,
                    "access_key": access_key,
                    "secret_key": secret_key,
                },
            },
        )
    except Exception as e:
        resource.status = ResourceStatus.failed
        await db.commit()
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=f"Coolify error: {e}") from e
    finally:
        await coolify.aclose()
