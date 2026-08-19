"""Image builder: build a fixed-Dockerfile nginx image from extracted static files,
tag it for the private registry, and push it (§12).

Security note (§18): the Dockerfile is FIXED and never references user content
beyond a COPY. We never RUN anything from the uploaded zip — the image only ever
hosts static files via nginx, keeping the surface equivalent to "hosting static
files," not "running arbitrary user build scripts."
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Iterator, Optional

import docker
from docker.errors import BuildError, DockerException

from app.core.config import settings

logger = logging.getLogger(__name__)

# Fixed Dockerfile — never let user content influence it.
DOCKERFILE_STATIC = """FROM nginx:alpine
COPY . /usr/share/nginx/html
"""

# SPA nginx config: fall back to index.html for client-side routing.
NGINX_SPA_CONF = """server {
    listen 80;
    root /usr/share/nginx/html;
    location / {
        try_files $uri /index.html;
    }
}
"""

DOCKERFILE_SPA = """FROM nginx:alpine
COPY . /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf
"""


def _get_docker_client() -> docker.DockerClient:
    """Get a docker-py client. Uses DOCKER_HOST if set (e.g. ssh:// for remote VM),
    otherwise the local socket (requires it mounted into the backend)."""
    if settings.docker_host:
        return docker.DockerClient(base_url=settings.docker_host)
    return docker.from_env()


def build_static_image(
    site_root: Path,
    *,
    image_tag: str,
    spa_mode: bool = False,
) -> str:
    """Build the nginx image from the extracted site root. Returns the image tag.

    The build context is a temp dir containing the site files + a fixed Dockerfile
    (+ nginx.conf if spa_mode). User content is only ever COPY'd, never RUN.
    """
    client = _get_docker_client()
    dockerfile_content = DOCKERFILE_SPA if spa_mode else DOCKERFILE_STATIC

    # Write the Dockerfile into the site root (build context).
    dockerfile_path = site_root / "Dockerfile"
    dockerfile_path.write_text(dockerfile_content)
    if spa_mode:
        (site_root / "nginx.conf").write_text(NGINX_SPA_CONF)

    logger.info("Building image %s from context %s (spa=%s)", image_tag, site_root, spa_mode)
    try:
        image, build_logs = client.images.build(
            path=str(site_root),
            tag=image_tag,
            rm=True,
            forcerm=True,
            dockerfile="Dockerfile",
        )
        logger.info("Built image %s id=%s", image_tag, image.id)
        return image_tag
    except BuildError as e:
        logger.error("Build failed for %s: %s", image_tag, e)
        raise
    finally:
        # Clean up the Dockerfile/nginx.conf we wrote into the user's site root
        # so we don't accidentally ship them if the dir is reused.
        dockerfile_path.unlink(missing_ok=True)
        if spa_mode:
            (site_root / "nginx.conf").unlink(missing_ok=True)


def push_image(image_tag: str) -> Iterator[dict]:
    """Push an image to the private registry. Yields decoded progress lines.

    Authenticates to the registry first via docker-py's client.login().
    """
    client = _get_docker_client()
    try:
        client.login(
            username=settings.registry_user,
            password=settings.registry_password,
            registry=settings.registry_host,
        )
    except DockerException as e:
        logger.error("Registry login failed: %s", e)
        raise

    logger.info("Pushing %s to %s", image_tag, settings.registry_host)
    for line in client.images.push(image_tag, stream=True, decode=True):
        yield line


def build_and_push_static_image(
    site_root: Path,
    *,
    image_tag: str,
    spa_mode: bool = False,
    on_progress: Optional[callable] = None,
) -> str:
    """Convenience: build then push, surfacing push progress via callback."""
    build_static_image(site_root, image_tag=image_tag, spa_mode=spa_mode)
    for line in push_image(image_tag):
        if on_progress:
            try:
                on_progress(line)
            except Exception:
                pass
        # Surface errors from the push stream.
        if isinstance(line, dict) and line.get("error"):
            raise DockerException(line["error"])
    return image_tag


def static_image_tag(resource_uuid: str) -> str:
    """Build the registry image tag for a zip-upload static site resource."""
    return f"{settings.registry_host}/simplicloud/static-{resource_uuid}:latest"
