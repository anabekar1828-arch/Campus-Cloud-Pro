"""Background status poller: polls Coolify for in-flight deployments and updates
our DB rows. Run as a background task on FastAPI startup (§16).

Frontend polls our own GET /resources/{id} — no websockets needed for v1.
"""
from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone

from sqlalchemy import select

from app.coolify.client import CoolifyClient
from app.db.models import Deployment, DeploymentStatus, Resource, ResourceStatus
from app.db.session import AsyncSessionLocal

logger = logging.getLogger(__name__)

POLL_INTERVAL_SECONDS = 5
TERMINAL_STATUSES = {DeploymentStatus.success, DeploymentStatus.failed}

# Map Coolify deployment status strings to our enum.
STATUS_MAP = {
    "success": DeploymentStatus.success,
    "finished": DeploymentStatus.success,
    "failed": DeploymentStatus.failed,
    "error": DeploymentStatus.failed,
    "in_progress": DeploymentStatus.in_progress,
    "in_progress": DeploymentStatus.in_progress,
    "queued": DeploymentStatus.queued,
    "pending": DeploymentStatus.queued,
}


async def _poll_once() -> None:
    """Poll all non-terminal deployments and update their status."""
    async with AsyncSessionLocal() as db:
        res = await db.execute(
            select(Deployment).where(Deployment.status.notin_(TERMINAL_STATUSES)).limit(100)
        )
        deployments = res.scalars().all()
        if not deployments:
            return

        coolify = CoolifyClient()
        try:
            for dep in deployments:
                if not dep.coolify_deployment_uuid:
                    continue
                try:
                    info = await coolify.get_deployment(dep.coolify_deployment_uuid)
                except Exception as e:
                    logger.warning("Failed to poll deployment %s: %s", dep.coolify_deployment_uuid, e)
                    continue
                raw = (info.get("status") or "").lower()
                new_status = STATUS_MAP.get(raw)
                if new_status and new_status != dep.status:
                    dep.status = new_status
                    if new_status in TERMINAL_STATUSES and not dep.finished_at:
                        dep.finished_at = datetime.now(timezone.utc)
                    # Update the resource's status too.
                    if dep.resource_id:
                        res2 = await db.get(Resource, dep.resource_id)
                        if res2:
                            if new_status == DeploymentStatus.success:
                                res2.status = ResourceStatus.running
                            elif new_status == DeploymentStatus.failed:
                                res2.status = ResourceStatus.failed
            await db.commit()
        finally:
            await coolify.aclose()


async def run_status_poller() -> None:
    """Long-running loop. Intended to be awaited as a background task."""
    logger.info("Status poller started (interval=%ss)", POLL_INTERVAL_SECONDS)
    while True:
        try:
            await _poll_once()
        except Exception as e:
            logger.exception("Status poller iteration failed: %s", e)
        await asyncio.sleep(POLL_INTERVAL_SECONDS)
