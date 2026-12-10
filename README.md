# OptiMedia

内部使用的图片 / 视频批量处理桌面工具。支持 **图形界面** 与 **命令行**，可在 Windows / macOS / Linux 运行。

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

- [使用说明](docs/使用说明.md)（面向使用者：界面 / 命令行 / 参数）
- [打包说明](docs/打包说明.md)（面向构建与分发）
- [需求文档](说明文档.md)
