"""Application provisioning: App Service (docker image) + Static Site (git)."""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from app.coolify.client import CoolifyClient
from app.core.config import settings


async def create_app_service(
    coolify: CoolifyClient,
    project_uuid: str,
    env_name: str,
    *,
    name: str,
    image_name: str,
    image_tag: str = "latest",
    ports_exposes: str = "80",
    domains: Optional[str] = None,
    env_vars: Optional[List[Dict[str, str]]] = None,
    instant_deploy: bool = True,
) -> Dict[str, Any]:
    """Create a docker-image App Service via POST /applications/dockerimage."""
    fields: Dict[str, Any] = {
        "project_uuid": project_uuid,
        "server_uuid": settings.coolify_server_uuid,
        "environment_name": env_name,
        "docker_registry_image_name": image_name,
        "docker_registry_image_tag": image_tag,
        "ports_exposes": ports_exposes,
        "name": name,
        "is_force_https_enabled": True,
        "instant_deploy": instant_deploy,
    }
    if domains:
        fields["domains"] = domains
    app = await coolify.create_dockerimage_app(**fields)

    # Set env vars after creation, if any.
    if env_vars and app.get("uuid"):
        await coolify.bulk_update_app_envs(app["uuid"], env_vars)

    return app


async def create_static_site_git(
    coolify: CoolifyClient,
    project_uuid: str,
    env_name: str,
    *,
    name: str,
    git_repository: str,
    git_branch: str = "main",
    publish_directory: Optional[str] = None,
    is_spa: bool = False,
    domains: Optional[str] = None,
    instant_deploy: bool = True,
) -> Dict[str, Any]:
    """Create a git-based static site via POST /applications/public with build_pack=static."""
    fields: Dict[str, Any] = {
        "project_uuid": project_uuid,
        "server_uuid": settings.coolify_server_uuid,
        "environment_name": env_name,
        "git_repository": git_repository,
        "git_branch": git_branch,
        "build_pack": "static",
        "is_static": True,
        "is_spa": is_spa,
        "ports_exposes": "80",
        "name": name,
        "is_force_https_enabled": True,
        "instant_deploy": instant_deploy,
    }
    if publish_directory:
        fields["publish_directory"] = publish_directory
    if domains:
        fields["domains"] = domains
    return await coolify.create_public_app(**fields)


# --- lifecycle (shared by app service + static sites, both are "applications") ---
async def start_app(coolify: CoolifyClient, uuid: str) -> Any:
    return await coolify.start_application(uuid)


async def stop_app(coolify: CoolifyClient, uuid: str) -> Any:
    return await coolify.stop_application(uuid)


async def restart_app(coolify: CoolifyClient, uuid: str) -> Any:
    return await coolify.restart_application(uuid)


async def delete_app(coolify: CoolifyClient, uuid: str) -> Any:
    return await coolify.delete_application(uuid)


async def deploy_app(coolify: CoolifyClient, uuid: str, force: bool = False) -> Dict[str, Any]:
    return await coolify.deploy(uuid, force=force)
