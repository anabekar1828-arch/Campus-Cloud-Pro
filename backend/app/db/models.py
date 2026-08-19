"""SQLAlchemy ORM models for the platform's own metadata DB."""
from __future__ import annotations

import enum
import uuid
from datetime import datetime
from typing import Any, Dict, Optional

from sqlalchemy import (
    JSON,
    DateTime,
    Enum,
    ForeignKey,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class ResourceType(str, enum.Enum):
    static_site_git = "static_site_git"
    static_site_zip = "static_site_zip"
    app_service = "app_service"
    postgres_db = "postgres_db"
    blob_storage = "blob_storage"


class ResourceStatus(str, enum.Enum):
    creating = "creating"
    running = "running"
    stopped = "stopped"
    failed = "failed"
    deleting = "deleting"


class DeploymentStatus(str, enum.Enum):
    queued = "queued"
    in_progress = "in_progress"
    success = "success"
    failed = "failed"


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    google_sub: Mapped[str] = mapped_column(Text, unique=True, index=True)
    email: Mapped[str] = mapped_column(Text, nullable=False)
    name: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    avatar_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    projects: Mapped[list["Project"]] = relationship(back_populates="user", cascade="all, delete-orphan")


class Project(Base):
    __tablename__ = "projects"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    coolify_project_uuid: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    coolify_environment_name: Mapped[str] = mapped_column(Text, nullable=False, default="production")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    user: Mapped[User] = relationship(back_populates="projects")
    resources: Mapped[list["Resource"]] = relationship(back_populates="project", cascade="all, delete-orphan")


class Resource(Base):
    __tablename__ = "resources"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    project_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    type: Mapped[ResourceType] = mapped_column(Enum(ResourceType), nullable=False)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    coolify_resource_uuid: Mapped[Optional[str]] = mapped_column(Text, nullable=True, index=True)
    coolify_resource_kind: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # "application" | "database" | "service"
    domain: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[ResourceStatus] = mapped_column(Enum(ResourceStatus), nullable=False, default=ResourceStatus.creating)
    config: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    project: Mapped[Project] = relationship(back_populates="resources")
    deployments: Mapped[list["Deployment"]] = relationship(back_populates="resource", cascade="all, delete-orphan")


class Deployment(Base):
    __tablename__ = "deployments"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    resource_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("resources.id", ondelete="CASCADE"), nullable=False)
    coolify_deployment_uuid: Mapped[Optional[str]] = mapped_column(Text, nullable=True, index=True)
    status: Mapped[DeploymentStatus] = mapped_column(Enum(DeploymentStatus), nullable=False, default=DeploymentStatus.queued)
    triggered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    finished_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    resource: Mapped[Resource] = relationship(back_populates="deployments")
