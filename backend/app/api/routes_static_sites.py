"""Static site routes: git deploy + zip upload."""
from __future__ import annotations

import os
import shutil
import tempfile
import uuid
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import enforce_resource_cap
from app.builder.image_builder import build_and_push_static_image, static_image_tag
from app.builder.zip_ingest import secure_extract_zip
from app.core.config import settings
from app.core.security import get_current_user
from app.coolify.applications import create_app_service, create_static_site_git
from app.coolify.client import CoolifyClient
from app.coolify.helpers import generate_subdomain
from app.coolify.projects import ensure_coolify_project, get_project_for_user
from app.db.models import Resource, ResourceStatus, ResourceType, User
from app.db.session import get_db
from app.schemas.schemas import ResourceOut, StaticSiteGitCreate

router = APIRouter(prefix="/static-sites", tags=["static-sites"])


@router.post("/git", response_model=ResourceOut, status_code=status.HTTP_201_CREATED)
async def create_static_site_git_route(
    body: StaticSiteGitCreate,
    project_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await enforce_resource_cap(user, db)
    project = await get_project_for_user(db, project_id, user.id)

    domain = body.custom_domain or generate_subdomain(body.name, uuid.uuid4())

    resource = Resource(
        project_id=project.id,
        type=ResourceType.static_site_git,
        name=body.name,
        domain=domain,
        status=ResourceStatus.creating,
        config={
            "git_repository": body.git_repository,
            "git_branch": body.git_branch,
            "publish_directory": body.publish_directory,
            "is_spa": body.is_spa,
        },
    )
    db.add(resource)
    await db.flush()

    coolify = CoolifyClient()
    try:
        coolify_project_uuid, env_name = await ensure_coolify_project(db, project, coolify)
        app = await create_static_site_git(
            coolify,
            coolify_project_uuid,
            env_name,
            name=body.name,
            git_repository=body.git_repository,
            git_branch=body.git_branch,
            publish_directory=body.publish_directory,
            is_spa=body.is_spa,
            domains=domain,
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


@router.post("/zip", response_model=ResourceOut, status_code=status.HTTP_201_CREATED)
async def create_static_site_zip_route(
    project_id: uuid.UUID,
    name: str = Form(..., min_length=1, max_length=100),
    spa_mode: bool = Form(False),
    custom_domain: Optional[str] = Form(None),
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Upload a .zip, securely extract it, build an nginx image, push to the
    private registry, then create a docker-image Coolify app pointing at it."""
    await enforce_resource_cap(user, db)
    project = await get_project_for_user(db, project_id, user.id)

    # --- Hard size cap before reading the whole body (§12) ---
    max_upload = settings.max_zip_upload_mb * 1024 * 1024
    content_length = file.headers.get("content-length")
    if content_length and int(content_length) > max_upload:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Zip too large (>{settings.max_zip_upload_mb}MB).",
        )

    # --- Stream to a temp file (UploadFile spools to disk past a threshold) ---
    work_dir = Path(tempfile.mkdtemp(prefix="sc-zip-"))
    zip_path = work_dir / "upload.zip"
    total = 0
    try:
        with open(zip_path, "wb") as f:
            while True:
                chunk = await file.read(1024 * 1024)
                if not chunk:
                    break
                total += len(chunk)
                if total > max_upload:
                    raise HTTPException(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        detail=f"Zip too large (>{settings.max_zip_upload_mb}MB).",
                    )
                f.write(chunk)
    finally:
        await file.close()

    domain = custom_domain or generate_subdomain(name, uuid.uuid4())

    resource = Resource(
        project_id=project.id,
        type=ResourceType.static_site_zip,
        name=name,
        domain=domain,
        status=ResourceStatus.creating,
        config={"spa_mode": spa_mode},
    )
    db.add(resource)
    await db.flush()
    resource_id = resource.id

    coolify = CoolifyClient()
    try:
        # --- Secure extraction (zip-slip + zip-bomb guards) ---
        site_root, _entries = secure_extract_zip(zip_path, work_dir)

        # --- Build + push the nginx image to the private registry ---
        image_tag = static_image_tag(str(resource_id))
        build_and_push_static_image(site_root, image_tag=image_tag, spa_mode=spa_mode)

        # --- Create the Coolify app pointing at the pushed image ---
        coolify_project_uuid, env_name = await ensure_coolify_project(db, project, coolify)
        # Strip the :tag for docker_registry_image_name; pass tag separately.
        image_name, _, image_tag_only = image_tag.rpartition(":")
        app = await create_app_service(
            coolify,
            coolify_project_uuid,
            env_name,
            name=name,
            image_name=image_name,
            image_tag=image_tag_only or "latest",
            ports_exposes="80",
            domains=domain,
            instant_deploy=True,
        )
        resource.coolify_resource_uuid = app.get("uuid")
        resource.coolify_resource_kind = "application"
        resource.status = ResourceStatus.running
        await db.commit()
        await db.refresh(resource)
        return resource
    except HTTPException:
        resource.status = ResourceStatus.failed
        await db.commit()
        raise
    except Exception as e:
        resource.status = ResourceStatus.failed
        await db.commit()
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY, detail=f"Build/deploy failed: {e}"
        ) from e
    finally:
        await coolify.aclose()
        shutil.rmtree(work_dir, ignore_errors=True)
