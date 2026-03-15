"""Timestamp extraction, file-matching helpers, and reporting utilities."""

from __future__ import annotations

import csv
import json
import os
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

PHOTO_EXTENSIONS = {".jpg", ".jpeg", ".png", ".heic", ".heif", ".tiff", ".tif"}
VIDEO_EXTENSIONS = {".mp4", ".mov", ".m4v", ".avi"}
SUPPORTED_EXTENSIONS = PHOTO_EXTENSIONS | VIDEO_EXTENSIONS

# Album-level JSON files that are never sidecar metadata.
_ALBUM_JSON_NAMES = {"metadata.json", "print-subscriptions.json"}


@dataclass
class ProcessingResult:
    file_name: str
    file_path: str
    success: bool
    issue_type: str = ""
    details: str = ""


@dataclass
class ProcessingSummary:
    processed: int = 0
    pending: int = 0
    issues: list[ProcessingResult] = field(default_factory=list)


def is_supported_media(path: Path) -> bool:
    return path.suffix.lower() in SUPPORTED_EXTENSIONS


def is_photo(path: Path) -> bool:
    return path.suffix.lower() in PHOTO_EXTENSIONS


def is_video(path: Path) -> bool:
    return path.suffix.lower() in VIDEO_EXTENSIONS


def _is_album_json(path: Path) -> bool:
    return path.name.lower() in _ALBUM_JSON_NAMES


# ── Per-directory JSON index (built once, reused for every media file in
#    the same directory) ──────────────────────────────────────────────────

_dir_json_cache: dict[Path, list[Path]] = {}


def _json_files_in_dir(directory: Path) -> list[Path]:
    """Return all .json files in *directory* (cached)."""
    if directory not in _dir_json_cache:
        _dir_json_cache[directory] = sorted(
            p for p in directory.iterdir()
            if p.is_file() and p.suffix.lower() == ".json" and not _is_album_json(p)
        )
    return _dir_json_cache[directory]


def clear_json_cache() -> None:
    """Reset the directory-level JSON cache (call between runs)."""
    _dir_json_cache.clear()


def find_json_sidecar(media_path: Path) -> Optional[Path]:
    """Return the sidecar JSON path for a media file.

    Tries these strategies in order:

    1. ``<name>.supplemental-metadata.json``  (current Google Takeout format)
    2. ``<name>.json``  (older Takeout format)
    3. ``<stem>.json``  (stem-only variant)
    4. Prefix match — any JSON whose name starts with ``<name>.`` and ends
       ``.json``.  Catches Google's truncated filenames, e.g.
       ``IMG_longname.jpeg.supplemental-m.json``.
    5. Sibling stem match — for live-photo pairs like ``20211113_144113.JPG``
       and ``20211113_144113.MP4`` where only one JSON exists.  Looks for any
       JSON starting with ``<stem>.`` (e.g. finds the ``.JPG`` sidecar for
       the ``.MP4`` file).
    6. Title match — open each remaining JSON in the directory and check
       whether its ``title`` field matches the media filename *or* stem.
    """
    parent = media_path.parent
    name = media_path.name          # e.g. 20211113_144113.MP4
    stem = media_path.stem          # e.g. 20211113_144113

    # Strategy 1: full supplemental-metadata name
    candidate = parent / (name + ".supplemental-metadata.json")
    if candidate.is_file():
        return candidate

    # Strategy 2: <name>.json  (older Takeout)
    candidate = parent / (name + ".json")
    if candidate.is_file():
        return candidate

    # Strategy 3: <stem>.json
    candidate = parent / (stem + ".json")
    if candidate.is_file():
        if not _is_album_json(candidate):
            return candidate

    # Strategy 4: prefix match for truncated filenames.
    name_prefix = name + "."
    already_tried = {
        name + ".supplemental-metadata.json",
        name + ".json",
        stem + ".json",
    }
    for jp in _json_files_in_dir(parent):
        if jp.name in already_tried:
            continue
        if jp.name.startswith(name_prefix):
            return jp

    # Strategy 5: sibling stem match — handles live-photo pairs where a JPG
    # and MP4 share the same stem but only one JSON sidecar exists.  E.g.
    # 20211113_144113.JPG.supplemental-metadata.json is also valid for
    # 20211113_144113.MP4.
    stem_prefix = stem + "."
    for jp in _json_files_in_dir(parent):
        if jp.name in already_tried:
            continue
        if jp.name.startswith(stem_prefix):
            return jp

    # Strategy 6: title field match — read JSON files in the directory and
    # check whether their "title" value matches the media filename or stem.
    for jp in _json_files_in_dir(parent):
        if jp.name in already_tried:
            continue
        try:
            with open(jp, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            title = data.get("title", "") if isinstance(data, dict) else ""
            if title == name or _stem_of(title) == stem:
                return jp
        except (json.JSONDecodeError, OSError):
            continue

    return None


def _stem_of(filename: str) -> str:
    """Return the stem (name without final extension) of a filename string."""
    dot = filename.rfind(".")
    return filename[:dot] if dot > 0 else filename


def extract_timestamp(json_path: Path) -> tuple[Optional[int], str]:
    """Read a Google Takeout JSON sidecar and return ``(timestamp, error_hint)``.

    *timestamp* is an ``int`` on success or ``None`` on failure.
    *error_hint* is ``""`` on success, ``"Invalid JSON"`` when the file cannot
    be parsed, or ``"Missing Timestamp"`` when no usable timestamp exists.

    Priority: photoTakenTime > creationTime.
    """
    try:
        with open(json_path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
    except (json.JSONDecodeError, OSError):
        return None, "Invalid JSON"

    for key in ("photoTakenTime", "creationTime"):
        block = data.get(key)
        if isinstance(block, dict):
            raw = block.get("timestamp")
            if raw is not None:
                try:
                    ts = int(raw)
                    if ts > 0:
                        return ts, ""
                except (ValueError, TypeError):
                    continue
    return None, "Missing Timestamp"


def unix_to_exif_string(timestamp: int) -> str:
    """Convert a Unix timestamp to EXIF datetime string ``YYYY:MM:DD HH:MM:SS``."""
    dt = datetime.fromtimestamp(timestamp, tz=timezone.utc)
    return dt.strftime("%Y:%m:%d %H:%M:%S")


def unix_to_iso_string(timestamp: int) -> str:
    """Convert a Unix timestamp to ISO-8601 string for video metadata."""
    dt = datetime.fromtimestamp(timestamp, tz=timezone.utc)
    return dt.strftime("%Y-%m-%dT%H:%M:%S.000000Z")


def set_file_timestamps(path: Path, timestamp: int) -> None:
    """Set both access and modification times on a file."""
    os.utime(str(path), (timestamp, timestamp))


def generate_csv_report(pending_dir: Path, issues: list[ProcessingResult]) -> Path:
    """Write processing_summary.csv into *pending_dir* and return its path."""
    pending_dir.mkdir(parents=True, exist_ok=True)
    report_path = pending_dir / "processing_summary.csv"
    with open(report_path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["File Name", "File Path", "Issue Type", "Details"])
        for r in issues:
            writer.writerow([r.file_name, r.file_path, r.issue_type, r.details])
    return report_path
