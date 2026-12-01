"""
server.py — FastCut Local Backend Engine
High-performance, lossless silence and pause cutter for video & audio.
Free and Open-Source Edition:
  1. Fast Audio-Only Silence Scan (-vn, -sn, -dn): Scans long recordings in seconds.
  2. Lossless ffconcat Stream Slicing (-c copy): 0 re-encoding quality loss, 0 multi-process lag.
  3. Seamless Fallbacks: Automatically uses NVENC or CPU if container timestamps require re-wrapping.
  4. DaVinci Resolve Sliced Timeline: Clean FCPXML 1.9 timeline with dead air trimmed on Track 1.
  5. Portable & Public: Zero hardcoded user paths. Fully configurable export destinations.
"""

import os
import sys
import json
import uuid
import shutil
import socket
import subprocess
import urllib.request
import urllib.error
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, Any, List

from fastapi import FastAPI, HTTPException, Request, BackgroundTasks, UploadFile, File
from fastapi.responses import HTMLResponse, FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
import uvicorn

# Ensure utf-8 stdout
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

# Safe App Paths (compatible with PyInstaller & source)
if getattr(sys, "frozen", False):
    BUNDLE_DIR = Path(sys._MEIPASS)
    APP_DIR = Path(sys.executable).resolve().parent
else:
    BUNDLE_DIR = Path(__file__).resolve().parent
    APP_DIR = Path(__file__).resolve().parent

if str(BUNDLE_DIR) not in sys.path:
    sys.path.insert(0, str(BUNDLE_DIR))

# Sliced FCPXML, Premiere XML & FilmCraft Project Builders
from fcpxml_builder import build_sliced_fcpxml
from premiere_xml_builder import build_premiere_xml
import filmcraft_builder
import license_guard
import editor_integrator
import semantic_engine

APP_VERSION = "1.4.0"

DEFAULT_EXPORT_DIR = str(Path.home() / "Videos" / "Cut")
CONFIG_FILE = APP_DIR / "config.json"
DEFAULT_CONFIG = {
    "recordings_dir": "",
    "export_dir": DEFAULT_EXPORT_DIR,
    "default_intensity": "compact",
    "export_video": False,
    "filmcraft_export_timeline": True,
    "davinci_export_timeline": True,
    "premiere_export_timeline": False,
    "video_render_mode": "studio",
    "auto_load_editor": True,
    "auto_check_updates": True,
    "enable_semantic_cut": False,
    "prune_repetitions": True,
    "prune_custom_fillers": True,
    "custom_filler_words": "so, um, uh, like, you know",
    "prune_bad_words": True,
    "custom_bad_words": ""
}

def load_config() -> Dict[str, Any]:
    cfg = DEFAULT_CONFIG.copy()
    if CONFIG_FILE.exists():
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                cfg.update(data)
        except Exception:
            pass
    return cfg

def save_config(new_cfg: Dict[str, Any]) -> Dict[str, Any]:
    current = load_config()
    current.update(new_cfg)
    try:
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(current, f, indent=2)
    except Exception as e:
        print(f"Error saving config: {e}")
    return current

# Binary Finders for FFmpeg and FFprobe
def get_binary_path(name: str) -> str:
    found = shutil.which(name)
    if found:
        return found
    for base in [APP_DIR, BUNDLE_DIR]:
        cand = base / (f"{name}.exe" if sys.platform == "win32" else name)
        if cand.exists():
            return str(cand)
    local_app = os.environ.get("LOCALAPPDATA", "")
    if local_app:
        winget_pkg = Path(local_app) / "Microsoft" / "WinGet" / "Packages"
        if winget_pkg.exists():
            for cand in winget_pkg.glob(f"**/{name}.exe"):
                return str(cand)
    return name

FFMPEG_BIN = get_binary_path("ffmpeg")
FFPROBE_BIN = get_binary_path("ffprobe")

app = FastAPI(title="FastCut", version="1.0.0")

INTENSITY_PRESETS = {
    "natural": {
        "thresh_db": -34.0,
        "min_silence_sec": 0.55,
        "pad_start": 0.14,
        "pad_end": 0.18,
        "percentage": "25%",
        "description": "Natural breathing room, relaxed pace"
    },
    "compact": {
        "thresh_db": -34.0,
        "min_silence_sec": 0.30,
        "pad_start": 0.12,
        "pad_end": 0.22,
        "percentage": "50%",
        "description": "Broadcast compact pace (>0.30s pauses, +120ms/+220ms vocal decay protection)"
    },
    "super": {
        "thresh_db": -36.0,
        "min_silence_sec": 0.25,
        "pad_start": 0.03,
        "pad_end": 0.05,
        "percentage": "100%",
        "description": "Ultra-dense, zero dead air, high-energy flow"
    }
}

ACTIVE_JOB: Dict[str, Any] = {
    "status": "idle",
    "progress": 0,
    "message": "Ready",
    "result": None
}

class AnalyzeRequest(BaseModel):
    file_path: str
    intensity: str = "compact"
    thresh_db: Optional[float] = None
    auto_thresh: bool = True

class ExportRequest(BaseModel):
    file_path: str
    intensity: str = "compact"
    thresh_db: Optional[float] = None
    auto_thresh: bool = True
    output_dir: Optional[str] = None
    keep_ranges: Optional[List[Dict[str, float]]] = None
    export_video: bool = False
    export_filmcraft: bool = True
    export_davinci: bool = True
    export_premiere: bool = False
    video_render_mode: str = "studio"  # "studio" (frame-accurate, pristine motion) or "stream_copy" (fast)
    enable_semantic_cut: bool = False
    semantic_cuts: Optional[List[Dict[str, Any]]] = None

class SemanticAnalyzeRequest(BaseModel):
    file_path: str
    prune_repetitions: bool = True
    prune_custom_fillers: bool = True
    custom_filler_words: str = "so, um, uh, like, you know"
    prune_bad_words: bool = True
    custom_bad_words: str = ""

class SemanticPreviewRequest(BaseModel):
    keep_ranges: List[Dict[str, float]]
    semantic_cuts: List[Dict[str, Any]]


class OpenFilmcraftRequest(BaseModel):
    fcproj_path: str

class OpenDavinciRequest(BaseModel):
    fcpxml_path: str

class OpenPremiereRequest(BaseModel):
    xml_path: str

class OpenLocationRequest(BaseModel):
    file_path: Optional[str] = None
    folder_type: Optional[str] = "cuts"

class ConfigUpdateRequest(BaseModel):
    recordings_dir: Optional[str] = None
    export_dir: Optional[str] = None
    default_intensity: Optional[str] = None
    export_video: Optional[bool] = None
    filmcraft_export_timeline: Optional[bool] = None
    davinci_export_timeline: Optional[bool] = None
    premiere_export_timeline: Optional[bool] = None
    video_render_mode: Optional[str] = None
    auto_load_editor: Optional[bool] = None
    auto_check_updates: Optional[bool] = None
    enable_semantic_cut: Optional[bool] = None
    prune_repetitions: Optional[bool] = None
    prune_custom_fillers: Optional[bool] = None
    custom_filler_words: Optional[str] = None
    prune_bad_words: Optional[bool] = None
    custom_bad_words: Optional[str] = None

