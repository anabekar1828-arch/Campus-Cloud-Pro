"""Unit tests for pure helpers: domain generation, credential generation, JWT."""
from __future__ import annotations

import re
import time
import uuid

import pytest
from jose import jwt

from app.core.config import settings
from app.core.security import create_session_token, decode_session_token
from app.coolify.helpers import (
    generate_db_name,
    generate_password,
    generate_subdomain,
    generate_username,
    random_slug,
)


# --- random_slug ---
def test_random_slug_length_and_alphabet():
    slug = random_slug(8)
    assert len(slug) == 8
    assert re.fullmatch(r"[a-z0-9]+", slug)


def test_random_slug_uniqueness():
    slugs = {random_slug(6) for _ in range(200)}
    # Extremely unlikely to collide with 36^6 space.
    assert len(slugs) == 200


# --- generate_subdomain ---
def test_generate_subdomain_format():
    sub = generate_subdomain("My App", uuid.uuid4())
    assert sub.startswith("https://")
    assert sub.endswith(f".{settings.root_domain}")


def test_generate_subdomain_sanitizes_name():
    sub = generate_subdomain("My App!! With Spaces", uuid.uuid4())
    # Non-alphanumeric chars become hyphens.
    body = sub.removeprefix("https://").removesuffix(f".{settings.root_domain}")
    assert " " not in body
    assert "!" not in body
    assert re.fullmatch(r"[a-z0-9-]+", body)


def test_generate_subdomain_empty_name_falls_back_to_app():
    sub = generate_subdomain("!!!", uuid.uuid4())
    body = sub.removeprefix("https://").removesuffix(f".{settings.root_domain}")
    assert body.startswith("app-")


# --- generate_password ---
def test_generate_password_is_url_safe_and_lengthy():
    pw = generate_password(32)
    assert len(pw) >= 32  # token_urlsafe may produce slightly more
    assert re.fullmatch(r"[A-Za-z0-9_-]+", pw)


def test_generate_password_uniqueness():
    pws = {generate_password(16) for _ in range(50)}
    assert len(pws) == 50


# --- generate_username ---
def test_generate_username_format():
    u = generate_username("user")
    assert u.startswith("user_")
    assert re.fullmatch(r"user_[a-z0-9]+", u)


def test_generate_username_no_hyphens():
    # Postgres/MinIO reject hyphens in usernames.
    for _ in range(50):
        assert "-" not in generate_username("pg")


def test_generate_username_default_prefix_is_not_pg():
    # Postgres reserves the pg_ prefix for its own roles, so the default
    # prefix must NOT be "pg".
    for _ in range(50):
        u = generate_username()
        assert not u.startswith("pg_")
        assert u.startswith("user_")


# --- generate_db_name ---
def test_generate_db_name_format():
    n = generate_db_name("appdb")
    assert n.startswith("appdb_")
    assert re.fullmatch(r"appdb_[a-z0-9]+", n)


# --- JWT session tokens ---
def test_create_and_decode_session_token_roundtrip():
    user_id = uuid.uuid4()
    token = create_session_token(user_id)
    payload = decode_session_token(token)
    assert payload["sub"] == str(user_id)
    assert payload["type"] == "session"
    assert "iat" in payload and "exp" in payload


def test_session_token_expiry_is_in_the_future():
    user_id = uuid.uuid4()
    token = create_session_token(user_id)
    payload = decode_session_token(token)
    assert payload["exp"] > payload["iat"]
    assert payload["exp"] - payload["iat"] == settings.session_ttl_seconds


def test_decode_session_token_rejects_garbage():
    from fastapi import HTTPException

    with pytest.raises(HTTPException) as exc:
        decode_session_token("not-a-real-token")
    assert exc.value.status_code == 401


def test_decode_session_token_rejects_wrong_secret():
    user_id = uuid.uuid4()
    # Sign with a different secret.
    bad_token = jwt.encode(
        {"sub": str(user_id), "type": "session", "exp": int(time.time()) + 3600},
        "wrong-secret",
        algorithm=settings.jwt_algorithm,
    )
    from fastapi import HTTPException

    with pytest.raises(HTTPException) as exc:
        decode_session_token(bad_token)
    assert exc.value.status_code == 401


def test_decode_session_token_rejects_expired():
    user_id = uuid.uuid4()
    # Issue a token that expired an hour ago.
    now = int(time.time())
    expired = jwt.encode(
        {"sub": str(user_id), "type": "session", "iat": now - 7200, "exp": now - 3600},
        settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
    )
    from fastapi import HTTPException

    with pytest.raises(HTTPException) as exc:
        decode_session_token(expired)
    assert exc.value.status_code == 401
