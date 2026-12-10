# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for OptiMedia (Windows / macOS / Linux)."""

import sys
from pathlib import Path

from PyInstaller.building.api import COLLECT, EXE, PYZ
from PyInstaller.building.build_main import Analysis
from PyInstaller.utils.hooks import collect_data_files

block_cipher = None
ROOT = Path(SPECPATH).resolve()
ICON_ICNS = ROOT / "assets" / "AppIcon.icns"
ICON_PNG = ROOT / "images" / "program_icon.png"
IMAGES = ROOT / "images"
DOCS_USAGE = ROOT / "docs" / "使用说明.md"

# Bundled FFmpeg only（不打包 ffprobe；探测逻辑会回退到 ffmpeg）
bin_files = []
for name in ("ffmpeg", "ffmpeg.exe"):
    candidate = ROOT / "bin" / name
    if candidate.is_file() or candidate.is_symlink():
        bin_files.append((str(candidate.resolve()), "bin"))

gooey_datas = collect_data_files("gooey")
extra_datas = list(gooey_datas)
if IMAGES.is_dir():
    extra_datas.append((str(IMAGES), "images"))
# 随包附带使用说明（程序目录 / .app Resources 下 docs/）
if DOCS_USAGE.is_file():
    extra_datas.append((str(DOCS_USAGE), "docs"))

hiddenimports = [
    "image_compress",
    "video_convert",
    "gui_theme",
    "utils",
    "utils.ffmpeg_path",
    "utils.logger",
    "utils.paths",
    "imgdiet",
    "PIL",
    "PIL.Image",
    "PIL.ImageDraw",
    "PIL.ImageFont",
    "PIL.ImageOps",
    "wx.lib.buttons",
]

a = Analysis(
    ["main.py"],
    pathex=[str(ROOT)],
    binaries=bin_files,
    datas=extra_datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

# GUI / .app：必须 windowed（console=False），否则 macOS 会设 LSBackgroundOnly，双击无界面
# CLI 仍可用：终端执行 OptiMedia.app/Contents/MacOS/OptiMedia 或 dist/OptiMedia/OptiMedia
icon_file = None
if sys.platform == "darwin" and ICON_ICNS.is_file():
    icon_file = str(ICON_ICNS)
elif ICON_PNG.is_file():
    icon_file = str(ICON_PNG)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="OptiMedia",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=icon_file,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="OptiMedia",
)

# macOS .app only on Darwin
if sys.platform == "darwin":
    from PyInstaller.building.osx import BUNDLE

    app = BUNDLE(
        coll,
        name="OptiMedia.app",
        icon=str(ICON_ICNS) if ICON_ICNS.is_file() else None,
        bundle_identifier="com.internal.optimedia",
        info_plist={
            "CFBundleName": "OptiMedia",
            "CFBundleDisplayName": "OptiMedia",
            "CFBundleShortVersionString": "1.0.0",
            "NSHighResolutionCapable": True,
            "LSBackgroundOnly": False,
            "NSRequiresAquaSystemAppearance": False,
        },
    )
