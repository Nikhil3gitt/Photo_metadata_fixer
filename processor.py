"""Recursive folder scanning, JSON matching, processing dispatch, and summary generation."""

from __future__ import annotations

import os
import shutil
from pathlib import Path
from typing import Callable

from metadata_writer import write_metadata
from utils import (
    ProcessingResult,
    ProcessingSummary,
    SUPPORTED_EXTENSIONS,
    clear_json_cache,
    extract_timestamp,
    find_json_sidecar,
    generate_csv_report,
)


def collect_media_files(root: Path) -> list[Path]:
    """Single-pass scan using os.walk — much faster than rglob for large trees."""
    media: list[Path] = []
    root_str = str(root)
    for dirpath, _dirnames, filenames in os.walk(root_str):
        for fname in filenames:
            ext_lower = os.path.splitext(fname)[1].lower()
            if ext_lower in SUPPORTED_EXTENSIONS:
                media.append(Path(dirpath) / fname)
    media.sort()
    return media


def _relative_dest(media_path: Path, input_root: Path, output_root: Path) -> Path:
    rel = media_path.relative_to(input_root)
    return output_root / rel


def process_folder(
    input_root: Path,
    *,
    log: Callable[[str], None] | None = None,
    progress: Callable[[int, int], None] | None = None,
    cancel_flag: Callable[[], bool] | None = None,
) -> ProcessingSummary:
    """Process every supported media file under *input_root*."""
    if log is None:
        log = lambda msg: None
    if progress is None:
        progress = lambda cur, tot: None
    if cancel_flag is None:
        cancel_flag = lambda: False

    parent = input_root.parent
    processed_root = parent / (input_root.name + "_processed")
    pending_root = parent / (input_root.name + "_pending")
    processed_root.mkdir(parents=True, exist_ok=True)

    summary = ProcessingSummary()
    clear_json_cache()

    log("Scanning folder...")
    media_files = collect_media_files(input_root)
    total = len(media_files)
    log(f"Found {total} supported media files.")

    for current, media_path in enumerate(media_files, 1):
        if cancel_flag():
            log("Processing cancelled by user.")
            break

        progress(current, total)
        log(f"Processing {media_path.name}")

        result = _process_single(media_path, input_root, processed_root, pending_root, log)

        if result.success:
            summary.processed += 1
        else:
            summary.pending += 1
            summary.issues.append(result)

    if summary.issues:
        report = generate_csv_report(pending_root, summary.issues)
        log(f"Summary report written to {report}")

    log(
        f"Processing complete. {summary.processed} files processed, "
        f"{summary.pending} pending."
    )
    return summary


def _process_single(
    media_path: Path,
    input_root: Path,
    processed_root: Path,
    pending_root: Path,
    log: Callable[[str], None],
) -> ProcessingResult:
    """Handle one media file end-to-end."""
    result = ProcessingResult(
        file_name=media_path.name,
        file_path=str(media_path.relative_to(input_root)),
        success=False,
    )

    # 1. Find sidecar JSON
    json_path = find_json_sidecar(media_path)
    if json_path is None:
        result.issue_type = "Missing JSON"
        result.details = "No metadata file found"
        log(f"  Error: Missing JSON for {media_path.name}")
        _copy_to_pending(media_path, input_root, pending_root)
        return result

    # 2. Extract timestamp (returns (ts, error_hint) to avoid re-reading JSON)
    ts, error_hint = extract_timestamp(json_path)
    if ts is None:
        result.issue_type = error_hint
        result.details = (
            "JSON file could not be parsed"
            if error_hint == "Invalid JSON"
            else "JSON present but no valid timestamp found"
        )
        log(f"  Error: {result.issue_type} for {media_path.name}")
        _copy_to_pending(media_path, input_root, pending_root)
        return result

    # 3. Write metadata into a copy in processed_root
    dest = _relative_dest(media_path, input_root, processed_root)
    try:
        success, detail = write_metadata(media_path, dest, ts)
    except Exception as exc:
        success = False
        detail = str(exc)

    if success:
        result.success = True
        result.details = detail
        log(f"  Metadata written successfully")
    else:
        result.issue_type = "Metadata Write Error"
        result.details = detail
        log(f"  Error: {detail}")
        dest.unlink(missing_ok=True)
        _copy_to_pending(media_path, input_root, pending_root)

    return result


def _copy_to_pending(media_path: Path, input_root: Path, pending_root: Path) -> None:
    dest = _relative_dest(media_path, input_root, pending_root)
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(str(media_path), str(dest))
