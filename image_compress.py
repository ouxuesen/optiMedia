"""Image batch compression: resize, quality, WebP lossless/lossy."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

from PIL import Image

from utils.logger import JsonLogger
from utils.paths import (
    DEFAULT_OUTPUT_DIR,
    IMAGE_EXTS,
    collect_files,
    ensure_dir,
    resolve_output_path,
)

# Pillow safety for large assets
Image.MAX_IMAGE_PIXELS = None


def _open_image(path: Path) -> Image.Image:
    img = Image.open(path)
    img = ImageOps_exif_transpose(img)
    if img.mode not in ("RGB", "RGBA"):
        img = img.convert("RGBA" if "A" in img.getbands() else "RGB")
    return img


def ImageOps_exif_transpose(img: Image.Image) -> Image.Image:
    try:
        from PIL import ImageOps

        return ImageOps.exif_transpose(img) or img
    except Exception:
        return img


def _resize(img: Image.Image, width: Optional[int], height: Optional[int]) -> Image.Image:
    if not width and not height:
        return img
    ow, oh = img.size
    if width and height:
        # fit inside box, keep aspect
        ratio = min(width / ow, height / oh)
        nw, nh = max(1, int(ow * ratio)), max(1, int(oh * ratio))
    elif width:
        ratio = width / ow
        nw, nh = width, max(1, int(oh * ratio))
    else:
        assert height is not None
        ratio = height / oh
        nw, nh = max(1, int(ow * ratio)), height
    if (nw, nh) == (ow, oh):
        return img
    return img.resize((nw, nh), Image.Resampling.LANCZOS)


def _save_with_quality(
    img: Image.Image,
    dest: Path,
    *,
    quality: int,
    fmt: str,
    lossless: bool = False,
) -> Path:
    ensure_dir(dest.parent)
    fmt = fmt.upper()
    save_kwargs: Dict[str, Any] = {}

    if fmt == "WEBP":
        save_kwargs["format"] = "WEBP"
        save_kwargs["lossless"] = lossless
        if not lossless:
            save_kwargs["quality"] = quality
            save_kwargs["method"] = 6
    elif fmt in ("JPEG", "JPG"):
        if img.mode == "RGBA":
            background = Image.new("RGB", img.size, (255, 255, 255))
            background.paste(img, mask=img.split()[-1])
            img = background
        elif img.mode != "RGB":
            img = img.convert("RGB")
        save_kwargs["format"] = "JPEG"
        save_kwargs["quality"] = quality
        save_kwargs["optimize"] = True
        dest = dest.with_suffix(".jpg")
    elif fmt == "PNG":
        save_kwargs["format"] = "PNG"
        save_kwargs["optimize"] = True
        dest = dest.with_suffix(".png")
    else:
        save_kwargs["format"] = fmt
        save_kwargs["quality"] = quality

    img.save(dest, **save_kwargs)
    return dest


def compress_one(
    source: Path,
    output_dir: Path,
    *,
    width: Optional[int] = None,
    height: Optional[int] = None,
    quality: int = 80,
    to_webp: bool = False,
    lossless: bool = False,
    use_imgdiet: bool = False,
    relative_root: Optional[Path] = None,
    logger: Optional[JsonLogger] = None,
) -> Dict[str, Any]:
    """Compress a single image and return a result dict."""
    log = logger or JsonLogger()
    src_size = source.stat().st_size

    if use_imgdiet and to_webp:
        # imgdiet handles WebP PSNR / lossless; optional pre-resize via Pillow
        try:
            from imgdiet import save as imgdiet_save
        except ImportError as exc:
            raise RuntimeError("imgdiet is required for WebP diet mode") from exc

        work_source = source
        temp_resized: Optional[Path] = None
        if width or height:
            img = _open_image(source)
            img = _resize(img, width, height)
            temp_resized = output_dir / ".tmp" / f"{source.stem}_resized{source.suffix}"
            ensure_dir(temp_resized.parent)
            img.save(temp_resized)
            work_source = temp_resized

        dest = resolve_output_path(
            source,
            output_dir,
            suffix="",
            new_ext=".webp",
            relative_root=relative_root,
        )
        # Map UI quality (1-100) ≈ PSNR quality/2 clamped 20–50; lossless => 0
        psnr = 0.0 if lossless else max(20.0, min(50.0, quality * 0.5))

        sources, targets = imgdiet_save(
            source=str(work_source),
            target=str(dest),
            target_psnr=psnr,
            verbose=False,
        )
        if temp_resized and temp_resized.exists():
            temp_resized.unlink(missing_ok=True)
            tmp_dir = temp_resized.parent
            if tmp_dir.exists() and not any(tmp_dir.iterdir()):
                tmp_dir.rmdir()

        out = Path(targets[0]) if targets else dest
        result = {
            "source": str(source),
            "output": str(out),
            "src_bytes": src_size,
            "dst_bytes": out.stat().st_size if out.exists() else 0,
            "mode": "imgdiet_webp_lossless" if lossless else "imgdiet_webp",
        }
        log.info("image_done", message=source.name, **result)
        return result

    img = _open_image(source)
    img = _resize(img, width, height)

    if to_webp:
        fmt = "WEBP"
        new_ext = ".webp"
    else:
        # keep original format when possible
        ext = source.suffix.lower()
        if ext in (".jpg", ".jpeg"):
            fmt, new_ext = "JPEG", ".jpg"
        elif ext == ".png":
            fmt, new_ext = "PNG", ".png"
        elif ext == ".webp":
            fmt, new_ext = "WEBP", ".webp"
        else:
            fmt, new_ext = "JPEG", ".jpg"

    dest = resolve_output_path(
        source,
        output_dir,
        suffix="",
        new_ext=new_ext,
        relative_root=relative_root,
    )
    out = _save_with_quality(img, dest, quality=quality, fmt=fmt, lossless=lossless)
    result = {
        "source": str(source),
        "output": str(out),
        "src_bytes": src_size,
        "dst_bytes": out.stat().st_size,
        "mode": f"{fmt.lower()}_{'lossless' if lossless else 'quality'}",
        "size": list(img.size),
    }
    log.info("image_done", message=source.name, **result)
    return result


def compress_batch(
    inputs: Sequence[str] | str,
    output_dir: str | Path = DEFAULT_OUTPUT_DIR,
    *,
    width: Optional[int] = None,
    height: Optional[int] = None,
    quality: int = 80,
    to_webp: bool = False,
    lossless: bool = False,
    use_imgdiet: bool = False,
    recursive: bool = True,
    logger: Optional[JsonLogger] = None,
) -> Dict[str, Any]:
    """Batch-compress images from files and/or directories."""
    log = logger or JsonLogger()
    out_dir = ensure_dir(output_dir)
    files = collect_files(inputs, extensions=IMAGE_EXTS, recursive=recursive)
    log.info(
        "image_batch_start",
        message=f"found {len(files)} image(s)",
        count=len(files),
        output_dir=str(out_dir),
        width=width,
        height=height,
        quality=quality,
        to_webp=to_webp,
        lossless=lossless,
        use_imgdiet=use_imgdiet,
    )

    if not files:
        log.warn("image_batch_empty", message="no images matched")
        return {"ok": True, "total": 0, "success": 0, "failed": 0, "results": []}

    # infer common root for relative structure when a single directory is given
    relative_root: Optional[Path] = None
    if isinstance(inputs, str):
        p = Path(inputs).expanduser().resolve()
        if p.is_dir():
            relative_root = p
    elif len(inputs) == 1:
        p = Path(inputs[0]).expanduser().resolve()
        if p.is_dir():
            relative_root = p

    results: List[Dict[str, Any]] = []
    failed = 0
    for i, src in enumerate(files, start=1):
        log.progress(i, len(files), file=str(src))
        try:
            results.append(
                compress_one(
                    src,
                    out_dir,
                    width=width,
                    height=height,
                    quality=quality,
                    to_webp=to_webp,
                    lossless=lossless,
                    use_imgdiet=use_imgdiet,
                    relative_root=relative_root,
                    logger=log,
                )
            )
        except Exception as exc:  # noqa: BLE001 - batch continues
            failed += 1
            log.error("image_failed", message=str(exc), source=str(src))
            results.append({"source": str(src), "error": str(exc)})

    summary = {
        "ok": failed == 0,
        "total": len(files),
        "success": len(files) - failed,
        "failed": failed,
        "output_dir": str(out_dir),
        "results": results,
    }
    log.info("image_batch_done", message="batch finished", **{k: v for k, v in summary.items() if k != "results"})
    return summary
