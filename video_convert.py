"""Video compression and MP4 → M3U8 (HLS) conversion via FFmpeg."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

from utils.ffmpeg_path import get_ffmpeg_path
from utils.logger import JsonLogger
from utils.paths import (
    DEFAULT_OUTPUT_DIR,
    VIDEO_EXTS,
    collect_files,
    ensure_dir,
    resolve_output_path,
)

# Defaults: 720p + slow preset + 10s HLS slices
# ffmpeg -i input.mp4 -vf scale=-2:720 -c:v libx264 -c:a aac -preset slow
#   -start_number 0 -hls_time 10 -hls_list_size 0 -f hls output.m3u8
DEFAULT_HEIGHT = 720
DEFAULT_PRESET = "slow"
DEFAULT_HLS_TIME = 10
DEFAULT_HLS_LIST_SIZE = 0
DEFAULT_VIDEO_CODEC = "libx264"
DEFAULT_AUDIO_CODEC = "aac"
PRESET_CHOICES = ("ultrafast", "superfast", "veryfast", "faster", "fast", "medium", "slow", "slower", "veryslow")
HEIGHT_CHOICES = (360, 480, 720, 1080, 0)  # 0 = keep original


def _probe_has_audio(ffmpeg: str, source: Path) -> bool:
    """Return True if the media has at least one audio stream."""
    ffprobe = ffmpeg.replace("ffmpeg.exe", "ffprobe.exe").replace("ffmpeg", "ffprobe")
    # Prefer sibling ffprobe; fall back to ffmpeg -i parse
    cmd = [
        ffprobe if Path(ffprobe).is_file() or ffprobe != ffmpeg else ffmpeg,
    ]
    if cmd[0].endswith("ffprobe") or cmd[0].endswith("ffprobe.exe"):
        cmd += [
            "-v",
            "quiet",
            "-print_format",
            "json",
            "-show_streams",
            str(source),
        ]
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
            if proc.returncode == 0 and proc.stdout:
                data = json.loads(proc.stdout)
                return any(s.get("codec_type") == "audio" for s in data.get("streams", []))
        except (OSError, json.JSONDecodeError):
            pass

    # Fallback: ffmpeg -i dumps to stderr
    proc = subprocess.run(
        [ffmpeg, "-i", str(source)],
        capture_output=True,
        text=True,
        check=False,
    )
    stderr = proc.stderr or ""
    return "Audio:" in stderr


def _scale_filter(height: int, width: Optional[int] = None) -> Optional[str]:
    """Build -vf scale filter. height=0 means keep original."""
    if height and height > 0:
        # even width (-2) for H.264
        return f"scale=-2:{int(height)}"
    if width and width > 0:
        return f"scale={int(width)}:-2"
    return None


def _run_ffmpeg(cmd: List[str], logger: JsonLogger, source: Path) -> None:
    logger.info("ffmpeg_start", message=" ".join(cmd), source=str(source))
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        err = (proc.stderr or proc.stdout or "ffmpeg failed").strip()
        # keep last ~2KB of stderr for JSON log readability
        logger.error(
            "ffmpeg_failed",
            message=err[-2000:],
            source=str(source),
            returncode=proc.returncode,
        )
        raise RuntimeError(f"FFmpeg failed ({proc.returncode}): {err[-500:]}")
    logger.info("ffmpeg_ok", message="ffmpeg finished", source=str(source))


def compress_video(
    source: Path,
    output_dir: Path,
    *,
    height: int = DEFAULT_HEIGHT,
    width: Optional[int] = None,
    preset: str = DEFAULT_PRESET,
    video_codec: str = DEFAULT_VIDEO_CODEC,
    audio_codec: str = DEFAULT_AUDIO_CODEC,
    crf: int = 23,
    relative_root: Optional[Path] = None,
    logger: Optional[JsonLogger] = None,
) -> Dict[str, Any]:
    """Compress a video to MP4 (另存)."""
    log = logger or JsonLogger()
    ffmpeg = get_ffmpeg_path()
    dest = resolve_output_path(
        source,
        output_dir,
        suffix="_compressed",
        new_ext=".mp4",
        relative_root=relative_root,
    )
    has_audio = _probe_has_audio(ffmpeg, source)

    cmd = [ffmpeg, "-y", "-i", str(source)]
    vf = _scale_filter(height, width)
    if vf:
        cmd += ["-vf", vf]
    cmd += ["-c:v", video_codec, "-preset", preset, "-crf", str(crf)]
    if has_audio:
        cmd += ["-c:a", audio_codec]
    else:
        cmd += ["-an"]
    cmd.append(str(dest))

    src_size = source.stat().st_size
    _run_ffmpeg(cmd, log, source)
    result = {
        "source": str(source),
        "output": str(dest),
        "src_bytes": src_size,
        "dst_bytes": dest.stat().st_size if dest.exists() else 0,
        "mode": "compress_mp4",
        "height": height,
        "preset": preset,
        "crf": crf,
        "has_audio": has_audio,
    }
    log.info("video_done", message=source.name, **result)
    return result


def convert_to_hls(
    source: Path,
    output_dir: Path,
    *,
    height: int = DEFAULT_HEIGHT,
    width: Optional[int] = None,
    preset: str = DEFAULT_PRESET,
    video_codec: str = DEFAULT_VIDEO_CODEC,
    audio_codec: str = DEFAULT_AUDIO_CODEC,
    hls_time: int = DEFAULT_HLS_TIME,
    hls_list_size: int = DEFAULT_HLS_LIST_SIZE,
    relative_root: Optional[Path] = None,
    logger: Optional[JsonLogger] = None,
) -> Dict[str, Any]:
    """
    Convert MP4 (or other) to M3U8 / HLS.

    Default mirrors:
      -vf scale=-2:480 -c:v libx264 -c:a aac -preset slow
      -start_number 0 -hls_time 10 -hls_list_size 0 -f hls
    """
    log = logger or JsonLogger()
    ffmpeg = get_ffmpeg_path()

    # m3u8 单独建文件夹：output[/相对路径]/<stem>/<stem>.m3u8 + ts 分片
    if relative_root is not None:
        try:
            rel_parent = source.relative_to(relative_root).parent
        except ValueError:
            rel_parent = Path()
    else:
        rel_parent = Path()
    hls_dir = ensure_dir(Path(output_dir) / rel_parent / source.stem)
    playlist = hls_dir / f"{source.stem}.m3u8"
    segment_pattern = str(hls_dir / f"{source.stem}_%03d.ts")
    has_audio = _probe_has_audio(ffmpeg, source)

    cmd = [ffmpeg, "-y", "-i", str(source)]
    vf = _scale_filter(height, width)
    if vf:
        cmd += ["-vf", vf]
    cmd += ["-c:v", video_codec, "-preset", preset]

    if has_audio:
        cmd += ["-c:a", audio_codec]
    else:
        # allow video-only HLS; also try hls_allow_videos_only when supported
        cmd += ["-an"]

    cmd += [
        "-start_number",
        "0",
        "-hls_time",
        str(hls_time),
        "-hls_list_size",
        str(hls_list_size),
        "-hls_segment_filename",
        segment_pattern,
        "-f",
        "hls",
        str(playlist),
    ]

    # Some FFmpeg builds support this flag for audio-less sources
    if not has_audio:
        # Insert before -f hls if the build understands it; ignore failure by not requiring it
        # Prefer adding after -f is risky; we add as optional via a second attempt only on failure.
        pass

    src_size = source.stat().st_size
    try:
        _run_ffmpeg(cmd, log, source)
    except RuntimeError:
        if has_audio:
            raise
        # Retry with -hls_allow_videos_only 1 for audio-less inputs
        retry = list(cmd)
        # insert before -f hls
        idx = retry.index("-f")
        retry[idx:idx] = ["-hls_allow_videos_only", "1"]
        log.warn("hls_retry_no_audio", message="retry with -hls_allow_videos_only 1", source=str(source))
        _run_ffmpeg(retry, log, source)

    result = {
        "source": str(source),
        "output": str(playlist),
        "src_bytes": src_size,
        "dst_bytes": playlist.stat().st_size if playlist.exists() else 0,
        "mode": "hls_m3u8",
        "height": height,
        "preset": preset,
        "hls_time": hls_time,
        "hls_list_size": hls_list_size,
        "has_audio": has_audio,
    }
    log.info("video_done", message=source.name, **result)
    return result


def process_batch(
    inputs: Sequence[str] | str,
    output_dir: str | Path = DEFAULT_OUTPUT_DIR,
    *,
    action: str = "hls",
    height: int = DEFAULT_HEIGHT,
    width: Optional[int] = None,
    preset: str = DEFAULT_PRESET,
    video_codec: str = DEFAULT_VIDEO_CODEC,
    audio_codec: str = DEFAULT_AUDIO_CODEC,
    crf: int = 23,
    hls_time: int = DEFAULT_HLS_TIME,
    hls_list_size: int = DEFAULT_HLS_LIST_SIZE,
    recursive: bool = True,
    logger: Optional[JsonLogger] = None,
) -> Dict[str, Any]:
    """Batch process videos: action = 'hls' | 'compress'."""
    log = logger or JsonLogger()
    out_dir = ensure_dir(output_dir)
    files = collect_files(inputs, extensions=VIDEO_EXTS, recursive=recursive)
    log.info(
        "video_batch_start",
        message=f"found {len(files)} video(s)",
        count=len(files),
        action=action,
        output_dir=str(out_dir),
        height=height,
        preset=preset,
        hls_time=hls_time,
    )

    if not files:
        log.warn("video_batch_empty", message="no videos matched")
        return {"ok": True, "total": 0, "success": 0, "failed": 0, "results": []}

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
            if action == "compress":
                results.append(
                    compress_video(
                        src,
                        out_dir,
                        height=height,
                        width=width,
                        preset=preset,
                        video_codec=video_codec,
                        audio_codec=audio_codec,
                        crf=crf,
                        relative_root=relative_root,
                        logger=log,
                    )
                )
            else:
                results.append(
                    convert_to_hls(
                        src,
                        out_dir,
                        height=height,
                        width=width,
                        preset=preset,
                        video_codec=video_codec,
                        audio_codec=audio_codec,
                        hls_time=hls_time,
                        hls_list_size=hls_list_size,
                        relative_root=relative_root,
                        logger=log,
                    )
                )
        except Exception as exc:  # noqa: BLE001
            failed += 1
            log.error("video_failed", message=str(exc), source=str(src))
            results.append({"source": str(src), "error": str(exc)})

    summary = {
        "ok": failed == 0,
        "total": len(files),
        "success": len(files) - failed,
        "failed": failed,
        "output_dir": str(out_dir),
        "results": results,
    }
    log.info(
        "video_batch_done",
        message="batch finished",
        **{k: v for k, v in summary.items() if k != "results"},
    )
    return summary
