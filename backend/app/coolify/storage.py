"""Blob storage provisioning: single-service MinIO (S3 API only, no console).

Uses POST /services with a base64-encoded docker_compose_raw. Deliberately
avoids docker_compose_domains (multi-service domain field with known persistence
bugs) — we use the top-level `urls` array instead, which maps to the single service.
"""
from __future__ import annotations

from typing import Any, Dict, Optional, Tuple

from app.coolify.client import CoolifyClient
from app.coolify.helpers import generate_password, generate_username
from app.core.config import settings

# Pinned MinIO release tag. Verify it's still pullable before relying on it.
MINIO_IMAGE = "minio/minio:RELEASE.2024-01-16T16-07-38Z"


def generate_minio_credentials() -> Tuple[str, str]:
    """Return (access_key, secret_key) with cryptographically strong values."""
    return generate_username("minio"), generate_password(40)


def build_minio_compose(access_key: str, secret_key: str, domain: Optional[str] = None) -> str:
    """Build the single-service MinIO compose YAML (S3 API only, no console).

    If `domain` is given (https://sub.cloud.itsyahya.me), Traefik labels are
    baked into the compose so the S3 API is reachable at that domain. Coolify's
    `urls` field on POST /services stores the FQDN in its DB but does NOT
    auto-generate Traefik labels for compose-based services the way it does for
    applications — so we must include them ourselves.
    """
    labels: list[str] = ["coolify.managed=true"]
    if domain:
        # Strip scheme for the Host rule.
        host = domain.replace("https://", "").replace("http://", "").rstrip("/")
        labels.extend([
            "traefik.enable=true",
            "traefik.http.middlewares.gzip.compress=true",
            "traefik.http.middlewares.redirect-to-https.redirectscheme.scheme=https",
            "traefik.http.routers.minio-http.entryPoints=http",
            "traefik.http.routers.minio-http.middlewares=redirect-to-https",
            f"traefik.http.routers.minio-http.rule=Host(`{host}`) && PathPrefix(`/`)",
            "traefik.http.routers.minio-https.entryPoints=https",
            "traefik.http.routers.minio-https.middlewares=gzip",
            f"traefik.http.routers.minio-https.rule=Host(`{host}`) && PathPrefix(`/`)",
            "traefik.http.routers.minio-https.tls=true",
            "traefik.http.routers.minio-https.tls.certresolver=letsencrypt",
            "traefik.http.services.minio.loadbalancer.server.port=9000",
        ])
    labels_yaml = "\n".join(f"      - {label}" for label in labels)
    return f"""services:
  minio:
    image: {MINIO_IMAGE}
    restart: unless-stopped
    command: server /data
    environment:
      - MINIO_ROOT_USER={access_key}
      - MINIO_ROOT_PASSWORD={secret_key}
    volumes:
      - minio-data:/data
    labels:
{labels_yaml}
volumes:
  minio-data:
"""


async def create_minio(
    coolify: CoolifyClient,
    project_uuid: str,
    env_name: str,
    *,
    name: str,
    domain: Optional[str] = None,
    instant_deploy: bool = True,
) -> Tuple[Dict[str, Any], str, str]:
    """Create a MinIO blob-storage service.

    Returns (coolify_service, access_key, secret_key). Credentials shown ONCE.
    """
    access_key, secret_key = generate_minio_credentials()
    compose_yaml = build_minio_compose(access_key, secret_key, domain=domain)
    compose_b64 = CoolifyClient.b64_yaml(compose_yaml)

    fields: Dict[str, Any] = {
        "project_uuid": project_uuid,
        "server_uuid": settings.coolify_server_uuid,
        "environment_name": env_name,
        "name": name,
        "docker_compose_raw": compose_b64,
        "instant_deploy": instant_deploy,
    }
    if domain:
        # `urls` is an array of {name, url} objects applied to service containers.
        # The `name` must match the service name in the compose file ("minio").
        # `domain` already includes the https:// scheme.
        url = domain if domain.startswith("http") else f"https://{domain}"
        fields["urls"] = [{"name": "minio", "url": url}]

    service = await coolify.create_service(**fields)
    return service, access_key, secret_key


async def start_storage(coolify: CoolifyClient, uuid: str) -> Any:
    return await coolify.start_service(uuid)


async def stop_storage(coolify: CoolifyClient, uuid: str) -> Any:
    return await coolify.stop_service(uuid)


async def restart_storage(coolify: CoolifyClient, uuid: str) -> Any:
    return await coolify.restart_service(uuid)


async def delete_storage(coolify: CoolifyClient, uuid: str) -> Any:
    return await coolify.delete_service(uuid)
