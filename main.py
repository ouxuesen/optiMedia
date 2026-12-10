#!/usr/bin/env python3
"""
OptiMedia — image / video batch tool with GUI + CLI dual mode.

- No args  → Gooey GUI
- With args → silent CLI, JSON logs on stdout
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

# Dual-mode switch MUST run before @Gooey is applied.
# When any real CLI args are present, append --ignore-gooey so Gooey bypasses the UI.
if len(sys.argv) > 1 and "--ignore-gooey" not in sys.argv:
    # Allow explicit --gui to force the window even with other args
    if "--gui" in sys.argv:
        sys.argv = [a for a in sys.argv if a != "--gui"]
    else:
        sys.argv.append("--ignore-gooey")

from gooey import Gooey, GooeyParser  # noqa: E402

from gui_theme import apply_gui_theme  # noqa: E402
from image_compress import compress_batch  # noqa: E402
from utils.logger import JsonLogger  # noqa: E402
from utils.paths import DEFAULT_OUTPUT_DIR  # noqa: E402
from video_convert import (  # noqa: E402
    DEFAULT_HEIGHT,
    DEFAULT_HLS_LIST_SIZE,
    DEFAULT_HLS_TIME,
    DEFAULT_PRESET,
    HEIGHT_CHOICES,
    PRESET_CHOICES,
    process_batch,
)

# Patch Gooey widgets (tab scroll-to-top + Start button style) before window opens
apply_gui_theme()


def _app_dir() -> Path:
    """Writable app-adjacent directory (dev tree or next to frozen binary)."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def _images_dir() -> str:
    """Gooey logo directory (dev `images/` or bundled beside / inside the app)."""
    candidates = [
        _app_dir() / "images",
        Path(__file__).resolve().parent / "images",
    ]
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        candidates.insert(0, Path(sys._MEIPASS) / "images")  # type: ignore[attr-defined]
    for path in candidates:
        if path.is_dir() and (path / "program_icon.png").is_file():
            return str(path.resolve())
    return "::gooey/default"


DEFAULT_OUT = str((_app_dir() / DEFAULT_OUTPUT_DIR).resolve())


