"""Shared helpers for OptiMedia."""

from .ffmpeg_path import get_ffmpeg_path
from .logger import JsonLogger, emit
from .paths import DEFAULT_OUTPUT_DIR, collect_files, ensure_dir, resolve_output_path

__all__ = [
    "DEFAULT_OUTPUT_DIR",
    "JsonLogger",
    "collect_files",
    "emit",
    "ensure_dir",
    "get_ffmpeg_path",
    "resolve_output_path",
]
