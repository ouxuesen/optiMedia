"""Path helpers: default output dir, batch file collection, 另存 naming."""

from __future__ import annotations

from pathlib import Path
from typing import Iterable, List, Sequence

DEFAULT_OUTPUT_DIR = Path("output")

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff", ".webp"}
VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".avi", ".m4v", ".webm", ".flv", ".wmv"}


def ensure_dir(path: Path | str) -> Path:
    p = Path(path)
    p.mkdir(parents=True, exist_ok=True)
    return p


def collect_files(
    inputs: Sequence[str] | str,
    *,
    extensions: Iterable[str],
    recursive: bool = True,
) -> List[Path]:
    """Collect files from paths / directories matching extensions."""
    if isinstance(inputs, str):
        raw = [inputs]
    else:
        raw = list(inputs)

    exts = {e.lower() if e.startswith(".") else f".{e.lower()}" for e in extensions}
    results: List[Path] = []

    for item in raw:
        path = Path(item).expanduser().resolve()
        if not path.exists():
            continue
        if path.is_file():
            if path.suffix.lower() in exts:
                results.append(path)
            continue
        pattern = "**/*" if recursive else "*"
        for child in sorted(path.glob(pattern)):
            if child.is_file() and child.suffix.lower() in exts:
                results.append(child.resolve())

    # de-dupe while preserving order
    seen = set()
    unique: List[Path] = []
    for f in results:
        key = str(f)
        if key not in seen:
            seen.add(key)
            unique.append(f)
    return unique


def resolve_output_path(
    source: Path,
    output_dir: Path | str,
    *,
    suffix: str = "",
    new_ext: str | None = None,
    relative_root: Path | None = None,
) -> Path:
    """
    另存：写入 output_dir，保留相对目录结构（若提供 relative_root）。

    Example:
      source=/a/b/c.jpg, output_dir=./output, relative_root=/a
      -> ./output/b/c_opti.webp  (when suffix=_opti, new_ext=.webp)
    """
    out_root = ensure_dir(output_dir)
    if relative_root is not None:
        try:
            rel = source.relative_to(relative_root)
        except ValueError:
            rel = Path(source.name)
    else:
        rel = Path(source.name)

    stem = rel.stem + suffix
    ext = new_ext if new_ext is not None else rel.suffix
    if ext and not ext.startswith("."):
        ext = f".{ext}"
    target = out_root / rel.parent / f"{stem}{ext}"
    ensure_dir(target.parent)
    return target