@Gooey(
    program_name="OptiMedia",
    program_description="图片 / 视频批量处理（内部工具）",
    language="chinese",
    image_dir=_images_dir(),
    default_size=(960, 860),
    required_cols=1,
    optional_cols=2,
    navigation="TABBED",
    tabbed_groups=True,
    header_height=64,
    show_success_modal=True,
    show_failure_modal=True,
    clear_before_run=True,
    timing_options={"show_time_remaining": True, "hide_time_remaining_on_complete": True},
)
def main() -> None:
    parser = GooeyParser(description="OptiMedia — batch image & video optimizer")
    sub = parser.add_subparsers(dest="command", required=True)

    # ── image ──────────────────────────────────────────────
    img = sub.add_parser("image", help="批量图片压缩")

    img_io = img.add_argument_group(
        "输入 / 输出",
        gooey_options={"show_border": True, "columns": 1, "margin_top": 8},
    )
    img_io.add_argument(
        "input",
        metavar="输入文件",
        help="多选文件（与「输入文件夹」二选一）",
        widget="MultiFileChooser",
        nargs="*",
        gooey_options={
            "full_width": True,
            "validator": {"type": "ExpressionValidator", "test": "True", "message": ""},
            "wildcard": "Images (*.jpg;*.jpeg;*.png;*.bmp;*.tif;*.tiff;*.webp)|*.jpg;*.jpeg;*.png;*.bmp;*.tif;*.tiff;*.webp",
        },
    )
    img_io.add_argument(
        "--dir",
        metavar="输入文件夹",
        default="",
        help="选择文件夹（与「输入文件」二选一）",
        widget="DirChooser",
        gooey_options={"full_width": True},
    )
    img_io.add_argument(
        "-o",
        "--output",
        metavar="输出目录",
        default=DEFAULT_OUT,
        help="另存目录（默认 output）",
        widget="DirChooser",
        gooey_options={"full_width": True},
    )

    img_opts = img.add_argument_group(
        "压缩参数",
        gooey_options={"show_border": True, "columns": 2, "margin_top": 10},
    )
    img_opts.add_argument(
        "--width",
        metavar="目标宽度",
        type=int,
        default=750,
        help="等比缩放宽度，默认 750；填 0=不限",
    )
    img_opts.add_argument(
        "--height",
        metavar="目标高度",
        type=int,
        default=0,
        help="等比缩放高度，0=不限",
    )
    img_opts.add_argument(
        "--quality",
        metavar="质量",
        type=int,
        default=80,
        help="压缩质量 1–100，默认 80",
    )
    # 勾选框默认勾选：只用 store_true + initial_value，不要再加 --no-xxx（会把勾选框挤掉）
    img_opts.add_argument(
        "--webp",
        action="store_true",
        metavar="输出 WebP",
        help="输出为 WebP（默认勾选）",
        widget="CheckBox",
        gooey_options={"initial_value": True},
    )
    img_opts.add_argument(
        "--lossless",
        action="store_true",
        metavar="WebP 无损",
        help="WebP 无损压缩（默认勾选）",
        widget="CheckBox",
        gooey_options={"initial_value": True},
    )
    img_opts.add_argument(
        "--imgdiet",
        action="store_true",
        metavar="imgdiet 优化",
        help="用 imgdiet 优化 WebP（默认勾选）",
        widget="CheckBox",
        gooey_options={"initial_value": True},
    )

    # ── video ──────────────────────────────────────────────
    vid = sub.add_parser("video", help="视频压缩 / MP4→M3U8")

    vid_io = vid.add_argument_group(
        "输入 / 输出",
        gooey_options={"show_border": True, "columns": 1, "margin_top": 8},
    )
    vid_io.add_argument(
        "input",
        metavar="输入文件",
        help="多选文件（与「输入文件夹」二选一）",
        widget="MultiFileChooser",
        nargs="*",
        gooey_options={
            "full_width": True,
            "validator": {"type": "ExpressionValidator", "test": "True", "message": ""},
            "wildcard": "Videos (*.mp4;*.mov;*.mkv;*.avi;*.m4v;*.webm)|*.mp4;*.mov;*.mkv;*.avi;*.m4v;*.webm",
        },
    )
    vid_io.add_argument(
        "--dir",
        metavar="输入文件夹",
        default="",
        help="选择文件夹（与「输入文件」二选一）",
        widget="DirChooser",
        gooey_options={"full_width": True},
    )
    vid_io.add_argument(
        "-o",
        "--output",
        metavar="输出目录",
        default=DEFAULT_OUT,
        help="另存目录；m3u8 会再建子文件夹",
        widget="DirChooser",
        gooey_options={"full_width": True},
    )

    vid_opts = vid.add_argument_group(
        "转码参数",
        gooey_options={"show_border": True, "columns": 2, "margin_top": 10},
    )
    vid_opts.add_argument(
        "--action",
        metavar="处理类型",
        choices=["hls", "compress"],
        default="hls",
        help="hls=M3U8（默认） / compress=MP4",
        widget="Dropdown",
    )
    vid_opts.add_argument(
        "--height",
        metavar="高度",
        type=int,
        choices=list(HEIGHT_CHOICES),
        default=DEFAULT_HEIGHT,
        help=f"缩放高度，默认 {DEFAULT_HEIGHT}；0=原分辨率",
        widget="Dropdown",
    )
    vid_opts.add_argument(
        "--width",
        metavar="宽度",
        type=int,
        default=0,
        help="指定宽度（高度优先；0=不用）",
    )
    vid_opts.add_argument(
        "--preset",
        metavar="编码预设",
        choices=list(PRESET_CHOICES),
        default=DEFAULT_PRESET,
        help=f"x264 preset，默认 {DEFAULT_PRESET}",
        widget="Dropdown",
    )
    vid_opts.add_argument(
        "--crf",
        metavar="CRF",
        type=int,
        default=23,
        help="仅 compress：CRF 默认 23",
    )
    vid_opts.add_argument(
        "--hls-time",
        metavar="分片秒数",
        type=int,
        default=DEFAULT_HLS_TIME,
        help=f"HLS 分片秒数，默认 {DEFAULT_HLS_TIME}",
    )
    vid_opts.add_argument(
        "--hls-list-size",
        metavar="播放列表长度",
        type=int,
        default=DEFAULT_HLS_LIST_SIZE,
        help=f"list_size，默认 {DEFAULT_HLS_LIST_SIZE}=全保留",
    )

    args = parser.parse_args()
    logger = JsonLogger()
    logger.info("run_start", message="OptiMedia started", command=args.command, argv=sys.argv[1:])

    file_inputs = [p for p in (args.input or []) if str(p).strip()]
    dir_input = str(getattr(args, "dir", "") or "").strip()
    if file_inputs and dir_input:
        logger.error("input_conflict", message="输入文件与输入文件夹请二选一，不要同时选择")
        sys.exit(2)
    if not file_inputs and not dir_input:
        logger.error("no_input", message="请选择输入文件或输入文件夹（二选一）")
        sys.exit(2)
    inputs = file_inputs if file_inputs else [dir_input]

    # 图片宽度：默认 750；显式传 0 表示不缩放
    if args.command == "image":
        width_arg = None if int(args.width) == 0 else int(args.width)
    else:
        width_arg = args.width or None

    if args.command == "image":
        webp_on = bool(args.webp)
        lossless_on = bool(args.lossless)
        imgdiet_on = bool(args.imgdiet)
        summary = compress_batch(
            inputs,
            output_dir=args.output,
            width=width_arg,
            height=args.height or None,
            quality=args.quality,
            to_webp=bool(webp_on or lossless_on or imgdiet_on),
            lossless=lossless_on,
            use_imgdiet=bool(imgdiet_on or lossless_on),
            logger=logger,
        )
    elif args.command == "video":
        summary = process_batch(
            inputs,
            output_dir=args.output,
            action=args.action,
            height=int(args.height),
            width=args.width or None,
            preset=args.preset,
            crf=args.crf,
            hls_time=args.hls_time,
            hls_list_size=args.hls_list_size,
            logger=logger,
        )
    else:
        logger.error("unknown_command", message=str(args.command))
        sys.exit(2)

    # Final summary line (JSON) for scripting
    print(json.dumps({"event": "summary", "run_id": logger.run_id, **{k: v for k, v in summary.items() if k != "results"}}, ensure_ascii=False), flush=True)
    # Detailed results as separate JSON for consumers that want full paths
    print(json.dumps({"event": "results", "run_id": logger.run_id, "results": summary.get("results", [])}, ensure_ascii=False), flush=True)

    if not summary.get("ok", False):
        sys.exit(1)


if __name__ == "__main__":
    main()
