"""Pydantic schemas for API request/response validation."""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.db.models import DeploymentStatus, ResourceStatus, ResourceType


# --- Auth ---
class GoogleLoginRequest(BaseModel):
    credential: str = Field(..., description="Google ID token (JWT) from GIS <GoogleLogin>")


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    email: EmailStr
    name: Optional[str] = None
    avatar_url: Optional[str] = None
    created_at: datetime


class AuthStatus(BaseModel):
    authenticated: bool
    user: Optional[UserOut] = None


# --- Projects ---
class ProjectCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    coolify_environment_name: str = Field("production", max_length=100)


class ProjectOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    name: str
    coolify_environment_name: str
    created_at: datetime
    resource_count: int = 0


# --- Resources (shared) ---
class ResourceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    project_id: uuid.UUID
    type: ResourceType
    name: str
    coolify_resource_uuid: Optional[str] = None
    coolify_resource_kind: Optional[str] = None
    domain: Optional[str] = None
    status: ResourceStatus
    config: Optional[Dict[str, Any]] = None
    created_at: datetime
    updated_at: datetime


class ResourceWithCredentials(ResourceOut):
    """Returned once at creation time, includes sensitive credentials in config."""
    pass


# --- App Service ---
class EnvVarIn(BaseModel):
    key: str = Field(..., min_length=1, max_length=200)
    value: str = Field("", max_length=20000)


class AppServiceCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    image_name: str = Field(..., description="Docker image reference, e.g. nginx or registry.../myapp")
    image_tag: str = Field("latest")
    ports_exposes: str = Field("80", description="Container internal port(s), comma-separated")
    env_vars: List[EnvVarIn] = Field(default_factory=list)
    custom_domain: Optional[str] = None


# --- Static Site (git) ---
class StaticSiteGitCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    git_repository: str = Field(..., description="Git repo URL, e.g. https://github.com/user/repo")
    git_branch: str = Field("main")
    publish_directory: Optional[str] = Field(None, description="e.g. dist or build, if a build step is needed")
    is_spa: bool = False
    custom_domain: Optional[str] = None


# --- Static Site (zip) ---
class StaticSiteZipCreate(BaseModel):
    """Metadata sent alongside the zip file as form fields."""
    name: str = Field(..., min_length=1, max_length=100)
    spa_mode: bool = False
    custom_domain: Optional[str] = None


# --- Postgres DB ---
class PostgresCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    public_port: Optional[int] = Field(None, ge=9000, le=9100, description="Optional fixed public port; auto-assigned if omitted")


class PostgresCredentials(BaseModel):
    connection_string: str
    user: str
    password: str
    db: str
    host: str
    port: Optional[int] = None


# --- Blob Storage ---
class StorageCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    custom_domain: Optional[str] = None


class StorageCredentials(BaseModel):
    endpoint: str
    access_key: str
    secret_key: str


# --- Lifecycle ---
class LifecycleAction(BaseModel):
    action: str = Field(..., description="start | stop | restart | redeploy")


class DeployRequest(BaseModel):
    force: bool = False


# --- Env vars ---
class EnvVarOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    key: str
    value: str
    is_shown_once: Optional[bool] = None


# --- Deployments ---
class DeploymentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    resource_id: uuid.UUID
    coolify_deployment_uuid: Optional[str] = None
    status: DeploymentStatus
    triggered_at: datetime
    finished_at: Optional[datetime] = None


# --- Custom domain ---
class CustomDomainRequest(BaseModel):
    domain: str = Field(..., min_length=1, max_length=253)
