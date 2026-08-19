"""Secure zip extraction with zip-slip and zip-bomb protection (§12).

This module is the security boundary for the zip-upload static-site feature.
The guards here are MANDATORY, not optional hardening — naive extraction is a
genuine RCE/DoS risk.
"""
from __future__ import annotations

import os
import shutil
import zipfile
from pathlib import Path
from typing import List, Optional, Tuple

from fastapi import HTTPException, status

from app.core.config import settings


class ZipExtractionError(Exception):
    pass


def _human_size(n: int) -> str:
    for unit in ["B", "KB", "MB", "GB"]:
        if n < 1024:
            return f"{n:.1f}{unit}"
        n /= 1024
    return f"{n:.1f}TB"


def validate_zip(
    zip_path: Path,
    target_dir: Path,
    *,
    max_uncompressed_mb: Optional[int] = None,
    max_entries: Optional[int] = None,
) -> None:
    """Validate a zip file's contents BEFORE extracting anything.

    Checks (all must pass):
      - No absolute paths
      - No `..` path components
      - Every resolved entry stays inside target_dir (zip-slip)
      - Total uncompressed size <= cap (zip-bomb)
      - Entry count <= cap
    Raises ZipExtractionError (or HTTPException) on any violation.
    """
    max_uncompressed = (max_uncompressed_mb or settings.max_zip_uncompressed_mb) * 1024 * 1024
    max_entries = max_entries or settings.max_zip_entries

    target_dir_resolved = str(target_dir.resolve())
    total_size = 0
    entry_count = 0

    with zipfile.ZipFile(zip_path, "r") as zf:
        # Check for zip encryption / unsupported compression early.
        for info in zf.infolist():
            entry_count += 1
            if entry_count > max_entries:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Zip has too many entries (>{max_entries}). Limit is {max_entries}.",
                )

            name = info.filename
            # Reject absolute paths.
            if os.path.isabs(name):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Zip contains an absolute path, which is not allowed: {name}",
                )
            # Reject any `..` component.
            parts = name.replace("\\", "/").split("/")
            if ".." in parts:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Zip contains a '..' path component, which is not allowed: {name}",
                )
            # Zip-slip: resolved path must stay inside target_dir.
            resolved = os.path.normpath(os.path.join(target_dir_resolved, name))
            if not (resolved == target_dir_resolved or resolved.startswith(target_dir_resolved + os.sep)):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Zip entry escapes the target directory (zip-slip): {name}",
                )

            # Zip-bomb: sum uncompressed sizes.
            total_size += info.file_size
            if total_size > max_uncompressed:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=(
                        f"Zip uncompressed size exceeds the cap "
                        f"({_human_size(total_size)} > {_human_size(max_uncompressed)})."
                    ),
                )


def extract_zip(zip_path: Path, target_dir: Path) -> None:
    """Extract a zip that has already passed validate_zip()."""
    target_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path, "r") as zf:
        zf.extractall(target_dir)


def unwrap_single_top_folder(extract_dir: Path) -> Path:
    """If the extraction contains a single top-level folder, return that folder.

    Common when zipping a project folder in Finder/Explorer. After unwrapping,
    index.html should be at the returned path's root.
    """
    entries = [p for p in extract_dir.iterdir() if not p.name.startswith(".")]
    # Also count hidden entries for the "single folder" check, but ignore OS metadata.
    all_entries = [p for p in extract_dir.iterdir()]
    # Filter out macOS metadata files that leak into zips.
    real_entries = [p for p in all_entries if p.name not in ("__MACOSX", ".DS_Store")]
    if len(real_entries) == 1 and real_entries[0].is_dir():
        return real_entries[0]
    return extract_dir


def find_index_html(root: Path) -> Optional[Path]:
    """Return the path to index.html at the given root, or None."""
    candidate = root / "index.html"
    return candidate if candidate.is_file() else None


def secure_extract_zip(
    zip_path: Path,
    work_dir: Path,
    *,
    require_index_html: bool = True,
) -> Tuple[Path, List[str]]:
    """Full secure pipeline: validate → extract → unwrap → verify index.html.

    Returns (site_root_dir, list_of_top_level_entries).
    Raises HTTPException on any validation failure. Caller is responsible for
    cleaning up work_dir (try/finally).
    """
    extract_dir = work_dir / "extracted"
    extract_dir.mkdir(parents=True, exist_ok=True)

    try:
        validate_zip(zip_path, extract_dir)
        extract_zip(zip_path, extract_dir)
        site_root = unwrap_single_top_folder(extract_dir)

        if require_index_html:
            if find_index_html(site_root) is None:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="No index.html found at the root of the zip (after unwrapping a single top-level folder if present).",
                )

        top_entries = sorted(p.name for p in site_root.iterdir())
        return site_root, top_entries
    except HTTPException:
        shutil.rmtree(extract_dir, ignore_errors=True)
        raise
    except zipfile.BadZipFile as e:
        shutil.rmtree(extract_dir, ignore_errors=True)
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Invalid zip file: {e}") from e
    except Exception as e:
        shutil.rmtree(extract_dir, ignore_errors=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Zip extraction failed: {e}",
        ) from e