class AutoLoadRequest(BaseModel):
    resolve_fcpxml: Optional[str] = None
    premiere_xml: Optional[str] = None
    clean_file: Optional[str] = None

class LicenseActivationRequest(BaseModel):
    license_key: str

def is_audio_file(path: Path) -> bool:
    audio_extensions = {".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg", ".wma", ".aiff"}
    return path.suffix.lower() in audio_extensions

# In-memory caching for ultra-fast UI response (< 1ms on repeat lookups)
METADATA_CACHE: Dict[str, Dict[str, Any]] = {}
SILENCE_CACHE: Dict[str, List[Dict[str, float]]] = {}
ACTIVE_SUBPROCESSES: set = set()

import atexit

def cleanup_subprocesses():
    for proc in list(ACTIVE_SUBPROCESSES):
        try:
            proc.kill()
        except Exception:
            pass
    ACTIVE_SUBPROCESSES.clear()

atexit.register(cleanup_subprocesses)

def get_video_metadata(path: Path) -> Dict[str, Any]:
    """Single-pass ffprobe extractor with in-memory caching"""
    if not path.exists():
        return {
            "duration": 0.0,
            "width": 1920,
            "height": 1080,
            "fps": 60.0,
            "size_bytes": 0,
            "size_mb": 0.0,
            "has_audio": False,
            "has_video": False,
            "is_audio_only": False,
            "audio_codec": "aac",
            "video_codec": "h264"
        }

    try:
        st = path.stat()
        cache_key = f"{path.resolve()}_{st.st_mtime}_{st.st_size}"
        if cache_key in METADATA_CACHE:
            return METADATA_CACHE[cache_key]
    except Exception:
        cache_key = None

    is_audio = is_audio_file(path)
    meta = {
        "duration": 0.0,
        "width": 1920 if not is_audio else 0,
        "height": 1080 if not is_audio else 0,
        "fps": 60.0 if not is_audio else 0.0,
        "size_bytes": 0,
        "size_mb": 0.0,
        "has_audio": True,
        "has_video": not is_audio,
        "is_audio_only": is_audio,
        "audio_codec": "aac",
        "video_codec": "none" if is_audio else "h264"
    }

    try:
        meta["size_bytes"] = st.st_size
        meta["size_mb"] = round(st.st_size / (1024 * 1024), 2)
    except Exception:
        pass

    creationflags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
    try:
        cmd = [
            FFPROBE_BIN, "-v", "error",
            "-show_entries", "format=duration:stream=codec_type,codec_name,width,height,r_frame_rate,duration,pix_fmt,color_range,color_space",
            "-of", "json",
            str(path)
        ]
        out = subprocess.check_output(cmd, stdin=subprocess.DEVNULL, creationflags=creationflags).decode()
        data = json.loads(out)
        
        fmt_dur = data.get("format", {}).get("duration")
        if fmt_dur:
            try:
                meta["duration"] = round(float(fmt_dur), 3)
            except ValueError:
                pass

        has_v = False
        stream_dur = 0.0
        for s in data.get("streams", []):
            ctype = s.get("codec_type")
            sdur = s.get("duration")
            if sdur:
                try:
                    stream_dur = max(stream_dur, float(sdur))
                except ValueError:
                    pass

            if ctype == "video":
                has_v = True
                meta["has_video"] = True
                meta["is_audio_only"] = False
                meta["width"] = s.get("width", 1920)
                meta["height"] = s.get("height", 1080)
                meta["video_codec"] = s.get("codec_name", "h264")
                meta["pix_fmt"] = s.get("pix_fmt", "yuv420p")
                meta["color_range"] = s.get("color_range", "tv")
                meta["color_space"] = s.get("color_space")
                rate = s.get("r_frame_rate", "60/1")
                if "/" in rate:
                    num, den = rate.split("/")
                    meta["fps"] = round(float(num) / float(den), 2) if float(den) > 0 else 60.0
                else:
                    meta["fps"] = float(rate)
            elif ctype == "audio":
                meta["has_audio"] = True
                meta["audio_codec"] = s.get("codec_name", "aac")

        if not has_v:
            meta["is_audio_only"] = True
            meta["has_video"] = False

        if meta["duration"] <= 0.0 and stream_dur > 0.0:
            meta["duration"] = round(stream_dur, 3)

    except Exception:
        pass

    if cache_key:
        METADATA_CACHE[cache_key] = meta

    return meta

def get_video_duration(path: Path) -> float:
    meta = get_video_metadata(path)
    return meta.get("duration", 0.0)

_NVENC_SUPPORTED = None

def check_nvenc_support() -> bool:
    global _NVENC_SUPPORTED
    if _NVENC_SUPPORTED is not None:
        return _NVENC_SUPPORTED
    try:
        creationflags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
        cmd = [FFMPEG_BIN, "-nostdin", "-f", "lavfi", "-i", "color=c=black:s=256x256:d=0.05", "-c:v", "h264_nvenc", "-f", "null", "-"]
        res = subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=creationflags)
        _NVENC_SUPPORTED = (res.returncode == 0)
    except Exception:
        _NVENC_SUPPORTED = False
    return _NVENC_SUPPORTED

def detect_active_audio_stream(video_path: Path) -> int:
    """Probes audio streams and returns the index of the stream with highest spoken RMS."""
    import re
    try:
        pr = subprocess.run(
            [FFPROBE_BIN, "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0", str(video_path)],
            capture_output=True, text=True
        )
        n_streams = max(1, len([ln for ln in pr.stdout.strip().splitlines() if ln.strip()]))
    except Exception:
        return 0
    if n_streams <= 1:
        return 0
    best_idx, best_mean = 0, -91.0
    for idx in range(min(n_streams, 6)):
        cmd = [FFMPEG_BIN, "-nostdin", "-t", "90", "-i", str(video_path), "-map", f"0:a:{idx}", "-vn", "-af", "volumedetect", "-f", "null", "-"]
        res = subprocess.run(cmd, capture_output=True, text=True)
        m = re.search(r"mean_volume:\s*([-\d.]+)\s*dB", res.stderr)
        mv = float(m.group(1)) if m else -91.0
        if mv > best_mean:
            best_mean = mv
            best_idx = idx
    return best_idx


