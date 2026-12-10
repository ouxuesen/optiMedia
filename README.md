# OptiMedia

跨平台图片 / 视频批量处理桌面工具。支持 **图形界面** 与 **命令行**，可在 Windows、macOS、Linux 运行。结果一律 **另存**，不覆盖原文件。

> 内部使用，不对外公开分发。

## 功能

### 图片处理

- **尺寸压缩**：按指定宽度 / 高度等比缩放
- **质量压缩**：可调质量参数，在体积与画质间平衡
- **WebP 转换**：支持有损 / 无损 WebP，可选 imgdiet 二次优化
- **批量处理**：文件夹或多选文件一次处理，输入为目录时保留相对子路径

### 视频处理

- **视频压缩**：输出 MP4（libx264 + AAC，可调高度 / preset / CRF）
- **HLS 转码**：MP4 → M3U8 + TS 分片（默认 720p / slow / 分片 10 秒）
- **无音轨兼容**：无音频时自动 `-an`，必要时回退 `hls_allow_videos_only`
- **批量处理**：每个视频单独输出子目录（HLS）或 `_compressed.mp4`（压缩）

### 双模式入口

| 模式 | 触发方式 | 行为 |
|------|----------|------|
| 图形界面 | 无参数启动 / 双击可执行文件 | Gooey 表单选择文件与参数 |
| 命令行 | 带参数运行 | 静默执行，逐行输出 JSON 日志 |

### 跨平台与打包

- Windows / macOS / Linux 同源代码
- FFmpeg 随包定位（`bin/`、PATH 或 `OPTIMEDIA_FFMPEG`）
- PyInstaller 本机打包；GitHub Actions **一次构建三端** Artifact

## 快速开始

```bash
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# 将 FFmpeg 放到 bin/（或使用系统 PATH / OPTIMEDIA_FFMPEG）
# macOS 示例：ln -sf $(which ffmpeg) bin/ffmpeg

# 图形界面
python main.py

# 命令行（JSON 日志）
python main.py image ./photos -o ./output --webp --quality 80
python main.py video ./clips -o ./output --action hls --height 480 --preset slow
```

## 文档

- [使用说明](docs/使用说明.md) — 界面 / 命令行 / 参数
- [打包说明](docs/打包说明.md) — 本机打包 + CI 一次出三端
- [需求文档](docs/说明文档.md)

## CI 三端打包

推送仓库到 GitHub 后：

1. Actions → **Build three platforms** → Run workflow
2. 下载 Artifacts：`OptiMedia-macOS` / `OptiMedia-Windows` / `OptiMedia-Linux`

推送 `v*` 标签时也会自动构建。
