"""Domain generation and small shared helpers for Coolify provisioning."""
from __future__ import annotations

import secrets
import string
import uuid


def random_slug(length: int = 4) -> str:
    alphabet = string.ascii_lowercase + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(length))


def generate_subdomain(name: str, resource_id: uuid.UUID) -> str:
    """Build a subdomain like `https://myapp-x7f2a.{root_domain}`.

    The root_domain is the Coolify server's wildcard domain (e.g. cloud.itsyahya.me).
    We rely on Coolify's autogenerate_domain=true by default, but expose this for
    cases where we want to set the domain explicitly (e.g. zip-upload static sites
    where we set domains on the dockerimage app).

    Coolify requires the domain to include the scheme (https://).
    """
    from app.core.config import settings

    safe = "".join(c if c.isalnum() else "-" for c in name.lower()).strip("-") or "app"
    slug = random_slug(4)
    return f"https://{safe}-{slug}.{settings.root_domain}"


def generate_password(length: int = 32) -> str:
    """Cryptographically strong URL-safe password."""
    return secrets.token_urlsafe(length)


def generate_username(prefix: str = "user") -> str:
    # Postgres/MinIO usernames are restricted to alphanumerics + underscore.
    # Avoid hyphens (rejected by Coolify's postgres_user validation).
    return f"{prefix}_{random_slug(6)}"


def generate_db_name(prefix: str = "db") -> str:
    return f"{prefix}_{random_slug(6)}"