def detect_silences_ffmpeg(video_path: Path, thresh_db: float, min_duration: float, audio_stream_idx: Optional[int] = None) -> List[Dict[str, float]]:
    """Optimized audio silence scan with active stream selection, 16kHz mono aformat filter, EOF flush, and caching."""
    stream_idx = detect_active_audio_stream(video_path) if audio_stream_idx is None else audio_stream_idx
    cache_key = None
    try:
        st = video_path.stat()
        cache_key = f"{video_path.resolve()}_{st.st_mtime}_{st.st_size}_{round(thresh_db, 1)}_{round(min_duration, 2)}_{stream_idx}"
        if cache_key in SILENCE_CACHE:
            return SILENCE_CACHE[cache_key]
    except Exception:
        pass

    creationflags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
    cmd = [
        FFMPEG_BIN, "-nostdin", "-y", "-vn", "-sn", "-dn",
        "-i", str(video_path),
        "-map", f"0:a:{stream_idx}?",
        "-af", f"aformat=sample_rates=16000:channel_layouts=mono,silencedetect=noise={thresh_db}dB:d={min_duration}",
        "-f", "null", "-"
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stderr=subprocess.PIPE, universal_newlines=True, creationflags=creationflags)
    ACTIVE_SUBPROCESSES.add(proc)
    silences = []
    current_start = None

    try:
        for line in proc.stderr:
            if "silence_start:" in line:
                parts = line.strip().split("silence_start: ")
                if len(parts) > 1:
                    try:
                        current_start = float(parts[1])
                    except ValueError:
                        pass
            elif "silence_end:" in line and current_start is not None:
                parts = line.strip().split("silence_end: ")
                if len(parts) > 1:
                    try:
                        end_val = float(parts[1].split(" |")[0])
                        silences.append({
                            "start": round(current_start, 3),
                            "end": round(end_val, 3),
                            "duration": round(end_val - current_start, 3)
                        })
                    except ValueError:
                        pass
                    current_start = None
        proc.wait()
        if current_start is not None:
            tot = get_video_duration(video_path)
            if tot > current_start:
                silences.append({
                    "start": round(current_start, 3),
                    "end": round(tot, 3),
                    "duration": round(tot - current_start, 3)
                })
    finally:
        ACTIVE_SUBPROCESSES.discard(proc)

    if cache_key:
        SILENCE_CACHE[cache_key] = silences

    return silences

def build_keep_ranges(silences: list, total_duration: float, pad_start: float, pad_end: float) -> List[Dict[str, float]]:
    padded_cuts = []
    for s in silences:
        c_start = s["start"] + pad_end
        c_end = s["end"] - pad_start
        if c_end > c_start:
            padded_cuts.append({"start": max(0.0, c_start), "end": min(total_duration, c_end)})

    if not padded_cuts:
        return [{"start": 0.0, "end": round(total_duration, 3), "duration": round(total_duration, 3)}]

    merged = []
    for c in sorted(padded_cuts, key=lambda x: x["start"]):
        if not merged:
            merged.append(c)
        else:
            prev = merged[-1]
            if c["start"] <= prev["end"]:
                prev["end"] = max(prev["end"], c["end"])
            else:
                merged.append(c)

    keeps = []
    cur = 0.0
    for c in merged:
        if c["start"] > cur:
            dur = round(c["start"] - cur, 3)
            if dur > 0.01:
                keeps.append({"start": round(cur, 3), "end": round(c["start"], 3), "duration": dur})
        cur = c["end"]
    if cur < total_duration:
        dur = round(total_duration - cur, 3)
        if dur > 0.01:
            keeps.append({"start": round(cur, 3), "end": round(total_duration, 3), "duration": dur})

    return keeps

def resolve_export_directory(video_path: Path, target_dir: Optional[Path] = None) -> Path:
    """
    Determines export directory:
    1. Explicit target_dir if provided
    2. Configured export_dir if set and non-empty
    3. Falls back safely to video_path.parent / "cuts" (or video_path.parent)
    """
    if target_dir:
        out = Path(target_dir).resolve()
        out.mkdir(parents=True, exist_ok=True)
        return out

    cfg = load_config()
    cfg_export = cfg.get("export_dir", "").strip()
    if cfg_export:
        out = Path(cfg_export).resolve()
        out.mkdir(parents=True, exist_ok=True)
        return out

    # Default fallback: cuts folder next to original file
    out = (video_path.parent / "cuts").resolve()
    out.mkdir(parents=True, exist_ok=True)
    return out

