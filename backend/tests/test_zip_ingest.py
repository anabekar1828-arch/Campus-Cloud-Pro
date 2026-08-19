"""Tests for the secure zip extraction module (§12).

These guards are MANDATORY security controls, not nice-to-haves. We test them
before anything else in the zip-upload phase.
"""
from __future__ import annotations

import io
import zipfile
from pathlib import Path

import pytest
from fastapi import HTTPException

from app.builder.zip_ingest import (
    extract_zip,
    find_index_html,
    secure_extract_zip,
    unwrap_single_top_folder,
    validate_zip,
)


def _make_zip(entries: list[tuple[str, bytes]]) -> bytes:
    """Build an in-memory zip from (name, content) pairs."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, content in entries:
            zf.writestr(name, content)
    return buf.getvalue()


def _write_zip(tmp_path: Path, data: bytes) -> Path:
    p = tmp_path / "test.zip"
    p.write_bytes(data)
    return p


def test_valid_zip_extracts(tmp_path: Path):
    zip_data = _make_zip([("index.html", b"<h1>hi</h1>"), ("style.css", b"body{}")])
    zip_path = _write_zip(tmp_path, zip_data)
    target = tmp_path / "out"
    validate_zip(zip_path, target)
    extract_zip(zip_path, target)
    assert (target / "index.html").read_text() == "<h1>hi</h1>"
    assert (target / "style.css").read_text() == "body{}"


def test_zip_slip_absolute_path_rejected(tmp_path: Path):
    zip_data = _make_zip([("/etc/passwd", b"evil")])
    zip_path = _write_zip(tmp_path, zip_data)
    target = tmp_path / "out"
    with pytest.raises(HTTPException) as exc:
        validate_zip(zip_path, target)
    assert "absolute path" in exc.value.detail


def test_zip_slip_dotdot_rejected(tmp_path: Path):
    zip_data = _make_zip([("../../etc/cron.d/x", b"evil")])
    zip_path = _write_zip(tmp_path, zip_data)
    target = tmp_path / "out"
    with pytest.raises(HTTPException) as exc:
        validate_zip(zip_path, target)
    assert ".." in exc.value.detail or "escapes" in exc.value.detail


def test_zip_bomb_size_rejected(tmp_path: Path, monkeypatch):
    # Override the cap to a tiny value for the test.
    monkeypatch.setattr("app.core.config.settings.max_zip_uncompressed_mb", 1)
    # One 2MB entry > 1MB cap.
    big = b"0" * (2 * 1024 * 1024)
    zip_data = _make_zip([("big.txt", big)])
    zip_path = _write_zip(tmp_path, zip_data)
    target = tmp_path / "out"
    with pytest.raises(HTTPException) as exc:
        validate_zip(zip_path, target)
    assert "exceeds the cap" in exc.value.detail


def test_too_many_entries_rejected(tmp_path: Path, monkeypatch):
    monkeypatch.setattr("app.core.config.settings.max_zip_entries", 5)
    entries = [(f"f{i}.txt", b"x") for i in range(10)]
    zip_data = _make_zip(entries)
    zip_path = _write_zip(tmp_path, zip_data)
    target = tmp_path / "out"
    with pytest.raises(HTTPException) as exc:
        validate_zip(zip_path, target)
    assert "too many entries" in exc.value.detail


def test_unwrap_single_top_folder(tmp_path: Path):
    zip_data = _make_zip([("myproject/index.html", b"x"), ("myproject/app.js", b"y")])
    zip_path = _write_zip(tmp_path, zip_data)
    work = tmp_path / "work"
    site_root, _ = secure_extract_zip(zip_path, work)
    assert site_root.name == "myproject"
    assert find_index_html(site_root) is not None


def test_no_index_html_rejected(tmp_path: Path):
    zip_data = _make_zip([("readme.txt", b"no site here")])
    zip_path = _write_zip(tmp_path, zip_data)
    work = tmp_path / "work"
    with pytest.raises(HTTPException) as exc:
        secure_extract_zip(zip_path, work)
    assert "index.html" in exc.value.detail


def test_macos_metadata_ignored_in_unwrap(tmp_path: Path):
    # A zip with __MACOSX junk + a single real top folder should still unwrap.
    zip_data = _make_zip([
        ("myproject/index.html", b"x"),
        ("__MACOSX/myproject/.stuff", b"junk"),
        (".DS_Store", b"junk"),
    ])
    zip_path = _write_zip(tmp_path, zip_data)
    work = tmp_path / "work"
    site_root, _ = secure_extract_zip(zip_path, work)
    assert site_root.name == "myproject"
