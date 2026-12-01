# ⚡ FastCut

**Free & Open-Source Lossless Silence & Dead-Air Video Cutter**  
*Made with ❤️ by [Vassity](https://buymeacoffee.com/vassity)*

[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20A%20Coffee-Donate-orange.svg?style=flat-square&logo=buy-me-a-coffee)](https://buymeacoffee.com/vassity)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg?style=flat-square)](LICENSE)
[![Platform: Windows](https://img.shields.io/badge/Platform-Windows-0078D6.svg?style=flat-square&logo=windows)](https://github.com/)

---

## 🚀 Overview

**FastCut** is a lightweight, high-performance desktop application designed for lightning-fast, lossless removal of pauses, dead-air, and silences in videos and podcasts.

Unlike conventional video editors that force hours of slow re-encoding, FastCut uses direct stream-copy slicing (`-c copy`) to trim silences in **seconds** with **zero quality degradation**.

---

## ✨ Features

- **⚡ Instant Silence Detection**: Fast audio-only scan (16kHz mono `silencedetect`) analyzes 15+ minute media files in ~1–2 seconds.
- **💎 Zero Re-Encoding Quality Loss**: Lossless `ffconcat` stream copy exports clean videos at maximum disk speed without rendering lag or pixel loss.
- **🎬 DaVinci Resolve Sliced Timeline**: Generates standard Apple FCPXML 1.9 timelines with dead air physically trimmed on Track 1, ready for 1-click import (`Ctrl+Shift+I`) into DaVinci Resolve.
- **🎞️ Adobe Premiere Pro Sliced Timeline**: Generates standard Final Cut Pro 7 / Premiere XML (`xmeml v4`) with native video and audio tracks, ready for instant import (`Ctrl+I`) into Adobe Premiere Pro.
- **🔄 Instant Project Reset**: Start a new cut project at any time with a single click (`🔄 Start New Cut` or header reset button) without restarting the application.
- **🎛️ Three Precision Presets**:
  - **Natural** (`25%` compactness): +140ms pre-speech / +180ms post-speech padding for natural breath and relaxed flow.
  - **Compact (Default)** (`50%` compactness): +80ms pre-speech / +120ms post-speech padding for punchy YouTube and tutorial pacing.
  - **Super** (`100%` compactness): +30ms pre-speech / +50ms post-speech padding for ultra-dense, rapid breakdowns.
- **📂 Universal & Portable**: Zero hardcoded personal paths. You choose your own export folder, or simply save cuts right next to your source video.
- **🖱️ Drag-and-Drop Workflow**: Drop any `.mp4`, `.mov`, `.mkv`, `.webm`, `.wav`, or `.mp3` file directly onto the window or `.exe`.
- **💻 Native Desktop Window**: Built with Microsoft Edge WebView2 for a sleek, borderless desktop experience without browser tabs or terminals.
- **🤖 Model Context Protocol (MCP) Ready**: Built-in MCP server (`mcp_server.py`) allows AI agents and IDEs to analyze and cut videos automatically.

---

## 🛠️ Requirements

1. **Windows 10 / 11**
2. **Python 3.10+** (if running from source)
3. **FFmpeg & FFprobe** installed in system `PATH` (or placed in the application directory)

---

## 📦 Quick Start

### 1. Clone or Download Repository
```cmd
git clone https://github.com/vassity/fastcut.git
cd fastcut
```

### 2. Install Dependencies
```cmd
pip install -r requirements.txt
```

### 3. Launch FastCut
Double-click `run.bat` or run:
```cmd
python launch.py
```
*(You can also double-click `FastCut.pyw` to run completely windowless in the background)*.

---

## 🏗️ Building Standalone Executable (.exe)

You can compile FastCut into a single portable Windows executable folder:

```cmd
build.bat
```
The output executable will be created in `dist\FastCut\FastCut.exe`.

---

## 🎬 DaVinci Resolve Workflow

1. Drop your recording into **FastCut**.
2. Select your desired intensity preset (**Compact** recommended).
3. Click **EXPORT CLEAN TAKE**.
4. In the success card, click **🎬 Open in DaVinci Resolve** (or reveal the generated `.fcpxml`).
5. In DaVinci Resolve, press `Ctrl + Shift + I` (or `File > Import > Timeline...`) and select the `.fcpxml` file.
6. Your timeline opens with all pauses trimmed into clean, editable clips on Track 1!

---

## 🎞️ Adobe Premiere Pro Workflow

1. Drop your recording into **FastCut**.
2. Click **EXPORT CLEAN TAKE** (with *Generate Adobe Premiere Pro Timeline* checked).
3. In the success card, click **🎞️ Open in Premiere** (or click the path link).
4. In Premiere Pro, press `Ctrl + I` (`File > Import...`) and select the generated `_premiere.xml` file.
5. Double-click the imported sequence. Your timeline opens with all sliced dialogue clips perfectly synchronized with dual audio channels!

---

## ☕ Support & Donations

If FastCut saves you hours of manual editing, consider buying me a coffee to support future updates:

👉 **[buymeacoffee.com/vassity](https://buymeacoffee.com/vassity)**

---

## 📄 License

FastCut is open-source software licensed under the [MIT License](LICENSE).