def export_cut_video_direct(
    video_path: Path,
    intensity: str = "compact",
    thresh_db: Optional[float] = None,
    target_dir: Optional[Path] = None,
    keep_ranges: Optional[List[Dict[str, float]]] = None,
    export_video: bool = False,
    export_filmcraft: bool = True,
    export_davinci: bool = True,
    export_premiere: bool = False,
    video_render_mode: str = "studio",
    enable_semantic_cut: bool = False,
    semantic_cuts: Optional[List[Dict[str, Any]]] = None,
    crossfade_ms: float = 0.0,
    progress_callback = None
) -> Dict[str, Any]:
    video_path = Path(video_path).resolve()
    out_dir = resolve_export_directory(video_path, target_dir)

    preset_cfg = INTENSITY_PRESETS.get(intensity.lower(), INTENSITY_PRESETS["compact"])
    selected_thresh = thresh_db if thresh_db is not None else preset_cfg["thresh_db"]

    total_dur = get_video_duration(video_path)

    # Calculate or reuse keep_ranges
    silences = []
    if keep_ranges is None or len(keep_ranges) == 0:
        if progress_callback: progress_callback(10, "Detecting pause intervals...")
        silences = detect_silences_ffmpeg(video_path, selected_thresh, preset_cfg["min_silence_sec"])
        keep_ranges = build_keep_ranges(silences, total_dur, preset_cfg["pad_start"], preset_cfg["pad_end"])
    else:
        for i in range(len(keep_ranges) - 1):
            gap_dur = keep_ranges[i+1]["start"] - keep_ranges[i]["end"]
            if gap_dur > 0.05:
                silences.append({
                    "start": keep_ranges[i]["end"],
                    "end": keep_ranges[i+1]["start"],
                    "duration": gap_dur
                })

    # Apply AI Semantic Cuts (repetitions, stumbles, custom filler words, bad words) if enabled
    if enable_semantic_cut:
        if semantic_cuts is not None and len(semantic_cuts) > 0:
            active_cuts = [c for c in semantic_cuts if c.get("enabled", True)]
            if progress_callback: progress_callback(18, f"Applying {len(active_cuts)} AI speech cuts (repetitions/words)...")
            keep_ranges = semantic_engine.apply_semantic_cuts_to_keep_ranges(keep_ranges, semantic_cuts)
        else:
            if progress_callback: progress_callback(15, "AI speech scan: finding repetitions, custom words & profanities...")
            cfg = load_config()
            custom_fillers = [w.strip() for w in cfg.get("custom_filler_words", "so, um, uh, like, you know").split(",") if w.strip()]
            custom_bads = [w.strip() for w in cfg.get("custom_bad_words", "").split(",") if w.strip()]
            scan_res = semantic_engine.run_full_semantic_scan(
                video_path,
                prune_repetitions=cfg.get("prune_repetitions", True),
                prune_fillers=cfg.get("prune_custom_fillers", True),
                custom_fillers=custom_fillers,
                prune_bad_words=cfg.get("prune_bad_words", True),
                custom_bad_words=custom_bads
            )
            detected = scan_res.get("detected_items", [])
            if detected:
                keep_ranges = semantic_engine.apply_semantic_cuts_to_keep_ranges(keep_ranges, detected)

    # License & Trial Mode Enforcement
    lic_info = license_guard.get_license_status()
    is_licensed = lic_info.get("is_licensed", False)
    is_trial_export = False
    trial_limit_enabled = getattr(license_guard, "ENABLE_TRIAL_DURATION_LIMIT", False)

    if not is_licensed:
        allowed, trial_reason, trial_meta = license_guard.check_trial_allowance()
        if not allowed:
            raise RuntimeError(trial_reason)

        if trial_limit_enabled:
            trial_limit_sec = 300.0  # 5 minutes
            total_kept_initial = sum(k.get("duration", 0) for k in keep_ranges)
            if total_kept_initial > trial_limit_sec:
                accum_dur = 0.0
                capped_ranges = []
                for k in keep_ranges:
                    if accum_dur + k.get("duration", 0) <= trial_limit_sec:
                        capped_ranges.append(k)
                        accum_dur += k.get("duration", 0)
                    else:
                        remaining = max(0.0, trial_limit_sec - accum_dur)
                        if remaining > 0.5:
                            capped_ranges.append({
                                "start": k["start"],
                                "end": k["start"] + remaining,
                                "duration": remaining
                            })
                            accum_dur += remaining
                        break
                if capped_ranges:
                    keep_ranges = capped_ranges
                    is_trial_export = True
            else:
                is_trial_export = True
        else:
            # Development bypass: allow unlimited duration testing
            is_trial_export = True

    is_audio = is_audio_file(video_path)
    out_ext = video_path.suffix.lower() if is_audio else ".mp4"

    # Export paths
    out_clean = out_dir / f"{video_path.stem}-Cut{out_ext}" if export_video else None
    out_fcproj = out_dir / f"{video_path.stem}-FilmCraft.fcproj" if export_filmcraft else None
    out_xml = out_dir / f"{video_path.stem}-Resolve.fcpxml" if export_davinci else None
    out_premiere_xml = out_dir / f"{video_path.stem}-Premiere.xml" if export_premiere else None

    creationflags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
    total_clean_target = sum(k.get("duration", 0) for k in keep_ranges)
    if total_clean_target <= 0:
        total_clean_target = total_dur

    # Render video stream only if user selected video export
    if export_video and out_clean:
        if progress_callback: progress_callback(25, f"Assembling {len(keep_ranges)} takes via lossless engine...")

        if len(keep_ranges) == 1 and abs(keep_ranges[0]["duration"] - total_dur) < 0.1:
            if progress_callback: progress_callback(60, "No dead-air found. Duplicating source...")
            shutil.copy2(video_path, out_clean)
        else:
            temp_dir = out_dir / f"temp_{uuid.uuid4().hex[:8]}"
            temp_dir.mkdir(parents=True, exist_ok=True)
            concat_file = temp_dir / "edl.txt"

            clean_path = str(video_path.resolve()).replace("\\", "/")
            with open(concat_file, "w", encoding="utf-8") as f:
                f.write("ffconcat version 1.0\n")
                for k in keep_ranges:
                    f.write(f"file '{clean_path}'\n")
                    f.write(f"inpoint {k['start']}\n")
                    f.write(f"outpoint {k['end']}\n")

            err_log_path = temp_dir / "ffmpeg_err.log"
            faststart_args = ["-movflags", "+faststart"] if (out_clean and out_clean.suffix.lower() == ".mp4") else []

            src_meta = get_video_metadata(video_path)
            target_pix_fmt = "yuv420p"
            if src_meta.get("pix_fmt") in ["yuv420p", "yuv420p10le"]:
                target_pix_fmt = src_meta.get("pix_fmt")
            target_color_range = src_meta.get("color_range", "tv")

            if not is_audio and video_render_mode == "studio":
                # STUDIO MASTER QUALITY: Pristine 1:1 motion and frame-accurate slicing
                # Unconstrained bitrate (-b:v 0, maxrate 150M) eliminates compression blur on motion
                use_nvenc = check_nvenc_support()
                if use_nvenc:
                    vcodec_args = [
                        "-c:v", "h264_nvenc",
                        "-preset", "p7",
                        "-tune", "hq",
                        "-rc:v", "vbr",
                        "-cq", "14",
                        "-b:v", "0",
                        "-maxrate", "150M",
                        "-bufsize", "150M",
                        "-pix_fmt", target_pix_fmt,
                        "-c:a", "aac",
                        "-b:a", "320k",
                        "-ar", "48000"
                    ]
                    if target_color_range in ["pc", "tv"]:
                        vcodec_args.extend(["-color_range", target_color_range])
                    render_label = "Studio Master NVENC hardware rendering (Pristine 1:1 motion & color)..."
                else:
                    vcodec_args = [
                        "-c:v", "libx264",
                        "-preset", "medium",
                        "-crf", "14",
                        "-pix_fmt", target_pix_fmt,
                        "-c:a", "aac",
                        "-b:a", "320k",
                        "-ar", "48000"
                    ]
                    if target_color_range in ["pc", "tv"]:
                        vcodec_args.extend(["-color_range", target_color_range])
                    render_label = "Studio Master CPU rendering (CRF 14, pristine 1:1 motion & color)..."

                if progress_callback: progress_callback(35, render_label)

                cmd_render = [
                    FFMPEG_BIN, "-nostdin", "-y",
                    "-loglevel", "error",
                    "-fflags", "+genpts+discardcorrupt",
                    "-progress", "pipe:1",
                    "-f", "concat", "-safe", "0",
                    "-i", str(concat_file),
                    "-avoid_negative_ts", "make_zero"
                ] + vcodec_args + faststart_args + [str(out_clean)]

                with open(err_log_path, "w+", encoding="utf-8") as f_err:
                    proc = subprocess.Popen(
                        cmd_render,
                        stdin=subprocess.DEVNULL,
                        stdout=subprocess.PIPE,
                        stderr=f_err,
                        text=True,
                        creationflags=creationflags
                    )
                    ACTIVE_SUBPROCESSES.add(proc)
                    try:
                        for line in proc.stdout:
                            line = line.strip()
                            if line.startswith("out_time_us="):
                                try:
                                    us = int(line.split("=")[1])
                                    sec = us / 1_000_000.0
                                    if total_clean_target > 0:
                                        pct = min(88, 30 + int((sec / total_clean_target) * 58))
                                        if progress_callback:
                                            m_cur = int(sec // 60)
                                            s_cur = int(sec % 60)
                                            m_tot = int(total_clean_target // 60)
                                            s_tot = int(total_clean_target % 60)
                                            progress_callback(pct, f"Studio rendering: {m_cur:02d}:{s_cur:02d} / {m_tot:02d}:{s_tot:02d} ({pct}%)")
                                except (ValueError, IndexError):
                                    pass
                        proc.wait()
                    finally:
                        ACTIVE_SUBPROCESSES.discard(proc)

                if proc.returncode != 0:
                    err_content = ""
                    try:
                        with open(err_log_path, "r", encoding="utf-8") as f:
                            err_content = f.read()
                    except Exception: pass
                    try: concat_file.unlink()
                    except Exception: pass
                    try: err_log_path.unlink()
                    except Exception: pass
                    try: temp_dir.rmdir()
                    except Exception: pass
                    raise RuntimeError(f"FFmpeg Studio render error: {err_content[-400:]}")
            else:
                if progress_callback: progress_callback(50, "Lossless stream cutting in progress...")
                cmd_copy = [
                    FFMPEG_BIN, "-nostdin", "-y",
                    "-loglevel", "error",
                    "-progress", "pipe:1",
                    "-f", "concat", "-safe", "0",
                    "-i", str(concat_file),
                    "-c", "copy"
                ] + faststart_args + [str(out_clean)]

                with open(err_log_path, "w+", encoding="utf-8") as f_err:
                    proc = subprocess.Popen(
                        cmd_copy,
                        stdin=subprocess.DEVNULL,
                        stdout=subprocess.PIPE,
                        stderr=f_err,
                        text=True,
                        creationflags=creationflags
                    )
                    ACTIVE_SUBPROCESSES.add(proc)

                    try:
                        for line in proc.stdout:
                            line = line.strip()
                            if line.startswith("out_time_us="):
                                try:
                                    us = int(line.split("=")[1])
                                    sec = us / 1_000_000.0
                                    if total_clean_target > 0:
                                        pct = min(88, 30 + int((sec / total_clean_target) * 58))
                                        if progress_callback:
                                            m_cur = int(sec // 60)
                                            s_cur = int(sec % 60)
                                            m_tot = int(total_clean_target // 60)
                                            s_tot = int(total_clean_target % 60)
                                            progress_callback(pct, f"Lossless cutting: {m_cur:02d}:{s_cur:02d} / {m_tot:02d}:{s_tot:02d} ({pct}%)")
                                except (ValueError, IndexError):
                                    pass

                        proc.wait()
                    finally:
                        ACTIVE_SUBPROCESSES.discard(proc)

            # Fallback engine: NVENC or CPU encode if container timestamps forbid copy
            if proc.returncode != 0:
                if progress_callback: progress_callback(60, "Lossless copy unsupported by container; encoding stream...")
                use_nvenc = check_nvenc_support() if not is_audio else False
                if is_audio:
                    vcodec_args = ["-c:a", "aac", "-b:a", "320k"]
                elif use_nvenc:
                    vcodec_args = [
                        "-c:v", "h264_nvenc", "-preset", "p7", "-tune", "hq",
                        "-rc:v", "vbr", "-cq", "14", "-b:v", "0", "-maxrate", "150M", "-bufsize", "150M",
                        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "320k"
                    ]
                else:
                    vcodec_args = [
                        "-c:v", "libx264", "-preset", "medium", "-crf", "14",
                        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "320k"
                    ]

                cmd_fallback = [
                    FFMPEG_BIN, "-nostdin", "-y",
                    "-loglevel", "error",
                    "-fflags", "+genpts+discardcorrupt",
                    "-progress", "pipe:1",
                    "-f", "concat", "-safe", "0",
                    "-i", str(concat_file),
                    "-avoid_negative_ts", "make_zero"
                ] + vcodec_args + faststart_args + [str(out_clean)]

                with open(err_log_path, "w+", encoding="utf-8") as f_err_fb:
                    proc_fb = subprocess.Popen(
                        cmd_fallback,
                        stdin=subprocess.DEVNULL,
                        stdout=subprocess.PIPE,
                        stderr=f_err_fb,
                        text=True,
                        creationflags=creationflags
                    )
                    ACTIVE_SUBPROCESSES.add(proc_fb)
                    try:
                        for line in proc_fb.stdout:
                            line = line.strip()
                            if line.startswith("out_time_us="):
                                try:
                                    us = int(line.split("=")[1])
                                    sec = us / 1_000_000.0
                                    if total_clean_target > 0:
                                        pct = min(88, 30 + int((sec / total_clean_target) * 58))
                                        if progress_callback:
                                            progress_callback(pct, f"Hardware encoding: {sec:.1f}s / {total_clean_target:.1f}s ({pct}%)")
                                except (ValueError, IndexError):
                                    pass

                        proc_fb.wait()
                    finally:
                        ACTIVE_SUBPROCESSES.discard(proc_fb)

                if proc_fb.returncode != 0:
                    err_content = ""
                    try:
                        with open(err_log_path, "r", encoding="utf-8") as f:
                            err_content = f.read()
                    except Exception: pass
                    try: concat_file.unlink()
                    except Exception: pass
                    try: err_log_path.unlink()
                    except Exception: pass
                    try: temp_dir.rmdir()
                    except Exception: pass
                    raise RuntimeError(f"FFmpeg render error: {err_content[-400:]}")

            # Cleanup temp directory
            try: concat_file.unlink()
            except Exception: pass
            try: err_log_path.unlink()
            except Exception: pass
            try: temp_dir.rmdir()
            except Exception: pass

    src_meta = get_video_metadata(video_path)
    clean_dur = round(total_clean_target, 3)

    # Build FilmCraft Sliced Project (.fcproj)
    filmcraft_generated = None
    if export_filmcraft and out_fcproj:
        if progress_callback: progress_callback(90, "Generating FilmCraft sliced timeline (.fcproj)...")
        clean_fps = float(src_meta.get("fps", 60.0)) if src_meta.get("fps") else 60.0
        try:
            filmcraft_builder.build_sliced_fcproj(
                video_path=video_path,
                keep_ranges=keep_ranges,
                out_fcproj_path=out_fcproj,
                fps=clean_fps,
                width=src_meta.get("width", 1920),
                height=src_meta.get("height", 1080),
                project_name=video_path.stem,
                crossfade_ms=crossfade_ms
            )
            filmcraft_generated = str(out_fcproj.resolve())
        except Exception as e:
            logger.warning(f"Failed to generate FilmCraft project: {e}")

    # Build DaVinci Resolve Sliced FCPXML Timeline (Track 1 sliced)
    xml_generated = None
    if export_davinci and out_xml:
        if progress_callback: progress_callback(93, "Generating DaVinci Resolve sliced timeline...")
        clean_fps = int(round(src_meta.get("fps", 60))) if src_meta.get("fps") else 60
        build_sliced_fcpxml(
            video_path=video_path,
            keep_ranges=keep_ranges,
            out_xml_path=out_xml,
            fps=clean_fps,
            width=src_meta.get("width", 1920),
            height=src_meta.get("height", 1080),
            total_source_duration=total_dur,
            is_audio_only=is_audio
        )
        xml_generated = str(out_xml.resolve())

    # Build Adobe Premiere Pro Sliced XML Timeline (Track 1 sliced)
    premiere_generated = None
    if export_premiere and out_premiere_xml:
        if progress_callback: progress_callback(96, "Generating Adobe Premiere Pro sliced timeline...")
        clean_fps = int(round(src_meta.get("fps", 60))) if src_meta.get("fps") else 60
        build_premiere_xml(
            video_path=video_path,
            keep_ranges=keep_ranges,
            out_xml_path=out_premiere_xml,
            fps=clean_fps,
            width=src_meta.get("width", 1920),
            height=src_meta.get("height", 1080),
            total_source_duration=total_dur,
            is_audio_only=is_audio
        )
        premiere_generated = str(out_premiere_xml.resolve())

    # Record trial export completion to start 7-day cooldown
    if is_trial_export:
        license_guard.record_trial_export_completion(clean_dur)

    if progress_callback: progress_callback(100, "Export Complete!")

    return {
        "status": "success",
        "clean_file": str(out_clean.resolve()) if out_clean else None,
        "clean_mp4": str(out_clean.resolve()) if out_clean else None,
        "filmcraft_fcproj": filmcraft_generated,
        "fcproj_file": filmcraft_generated,
        "resolve_fcpxml": xml_generated,
        "premiere_xml": premiere_generated,
        "clean_duration_sec": clean_dur,
        "total_duration_sec": total_dur,
        "time_saved_pct": round(((total_dur - clean_dur) / total_dur) * 100, 1) if total_dur > 0 else 0,
        "is_trial_export": is_trial_export,
        "is_licensed": is_licensed,
        "trial_limit_sec": trial_limit_sec if is_trial_export else None,
        "trial_status": license_guard.get_trial_status() if not is_licensed else None
    }


def execute_export_job(p: Path, req: ExportRequest):
    global ACTIVE_JOB
    try:
        ACTIVE_JOB["status"] = "processing"
        ACTIVE_JOB["progress"] = 5
        ACTIVE_JOB["message"] = "Initializing lossless render pipeline..."

        def update_cb(pct, msg):
            ACTIVE_JOB["progress"] = pct
            ACTIVE_JOB["message"] = msg

        preset_cfg = INTENSITY_PRESETS.get(req.intensity.lower(), INTENSITY_PRESETS["compact"])
        thresh = req.thresh_db if (req.thresh_db is not None and not req.auto_thresh) else preset_cfg["thresh_db"]

        target_dir = Path(req.output_dir) if (req.output_dir and req.output_dir.strip()) else None

        res = export_cut_video_direct(
            video_path=p,
            intensity=req.intensity,
            thresh_db=thresh,
            target_dir=target_dir,
            keep_ranges=req.keep_ranges,
            export_video=req.export_video,
            export_filmcraft=req.export_filmcraft,
            export_davinci=req.export_davinci,
            export_premiere=req.export_premiere,
            video_render_mode=getattr(req, "video_render_mode", "studio"),
            enable_semantic_cut=getattr(req, "enable_semantic_cut", False),
            semantic_cuts=getattr(req, "semantic_cuts", None),
            progress_callback=update_cb
        )

        ACTIVE_JOB["status"] = "done"
        ACTIVE_JOB["progress"] = 100
        ACTIVE_JOB["message"] = "Export Complete!"
        ACTIVE_JOB["result"] = res

    except Exception as e:
        ACTIVE_JOB["status"] = "error"
        ACTIVE_JOB["message"] = str(e)


# CONFIG API ENDPOINTS

@app.get("/api/config")
def get_config_endpoint():
    return load_config()

@app.post("/api/config")
def set_config_endpoint(req: ConfigUpdateRequest):
    update_data = {}
    if req.recordings_dir is not None:
        update_data["recordings_dir"] = req.recordings_dir
    if req.export_dir is not None:
        update_data["export_dir"] = req.export_dir
    if req.default_intensity is not None:
        update_data["default_intensity"] = req.default_intensity
    if req.davinci_export_timeline is not None:
        update_data["davinci_export_timeline"] = req.davinci_export_timeline
    if req.premiere_export_timeline is not None:
        update_data["premiere_export_timeline"] = req.premiere_export_timeline
    if req.filmcraft_export_timeline is not None:
        update_data["filmcraft_export_timeline"] = req.filmcraft_export_timeline
    if req.video_render_mode is not None:
        update_data["video_render_mode"] = req.video_render_mode
    if req.export_video is not None:
        update_data["export_video"] = req.export_video
    if req.auto_load_editor is not None:
        update_data["auto_load_editor"] = req.auto_load_editor
    if req.auto_check_updates is not None:
        update_data["auto_check_updates"] = req.auto_check_updates
    if req.enable_semantic_cut is not None:
        update_data["enable_semantic_cut"] = req.enable_semantic_cut
    if req.prune_repetitions is not None:
        update_data["prune_repetitions"] = req.prune_repetitions
    if req.prune_custom_fillers is not None:
        update_data["prune_custom_fillers"] = req.prune_custom_fillers
    if req.custom_filler_words is not None:
        update_data["custom_filler_words"] = req.custom_filler_words
    if req.prune_bad_words is not None:
        update_data["prune_bad_words"] = req.prune_bad_words
    if req.custom_bad_words is not None:
        update_data["custom_bad_words"] = req.custom_bad_words
    return save_config(update_data)

@app.post("/api/browse-folder")
def browse_folder_endpoint(target_key: str = "export_dir"):
    try:
        import tkinter as tk
        from tkinter import filedialog
        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        title = "Select Export Destination Folder" if target_key == "export_dir" else "Select Recordings Folder"
        chosen = filedialog.askdirectory(title=title)
        root.destroy()
        if chosen and os.path.exists(chosen):
            updated = save_config({target_key: str(Path(chosen).resolve())})
            return {"status": "success", "folder": str(Path(chosen).resolve()), "config": updated}
        return {"status": "cancelled"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Folder picker error: {e}")


# MEDIA & ACTION API ENDPOINTS

@app.post("/api/native-browse")
def native_browse():
    try:
        import tkinter as tk
        from tkinter import filedialog
        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        file_path = filedialog.askopenfilename(
            title="Select Video or Audio File to Cut",
            filetypes=[
                ("Media files", "*.mp4;*.mov;*.mkv;*.avi;*.webm;*.wav;*.mp3;*.m4a;*.flac;*.aac;*.ogg"),
                ("Video files", "*.mp4;*.mov;*.mkv;*.avi;*.webm"),
                ("Audio files", "*.wav;*.mp3;*.m4a;*.flac;*.aac;*.ogg"),
                ("All files", "*.*")
            ]
        )
        root.destroy()
        if file_path and os.path.exists(file_path):
            p = Path(file_path)
            meta = get_video_metadata(p)
            return {
                "file_path": str(p.resolve()),
                "file_name": p.name,
                "size_mb": meta["size_mb"],
                "metadata": meta
            }
        return {"file_path": None}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"File dialog error: {e}")

@app.post("/api/inspect")
def inspect_file(req: Dict[str, str]):
    path_str = req.get("file_path")
    if not path_str:
        raise HTTPException(status_code=400, detail="Missing file_path")
    p = Path(path_str)
    if not p.exists():
        raise HTTPException(status_code=404, detail="File not found")
    meta = get_video_metadata(p)
    return {
        "file_path": str(p.resolve()),
        "file_name": p.name,
        "metadata": meta
    }

@app.post("/api/upload")
async def upload_file(file: UploadFile = File(...)):
    try:
        cfg = load_config()
        cfg_rec = cfg.get("recordings_dir", "").strip()
        dest_dir = Path(cfg_rec) if cfg_rec else (APP_DIR / "uploads")
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest = dest_dir / file.filename
        with open(dest, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        meta = get_video_metadata(dest)
        return {
            "file_path": str(dest.resolve()),
            "file_name": dest.name,
            "size_mb": meta["size_mb"],
            "metadata": meta
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Upload error: {e}")

def _native_open(target_path: Path):
    if sys.platform == "win32":
        os.startfile(str(target_path))
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(target_path)])
    else:
        subprocess.Popen(["xdg-open", str(target_path)])

def _native_reveal(target_path: Path):
    if sys.platform == "win32":
        subprocess.Popen(["explorer.exe", f"/select,{str(target_path)}"])
    elif sys.platform == "darwin":
        subprocess.Popen(["open", "-R", str(target_path)])
    else:
        parent = target_path.parent if target_path.is_file() else target_path
        subprocess.Popen(["xdg-open", str(parent)])

@app.get("/api/open-folder")
@app.post("/api/open-folder")
def open_folder(folder_type: str = "cuts"):
    try:
        cfg = load_config()
        cfg_export = cfg.get("export_dir", "").strip()
        if cfg_export:
            target = Path(cfg_export).resolve()
        else:
            target = (APP_DIR / "cuts").resolve()
        target.mkdir(parents=True, exist_ok=True)
        _native_open(target)
        return {"status": "success", "folder": str(target)}
    except Exception as e:
        return {"status": "error", "message": str(e)}

@app.post("/api/open-file-location")
def open_file_location(req: OpenLocationRequest):
    try:
        if not req.file_path:
            return open_folder()
        p = Path(req.file_path).resolve()
        if p.exists() and p.is_file():
            _native_reveal(p)
        elif p.exists():
            _native_open(p)
        else:
            if p.parent.exists():
                _native_open(p.parent)
            else:
                return open_folder()
        return {"status": "success"}
    except Exception as e:
        return {"status": "error", "message": str(e)}

@app.get("/api/editor/detect")
def detect_editors_endpoint():
    try:
        editors = editor_integrator.detect_open_editors()
        return {"status": "success", "editors": editors}
    except Exception as e:
        return {"status": "error", "message": str(e), "editors": []}

@app.post("/api/editor/auto-load")
def auto_load_endpoint(req: AutoLoadRequest):
    try:
        res = editor_integrator.auto_load_exported_files(
            resolve_fcpxml=req.resolve_fcpxml,
            premiere_xml=req.premiere_xml,
            clean_file=req.clean_file
        )
        return res
    except Exception as e:
        return {"status": "error", "message": str(e)}

@app.post("/api/filmcraft/open")
def open_filmcraft(req: OpenFilmcraftRequest):
    try:
        fcproj_p = Path(req.fcproj_path).resolve() if req.fcproj_path else None
        filmcraft_bin = filmcraft_builder.get_filmcraft_app()

        if filmcraft_bin and fcproj_p and fcproj_p.exists():
            subprocess.Popen([filmcraft_bin, str(fcproj_p)])
            msg = "Project opened in FilmCraft!"
        elif fcproj_p and fcproj_p.exists():
            _native_reveal(fcproj_p)
            msg = "FilmCraft project revealed. Open it with FilmCraft."
        else:
            open_folder("cuts")
            msg = "Export folder opened."

        return {"status": "success", "message": msg}
    except Exception as e:
        return {"status": "error", "message": str(e)}

@app.post("/api/davinci/open")
def open_davinci(req: OpenDavinciRequest):
    try:
        fcpxml_p = Path(req.fcpxml_path).resolve() if req.fcpxml_path else None
        
        editors = editor_integrator.detect_open_editors()
        davinci_running = any(e['type'] == 'davinci' for e in editors)

        if davinci_running and fcpxml_p and fcpxml_p.exists():
            res = editor_integrator.import_to_davinci_resolve(fcpxml_p, is_timeline=True)
            if res.get("status") == "success":
                return res
        
        # Standard DaVinci Resolve install locations
        resolve_candidates = [
            Path(r"C:\Program Files\Blackmagic Design\DaVinci Resolve\Resolve.exe"),
            Path(r"C:\Program Files (x86)\Blackmagic Design\DaVinci Resolve\Resolve.exe")
        ]
        resolve_bin = next((c for c in resolve_candidates if c.exists()), None)
        
        if resolve_bin and not davinci_running:
            subprocess.Popen([str(resolve_bin)])
        
        if fcpxml_p and fcpxml_p.exists():
            _native_reveal(fcpxml_p)
            msg = "Timeline ready! In DaVinci Resolve, press Ctrl+Shift+I to import this timeline."
        else:
            open_folder("cuts")
            msg = "Export folder opened. In DaVinci Resolve, press Ctrl+Shift+I to import timeline."
            
        return {"status": "success", "message": msg}
    except Exception as e:
        return {"status": "error", "message": str(e)}

@app.post("/api/premiere/open")
def open_premiere(req: OpenPremiereRequest):
    try:
        xml_p = Path(req.xml_path).resolve() if req.xml_path else None
        
        editors = editor_integrator.detect_open_editors()
        premiere_running = any(e['type'] == 'premiere' for e in editors)

        if premiere_running and xml_p and xml_p.exists():
            res = editor_integrator.import_to_premiere_pro(xml_p, is_timeline=True)
            if res.get("status") == "success":
                return res
        
        # Standard Adobe Premiere Pro install candidates
        premiere_candidates = [
            Path(r"C:\Program Files\Adobe\Adobe Premiere Pro 2026\Adobe Premiere Pro.exe"),
            Path(r"C:\Program Files\Adobe\Adobe Premiere Pro 2025\Adobe Premiere Pro.exe"),
            Path(r"C:\Program Files\Adobe\Adobe Premiere Pro 2024\Adobe Premiere Pro.exe"),
            Path(r"C:\Program Files\Adobe\Adobe Premiere Pro 2023\Adobe Premiere Pro.exe"),
            Path(r"C:\Program Files\Adobe\Adobe Premiere Pro 2022\Adobe Premiere Pro.exe"),
            Path(r"C:\Program Files\Adobe\Adobe Premiere Pro CC\Adobe Premiere Pro.exe"),
        ]
        adobe_dir = Path(r"C:\Program Files\Adobe")
        if adobe_dir.exists():
            for p in adobe_dir.glob("**/Adobe Premiere Pro.exe"):
                if p not in premiere_candidates:
                    premiere_candidates.append(p)
                    
        premiere_bin = next((c for c in premiere_candidates if c.exists()), None)
        
        if premiere_bin and not premiere_running:
            subprocess.Popen([str(premiere_bin)])
        
        if xml_p and xml_p.exists():
            _native_reveal(xml_p)
            msg = "Premiere Pro XML ready! In Premiere Pro, choose File > Import (Ctrl+I) to import this sequence."
        else:
            open_folder("cuts")
            msg = "Export folder opened. In Premiere Pro, choose File > Import to import the sequence."
            
        return {"status": "success", "message": msg}
    except Exception as e:
        return {"status": "error", "message": str(e)}

# LICENSE API ENDPOINTS

@app.get("/api/license/status")
def get_license_status_endpoint():
    return license_guard.get_license_status()

@app.post("/api/license/activate")
def activate_license_endpoint(req: LicenseActivationRequest):
    success, msg, status = license_guard.activate_license(req.license_key)
    if not success:
        raise HTTPException(status_code=400, detail=msg)
    return {"status": "success", "message": msg, "license": status}

@app.post("/api/license/deactivate")
def deactivate_license_endpoint():
    success, msg = license_guard.deactivate_license()
    return {"status": "success" if success else "error", "message": msg}

@app.get("/api/trial/status")
def get_trial_status_endpoint():
    return license_guard.get_trial_status()

@app.get("/api/check-update")
def check_update_endpoint():
    """Checks GitHub Releases for latest FastCut Pro version."""
    url = "https://api.github.com/repos/777Business/FastCut-Releases/releases/latest"
    req = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github.v3+json",
            "User-Agent": f"FastCut-Desktop/{APP_VERSION}"
        }
    )
    try:
        with urllib.request.urlopen(req, timeout=4) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            tag = data.get("tag_name", "").lstrip("v")
            curr = APP_VERSION.lstrip("v")
            update_available = False
            if tag and tag != curr:
                def parse_v(v_str):
                    return [int(x) for x in v_str.split(".") if x.isdigit()]
                try:
                    update_available = parse_v(tag) > parse_v(curr)
                except Exception:
                    update_available = (tag != curr)

            download_url = f"https://github.com/777Business/FastCut-Releases/releases/download/v{tag}/FastCut_Setup_v{tag}.exe" if tag else "https://github.com/777Business/FastCut-Releases/releases"
            return {
                "current_version": APP_VERSION,
                "latest_version": data.get("tag_name", APP_VERSION),
                "update_available": update_available,
                "release_name": data.get("name", ""),
                "html_url": data.get("html_url", "https://github.com/777Business/FastCut-Releases/releases"),
                "download_url": download_url
            }
    except Exception as e:
        return {
            "current_version": APP_VERSION,
            "latest_version": APP_VERSION,
            "update_available": False,
            "error": str(e)
        }

@app.post("/api/reset-job")
def reset_job():
    global ACTIVE_JOB
    ACTIVE_JOB["status"] = "idle"
    ACTIVE_JOB["progress"] = 0
    ACTIVE_JOB["message"] = "Ready"
    ACTIVE_JOB["result"] = None
    return {"status": "success"}

@app.post("/api/analyze")
def analyze(req: AnalyzeRequest):
    p = Path(req.file_path)
    if not p.exists():
        raise HTTPException(status_code=404, detail="Media file not found")

    cfg = INTENSITY_PRESETS.get(req.intensity.lower(), INTENSITY_PRESETS["compact"])
    thresh = req.thresh_db if (req.thresh_db is not None and not req.auto_thresh) else cfg["thresh_db"]

    total_dur = get_video_duration(p)
    metadata = get_video_metadata(p)
    silences = detect_silences_ffmpeg(p, thresh, cfg["min_silence_sec"])
    keep_ranges = build_keep_ranges(silences, total_dur, cfg["pad_start"], cfg["pad_end"])

    kept_dur = sum(k["duration"] for k in keep_ranges)
    cut_dur = total_dur - kept_dur

    return {
        "file_name": p.name,
        "file_path": str(p.resolve()),
        "metadata": metadata,
        "total_duration": total_dur,
        "kept_duration": kept_dur,
        "cut_duration": cut_dur,
        "time_saved_pct": round((cut_dur / total_dur) * 100, 1) if total_dur > 0 else 0,
        "silence_count": len(silences),
        "keep_ranges": keep_ranges,
        "silences": silences,
        "preset": req.intensity,
        "thresh_db": thresh
    }

@app.post("/api/export")
def export_cut(req: ExportRequest, background_tasks: BackgroundTasks):
    global ACTIVE_JOB
    p = Path(req.file_path)
    if not p.exists():
        raise HTTPException(status_code=404, detail="Media file not found")

    cfg = load_config()
    export_dir_str = (req.output_dir or "").strip() or cfg.get("export_dir", "").strip()
    if not export_dir_str:
        raise HTTPException(status_code=400, detail="Export destination folder is required. Please choose an export destination folder before exporting.")

    if ACTIVE_JOB["status"] == "processing":
        raise HTTPException(status_code=400, detail="A cut job is already processing")

    background_tasks.add_task(execute_export_job, p, req)
    return {"status": "started", "message": "Export initiated in background"}

@app.get("/api/progress")
def get_progress():
    return ACTIVE_JOB

@app.post("/api/semantic/scan")
def scan_semantic_endpoint(req: SemanticAnalyzeRequest):
    p = Path(req.file_path)
    if not p.exists():
        raise HTTPException(status_code=404, detail="Media file not found")

    custom_fillers = [w.strip() for w in req.custom_filler_words.split(",") if w.strip()]
    custom_bads = [w.strip() for w in req.custom_bad_words.split(",") if w.strip()]

    try:
        res = semantic_engine.run_full_semantic_scan(
            media_path=p,
            prune_repetitions=req.prune_repetitions,
            prune_fillers=req.prune_custom_fillers,
            custom_fillers=custom_fillers,
            prune_bad_words=req.prune_bad_words,
            custom_bad_words=custom_bads
        )
        return res
    except Exception as e:
        logger.error(f"Semantic scan error: {e}")
        raise HTTPException(status_code=500, detail=f"Speech analysis failed: {str(e)}")

@app.post("/api/semantic/preview-ranges")
def preview_semantic_ranges_endpoint(req: SemanticPreviewRequest):
    try:
        refined = semantic_engine.apply_semantic_cuts_to_keep_ranges(req.keep_ranges, req.semantic_cuts)
        raw_kept = sum(k.get("duration", 0) for k in req.keep_ranges)
        refined_kept = sum(k.get("duration", 0) for k in refined)
        ai_cut_sec = max(0.0, round(raw_kept - refined_kept, 2))
        return {
            "status": "success",
            "keep_ranges": refined,
            "raw_duration": round(raw_kept, 2),
            "refined_duration": round(refined_kept, 2),
            "ai_time_saved_sec": ai_cut_sec
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to calculate preview: {str(e)}")

@app.get("/api/stream")
def stream_video(path: str):
    p = Path(path)
    if not p.exists():
        raise HTTPException(status_code=404, detail="File not found")
    ext = p.suffix.lower()
    media_map = {
        ".mp4": "video/mp4",
        ".webm": "video/webm",
        ".mov": "video/quicktime",
        ".mkv": "video/x-matroska",
        ".mp3": "audio/mpeg",
        ".wav": "audio/wav",
        ".m4a": "audio/mp4",
        ".aac": "audio/aac",
        ".ogg": "audio/ogg",
        ".flac": "audio/flac"
    }
    media_type = media_map.get(ext, "video/mp4")
    return FileResponse(p, media_type=media_type)

static_dir = BUNDLE_DIR / "static"
if not static_dir.exists():
    static_dir = APP_DIR / "static"
app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

@app.get("/")
def index():
    return FileResponse(static_dir / "index.html")

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8586)
