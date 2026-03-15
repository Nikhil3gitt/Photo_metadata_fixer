"""Media-type-specific metadata writing with fallbacks."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import piexif

from utils import set_file_timestamps, unix_to_exif_string, unix_to_iso_string

_COPY_BUFSIZE = 16 * 1024 * 1024  # 16 MB — speeds up large video copies

# ---------------------------------------------------------------------------
# Availability checks for optional external tools (cached after first call)
# ---------------------------------------------------------------------------

_exiftool_available: bool | None = None
_ffmpeg_available: bool | None = None


def _check_exiftool() -> bool:
    global _exiftool_available
    if _exiftool_available is None:
        try:
            subprocess.run(
                ["exiftool", "-ver"],
                capture_output=True,
                timeout=5,
            )
            _exiftool_available = True
        except (FileNotFoundError, subprocess.TimeoutExpired):
            _exiftool_available = False
    return _exiftool_available


def _check_ffmpeg() -> bool:
    global _ffmpeg_available
    if _ffmpeg_available is None:
        try:
            subprocess.run(
                ["ffmpeg", "-version"],
                capture_output=True,
                timeout=5,
            )
            _ffmpeg_available = True
        except (FileNotFoundError, subprocess.TimeoutExpired):
            _ffmpeg_available = False
    return _ffmpeg_available


# ---------------------------------------------------------------------------
# Fast file copy
# ---------------------------------------------------------------------------

def _fast_copy(src: Path, dest: Path) -> None:
    """Copy file with a large buffer and preserve metadata."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    with open(src, "rb") as fsrc, open(dest, "wb") as fdst:
        shutil.copyfileobj(fsrc, fdst, length=_COPY_BUFSIZE)
    shutil.copystat(str(src), str(dest))


# ---------------------------------------------------------------------------
# Writer implementations
# ---------------------------------------------------------------------------


def write_metadata(src: Path, dest: Path, timestamp: int) -> tuple[bool, str]:
    """Copy *src* to *dest*, embed timestamp metadata, and return (success, detail)."""
    _fast_copy(src, dest)

    ext = src.suffix.lower()

    try:
        if ext in {".jpg", ".jpeg", ".tiff", ".tif"}:
            return _write_jpeg_exif(dest, timestamp)
        elif ext in {".heic", ".heif"}:
            return _write_heic(dest, timestamp)
        elif ext == ".png":
            return _write_png(dest, timestamp)
        elif ext in {".mp4", ".mov", ".m4v", ".avi"}:
            return _write_video(dest, timestamp)
        else:
            set_file_timestamps(dest, timestamp)
            return True, "File timestamp updated (unsupported embed format)"
    except Exception as exc:
        set_file_timestamps(dest, timestamp)
        return False, f"Metadata write error: {exc}"


# -- JPEG / TIFF via piexif -------------------------------------------------

def _write_jpeg_exif(dest: Path, timestamp: int) -> tuple[bool, str]:
    exif_date = unix_to_exif_string(timestamp).encode("ascii")

    try:
        exif_dict = piexif.load(str(dest))
    except Exception:
        exif_dict = {"0th": {}, "Exif": {}, "GPS": {}, "1st": {}}

    exif_dict.setdefault("0th", {})[piexif.ImageIFD.DateTime] = exif_date
    exif_dict.setdefault("Exif", {})[piexif.ExifIFD.DateTimeOriginal] = exif_date
    exif_dict["Exif"][piexif.ExifIFD.DateTimeDigitized] = exif_date

    try:
        exif_bytes = piexif.dump(exif_dict)
    except Exception:
        exif_dict = {
            "0th": {piexif.ImageIFD.DateTime: exif_date},
            "Exif": {
                piexif.ExifIFD.DateTimeOriginal: exif_date,
                piexif.ExifIFD.DateTimeDigitized: exif_date,
            },
        }
        exif_bytes = piexif.dump(exif_dict)

    piexif.insert(exif_bytes, str(dest))
    set_file_timestamps(dest, timestamp)
    return True, "EXIF metadata written successfully"


# -- HEIC / HEIF ------------------------------------------------------------

def _write_heic(dest: Path, timestamp: int) -> tuple[bool, str]:
    if _check_exiftool():
        exif_date = unix_to_exif_string(timestamp)
        result = subprocess.run(
            [
                "exiftool",
                "-overwrite_original",
                f"-DateTimeOriginal={exif_date}",
                f"-CreateDate={exif_date}",
                f"-ModifyDate={exif_date}",
                str(dest),
            ],
            capture_output=True,
            text=True,
            timeout=30,
        )
        if result.returncode == 0:
            set_file_timestamps(dest, timestamp)
            return True, "HEIC metadata written via exiftool"
        return False, f"exiftool error: {result.stderr.strip()}"

    set_file_timestamps(dest, timestamp)
    return True, "HEIC: file timestamp updated (exiftool not available for embedded metadata)"


# -- PNG (filesystem fallback) -----------------------------------------------

def _write_png(dest: Path, timestamp: int) -> tuple[bool, str]:
    if _check_exiftool():
        exif_date = unix_to_exif_string(timestamp)
        result = subprocess.run(
            [
                "exiftool",
                "-overwrite_original",
                f"-DateTimeOriginal={exif_date}",
                f"-CreateDate={exif_date}",
                str(dest),
            ],
            capture_output=True,
            text=True,
            timeout=30,
        )
        if result.returncode == 0:
            set_file_timestamps(dest, timestamp)
            return True, "PNG metadata written via exiftool"

    set_file_timestamps(dest, timestamp)
    return True, "PNG: file timestamp updated"


# -- Video -------------------------------------------------------------------

def _write_video(dest: Path, timestamp: int) -> tuple[bool, str]:
    ext = dest.suffix.lower()

    if _check_exiftool():
        exif_date = unix_to_exif_string(timestamp)
        result = subprocess.run(
            [
                "exiftool",
                "-overwrite_original",
                f"-CreateDate={exif_date}",
                f"-ModifyDate={exif_date}",
                f"-MediaCreateDate={exif_date}",
                f"-MediaModifyDate={exif_date}",
                f"-TrackCreateDate={exif_date}",
                f"-TrackModifyDate={exif_date}",
                str(dest),
            ],
            capture_output=True,
            text=True,
            timeout=60,
        )
        if result.returncode == 0:
            set_file_timestamps(dest, timestamp)
            return True, "Video metadata written via exiftool"

    if _check_ffmpeg() and ext in {".mp4", ".mov", ".m4v"}:
        iso_date = unix_to_iso_string(timestamp)
        tmp = dest.with_suffix(f".tmp{dest.suffix}")
        result = subprocess.run(
            [
                "ffmpeg", "-y",
                "-i", str(dest),
                "-c", "copy",
                "-metadata", f"creation_time={iso_date}",
                str(tmp),
            ],
            capture_output=True,
            text=True,
            timeout=120,
        )
        if result.returncode == 0 and tmp.exists():
            tmp.replace(dest)
            set_file_timestamps(dest, timestamp)
            return True, "Video creation_time written via ffmpeg"
        tmp.unlink(missing_ok=True)

    set_file_timestamps(dest, timestamp)
    return True, "Video: file timestamp updated (no external tool available for embedded metadata)"
