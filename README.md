<div align="center">
  <img src="assets/banner.png" alt="FastCut — Lossless Silence & AI Repetition Cutter" width="100%" />

  <br />
  <br />

  <h1>⚡ FastCut</h1>
  <p>
    <strong>High-speed, lossless silence removal, AI repetition pruning, and NLE timeline export.</strong><br />
    Turn raw 30-minute recordings into tight, ready-to-edit timelines in seconds — with zero re-encoding quality loss.
  </p>

  <p>
    <a href="https://github.com/777Business/FastCut/blob/main/LICENSE"><img src="https://img.shields.io/badge/License-MIT-blue.svg?style=for-the-badge" alt="MIT License" /></a>
    <img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.10+" />
    <img src="https://img.shields.io/badge/FFmpeg-Lossless%20Copy-007808?style=for-the-badge&logo=ffmpeg&logoColor=white" alt="FFmpeg" />
    <img src="https://img.shields.io/badge/MCP-Ready-ff7a00?style=for-the-badge" alt="MCP Ready" />
    <img src="https://img.shields.io/badge/Platform-Windows%20%7C%20Linux-lightgrey?style=for-the-badge" alt="Windows and Linux" />
  </p>

  <p>
    <a href="#-features">Features</a> •
    <a href="#-quick-start">Quick Start</a> •
    <a href="#-nle-workflows">NLE Workflows</a> •
    <a href="#-mcp-server-ai-agents">MCP Server</a> •
    <a href="#-building-from-source">Build</a>
  </p>
</div>

---

<div align="center">
  <img src="assets/ui-preview.png" alt="FastCut Studio Interface" width="92%" />
  <br />
  <sub><b>FastCut Studio UI</b> — Drag-and-drop media, intensity presets, AI speech pruning, and multi-editor timeline export.</sub>
</div>

---

## 🚀 Why FastCut?

Traditional video editors force you to manually scrub waveforms or wait through slow re-encodes just to remove dead air. **FastCut** analyzes 16kHz mono audio via FFmpeg in ~1–2 seconds and exports:

- **Lossless stream-copied video (`-c copy`)** at disk speed with zero quality degradation, or
- **Native sliced timelines** directly for **FilmCraft**, **DaVinci Resolve**, and **Adobe Premiere Pro** — so your editor opens with every pause already trimmed into clean clips.

---

## ✨ Features

| Feature | Description |
| :--- | :--- |
| **⚡ Instant Silence Detection** | Fast 16kHz mono `silencedetect` pass analyzes 15+ minute recordings in ~1–2 seconds. |
| **💎 Lossless Stream Copy** | Uses `ffconcat` with `-c copy` for zero re-encoding lag and zero pixel loss. |
| **🧠 AI Repetition & Filler Pruning** | Optional Whisper-powered (`large-v3` CUDA with CPU fallback) detection for repeated takes, filler words, and bad words. |
| **🎬 Multi-Editor Timeline Export** | Exports **FilmCraft** (`.fcproj`), **DaVinci Resolve** (`.fcpxml` 1.9), and **Adobe Premiere Pro** (`xmeml v4` `.xml`). |
| **🎛️ Three Precision Presets** | **Natural** (+140ms / +180ms), **Compact** (+80ms / +120ms), and **Super** (+30ms / +50ms) padding. |
| **🤖 Built-in MCP Server** | Expose `analyze_video`, `scan_semantic`, `cut_video`, and editor integration to AI coding/editing agents via `mcp_server.py`. |
| **🖱️ Borderless Desktop App** | Runs as a sleek native desktop window (WebView2 / PyWebView) or headless local server. |

---

## 🎛️ Cut Intensity Presets

| Preset | Compactness | Pre-Speech Pad | Post-Speech Pad | Best For |
| :--- | :---: | :---: | :---: | :--- |
| **Natural** | `25%` | `+140ms` | `+180ms` | Podcasts, interviews, relaxed storytelling |
| **Compact** *(Default)* | `50%` | `+80ms` | `+120ms` | YouTube tutorials, devlogs, tight pacing |
| **Super** | `100%` | `+30ms` | `+50ms` | Rapid-fire shorts, dense technical breakdowns |

---

## 📦 Quick Start

### Prerequisites
- **Python 3.10+**
- **FFmpeg & FFprobe** available on your system `PATH`
- *(Optional)* **NVIDIA CUDA** for GPU-accelerated Whisper transcription (`scan_semantic` / AI repetition pruning)

### 1. Clone the Repository
```bash
git clone https://github.com/777Business/FastCut.git
cd FastCut
```

### 2. Install Dependencies
```bash
pip install -r requirements.txt
```

### 3. Launch FastCut
```bash
python launch.py
```
On Windows, you can also double-click `run.bat` (or `FastCut.pyw` for windowless launch).

---

## 🎬 NLE Workflows

### DaVinci Resolve (`.fcpxml`)
1. Drop your recording (`.mp4`, `.mov`, `.mkv`, `.webm`, `.wav`, `.mp3`, `.m4a`) into **FastCut**.
2. Choose **Natural**, **Compact**, or **Super**.
3. Enable **DaVinci Resolve Timeline `.fcpxml`** and click **EXPORT CLEAN TAKE**.
4. Click **Open in DaVinci Resolve**, or press `Ctrl + Shift + I` (`File > Import > Timeline...`) and select the `.fcpxml` file.

### Adobe Premiere Pro (`_premiere.xml`)
1. Enable **Adobe Premiere Pro `.xml`** and click **EXPORT CLEAN TAKE**.
2. In Premiere Pro, press `Ctrl + I` (`File > Import...`) and select the generated `_premiere.xml` file.
3. Open the imported sequence — all dialogue clips are sliced and synced with dual audio channels.

### FilmCraft (`.fcproj`)
1. Enable **FilmCraft Project `.fcproj`** for a native multi-track timeline with anti-crackling crossfades.
2. Open directly in FilmCraft for further editing and rendering.

---

## 🤖 MCP Server (AI Agents)

FastCut ships with a **Model Context Protocol (MCP)** server (`mcp_server.py`) so AI assistants can inspect, transcribe, and cut recordings programmatically.

Exposed tools:
- `get_config` / `set_config` — Read and update FastCut configuration
- `analyze_video` — Detect silence segments and estimate time saved
- `scan_semantic` — Run Whisper transcription & detect repeated takes / fillers
- `cut_video` — Export lossless `.mp4` or NLE timelines (`.fcproj`, `.fcpxml`, `.xml`)
- `detect_editors` / `open_in_editor` — Detect installed NLEs and load timelines
- `browse_recordings` / `get_presets` / `launch_gui`

Run the MCP server over stdio:
```bash
python mcp_server.py
```

---

## 🏗️ Building from Source (Windows `.exe`)

Package FastCut into a standalone Windows distribution using PyInstaller + Inno Setup:
```cmd
build.bat
```
Output is generated in `dist\FastCut\FastCut.exe`.

---

## ☕ Support

If FastCut saves you hours of timeline scrubbing, consider supporting development:

👉 **[buymeacoffee.com/vassity](https://buymeacoffee.com/vassity)**

---

## 📄 License

FastCut is open-source software licensed under the [MIT License](LICENSE).
