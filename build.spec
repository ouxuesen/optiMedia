# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for OptiMedia (Windows / macOS / Linux)."""

from pathlib import Path

from PyInstaller.building.api import COLLECT, EXE, PYZ
from PyInstaller.building.build_main import Analysis
from PyInstaller.building.osx import BUNDLE
from PyInstaller.utils.hooks import collect_data_files

block_cipher = None
ROOT = Path(SPECPATH).resolve()
ICON = ROOT / "assets" / "AppIcon.icns"
IMAGES = ROOT / "images"

# Bundled FFmpeg
bin_files = []
for name in ("ffmpeg", "ffmpeg.exe", "ffprobe", "ffprobe.exe"):
    candidate = ROOT / "bin" / name
    if candidate.is_file() or candidate.is_symlink():
        bin_files.append((str(candidate.resolve()), "bin"))

# Gooey language / image resources + app branding images
gooey_datas = collect_data_files("gooey")
extra_datas = list(gooey_datas)
if IMAGES.is_dir():
    extra_datas.append((str(IMAGES), "images"))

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
    "wx.lib.agw.flatnotebook",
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
    console=True,  # keep console for CLI / JSON logs
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(ICON) if ICON.is_file() else None,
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

# macOS .app bundle with branded icon
app = BUNDLE(
    coll,
    name="OptiMedia.app",
    icon=str(ICON) if ICON.is_file() else None,
    bundle_identifier="com.internal.optimedia",
    info_plist={
        "CFBundleName": "OptiMedia",
        "CFBundleDisplayName": "OptiMedia",
        "CFBundleShortVersionString": "1.0.0",
        "NSHighResolutionCapable": True,
    },
)
