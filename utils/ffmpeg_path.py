"""Locate the FFmpeg binary for the current platform / packaging mode."""

from __future__ import annotations

import os
import sys
from pathlib import Path


def _bundle_root() -> Path:
    """Return the directory that contains `bin/` (dev or PyInstaller)."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)  # type: ignore[attr-defined]
    return Path(__file__).resolve().parent.parent


def get_ffmpeg_path() -> str:
    """
    Resolve FFmpeg path.

    Priority:
    1. OPTIMEDIA_FFMPEG env override
    2. Bundled bin/ffmpeg(.exe)
    3. ffmpeg on PATH
    """
    env = os.environ.get("OPTIMEDIA_FFMPEG")
    if env and Path(env).is_file():
        return str(Path(env).resolve())

    root = _bundle_root()
    name = "ffmpeg.exe" if sys.platform.startswith("win") else "ffmpeg"
    bundled = root / "bin" / name
    if bundled.is_file():
        return str(bundled.resolve())

    # Fallback: system PATH
    from shutil import which

    found = which("ffmpeg")
    if found:
        return found

    raise FileNotFoundError(
        f"FFmpeg not found. Place `{name}` under `{root / 'bin'}` "
        "or set OPTIMEDIA_FFMPEG / install ffmpeg on PATH."
    )
