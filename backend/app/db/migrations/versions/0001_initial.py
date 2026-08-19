"""Initial schema: users, projects, resources, deployments.

Revision ID: 0001_initial
Revises:
Create Date: 2026-07-25
"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001_initial"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("google_sub", sa.Text, unique=True, nullable=False),
        sa.Column("email", sa.Text, nullable=False),
        sa.Column("name", sa.Text, nullable=True),
        sa.Column("avatar_url", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_users_google_sub", "users", ["google_sub"], unique=True)

    op.create_table(
        "projects",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.Text, nullable=False),
        sa.Column("coolify_project_uuid", sa.Text, nullable=True),
        sa.Column("coolify_environment_name", sa.Text, nullable=False, server_default="production"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    op.create_table(
        "resources",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("type", sa.Enum("static_site_git", "static_site_zip", "app_service", "postgres_db", "blob_storage", name="resourcetype"), nullable=False),
        sa.Column("name", sa.Text, nullable=False),
        sa.Column("coolify_resource_uuid", sa.Text, nullable=True),
        sa.Column("coolify_resource_kind", sa.Text, nullable=True),
        sa.Column("domain", sa.Text, nullable=True),
        sa.Column("status", sa.Enum("creating", "running", "stopped", "failed", "deleting", name="resourcestatus"), nullable=False, server_default="creating"),
        sa.Column("config", postgresql.JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_resources_coolify_resource_uuid", "resources", ["coolify_resource_uuid"])

    op.create_table(
        "deployments",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("resource_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("resources.id", ondelete="CASCADE"), nullable=False),
        sa.Column("coolify_deployment_uuid", sa.Text, nullable=True),
        sa.Column("status", sa.Enum("queued", "in_progress", "success", "failed", name="deploymentstatus"), nullable=False, server_default="queued"),
        sa.Column("triggered_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_deployments_coolify_deployment_uuid", "deployments", ["coolify_deployment_uuid"])


def downgrade() -> None:
    op.drop_table("deployments")
    op.drop_table("resources")
    op.drop_table("projects")
    op.drop_table("users")
    op.execute("DROP TYPE IF EXISTS resourcetype")
    op.execute("DROP TYPE IF EXISTS resourcestatus")
    op.execute("DROP TYPE IF EXISTS deploymentstatus")
