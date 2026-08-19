"""FastAPI application entrypoint."""
from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import (
    routes_app_services,
    routes_auth,
    routes_databases,
    routes_deployments,
    routes_projects,
    routes_resources,
    routes_static_sites,
    routes_storage,
)
from app.core.config import settings
from app.workers.status_poller import run_status_poller

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s [%(name)s] %(message)s")
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("CampusCloud Pro backend starting up")
    poller_task = asyncio.create_task(run_status_poller())
    try:
        yield
    finally:
        poller_task.cancel()
        try:
            await poller_task
        except asyncio.CancelledError:
            pass
        logger.info("CampusCloud Pro backend shutting down")


app = FastAPI(
    title="CampusCloud Pro API",
    version="0.1.0",
    description="Provision resources (static sites, app services, Postgres, blob storage) on Coolify.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routes
app.include_router(routes_auth.router)
app.include_router(routes_projects.router)
app.include_router(routes_resources.router)
app.include_router(routes_app_services.router)
app.include_router(routes_static_sites.router)
app.include_router(routes_databases.router)
app.include_router(routes_storage.router)
app.include_router(routes_deployments.router)


@app.get("/health", tags=["health"])
async def health():
    return {"ok": True}
