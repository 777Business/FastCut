"""
mcp_server.py — Model Context Protocol (MCP) Server for FastCut Pro
Exposes FastCut Pro automation tools to AI agents, Antigravity, Claude Desktop, Cursor, and IDEs.
Supports frame-accurate Studio Master Quality, lossless stream cutting, DaVinci Resolve & Premiere Pro timeline exports,
and seamless in-process NLE auto-loading.
"""

import os
import sys
import json
import subprocess
from pathlib import Path
from typing import Optional, Dict, Any, List

from fastmcp import FastMCP

# Ensure app directory in sys.path
APP_DIR = Path(__file__).resolve().parent
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

import server
import editor_integrator

# Initialize FastMCP
mcp = FastMCP(
    "FastCut",
    instructions="High-performance silence & dead-air video/audio cutter with frame-accurate Studio Master rendering, DaVinci Resolve & Premiere Pro timeline generation, and live editor auto-loading."
)


@mcp.tool()
def get_config() -> Dict[str, Any]:
    """
    Get current persistent configuration for FastCut Pro, including source recordings folder, export destination folder, and editor preferences.
    """
    return server.load_config()


@mcp.tool()
def set_config(
    recordings_dir: Optional[str] = None,
    export_dir: Optional[str] = None,
    default_intensity: Optional[str] = None,
    auto_load_editor: Optional[bool] = None
) -> Dict[str, Any]:
    """
    Update and persist configuration for FastCut Pro (saved across sessions).
    
    Args:
        recordings_dir: Default folder for raw screen and camera recordings.
        export_dir: Default destination folder where cut videos will always be saved.
        default_intensity: Default cutting preset ('natural', 'compact', 'super').
        auto_load_editor: Whether to automatically send clean timelines to DaVinci Resolve/Premiere Pro.
    """
    updates = {}
    if recordings_dir is not None: updates["recordings_dir"] = recordings_dir
    if export_dir is not None: updates["export_dir"] = export_dir
    if default_intensity is not None: updates["default_intensity"] = default_intensity
    if auto_load_editor is not None: updates["auto_load_editor"] = auto_load_editor
    return server.save_config(updates)


@mcp.tool()
def analyze_video(
    file_path: str,
    intensity: str = "compact",
    thresh_db: Optional[float] = None,
    min_silence_sec: Optional[float] = None,
    pad_start: Optional[float] = None,
    pad_end: Optional[float] = None
) -> Dict[str, Any]:
    """
    Inspect a video or audio file and detect all silence intervals.
    Returns duration, kept duration, cut duration, time saved %, and silence intervals without modifying the file.
    
    Args:
        file_path: Absolute path to the source video or audio file (.mp4, .mov, .mkv, .wav, .mp3, etc.).
        intensity: Silence compact preset ('natural', 'compact', 'super'). Default is 'compact'.
        thresh_db: Optional custom noise threshold in decibels (e.g. -35.0).
        min_silence_sec: Optional minimum pause duration in seconds to treat as silence.
        pad_start: Padding before speech resumes in seconds (e.g. 0.08 for +80ms).
        pad_end: Padding after speech ends in seconds (e.g. 0.12 for +120ms).
    """
    p = Path(file_path)
    if not p.exists():
        return {"error": f"Media file not found: {file_path}"}

    cfg = server.INTENSITY_PRESETS.get(intensity.lower(), server.INTENSITY_PRESETS["compact"])
    selected_thresh = thresh_db if thresh_db is not None else cfg["thresh_db"]
    selected_min_dur = min_silence_sec if min_silence_sec is not None else cfg["min_silence_sec"]
    selected_pad_start = pad_start if pad_start is not None else cfg["pad_start"]
    selected_pad_end = pad_end if pad_end is not None else cfg["pad_end"]

    total_dur = server.get_video_duration(p)
    metadata = server.get_video_metadata(p)
    silences = server.detect_silences_ffmpeg(p, selected_thresh, selected_min_dur)
    keep_ranges = server.build_keep_ranges(silences, total_dur, selected_pad_start, selected_pad_end)

    kept_dur = sum(k["duration"] for k in keep_ranges)
    cut_dur = total_dur - kept_dur
    saved_pct = round((cut_dur / total_dur) * 100, 1) if total_dur > 0 else 0

    return {
        "status": "success",
        "file_name": p.name,
        "file_path": str(p.resolve()),
        "is_audio_only": metadata.get("is_audio_only", False),
        "metadata": metadata,
        "total_duration_sec": round(total_dur, 2),
        "kept_duration_sec": round(kept_dur, 2),
        "cut_duration_sec": round(cut_dur, 2),
        "time_saved_percent": saved_pct,
        "silence_count": len(silences),
        "preset_used": intensity,
        "threshold_db": selected_thresh,
        "pad_start": selected_pad_start,
        "pad_end": selected_pad_end,
        "keep_ranges_count": len(keep_ranges),
        "keep_ranges": keep_ranges,
        "silences": silences
    }


@mcp.tool()
def scan_semantic(
    file_path: str,
    prune_repetitions: bool = True,
    prune_custom_fillers: bool = True,
    custom_filler_words: str = "so, um, uh, like, you know",
    prune_bad_words: bool = True,
    custom_bad_words: str = ""
) -> Dict[str, Any]:
    """
    Scan media file for repeated takes, stumbles, custom filler words, and profanities.
    Returns detected items with IDs and timestamps, plus full transcription text and segments.
    
    Args:
        file_path: Path to the media file.
        prune_repetitions: Detect abandoned takes, false starts, and stumbles.
        prune_custom_fillers: Detect filler words (e.g. 'so, um, uh, like, you know').
        custom_filler_words: Comma-separated filler words.
        prune_bad_words: Detect profanity.
        custom_bad_words: Comma-separated custom bad words.
    """
    p = Path(file_path)
    if not p.exists():
        return {"error": f"Media file not found: {file_path}"}
    
    fillers = [w.strip() for w in custom_filler_words.split(",") if w.strip()]
    bads = [w.strip() for w in custom_bad_words.split(",") if w.strip()]
    
    import semantic_engine
    return semantic_engine.run_full_semantic_scan(
        media_path=p,
        prune_repetitions=prune_repetitions,
        prune_fillers=prune_custom_fillers,
        custom_fillers=fillers,
        prune_bad_words=prune_bad_words,
        custom_bad_words=bads
    )


@mcp.tool()
def cut_video(
    file_path: str,
    intensity: str = "compact",
    thresh_db: Optional[float] = None,
    output_dir: Optional[str] = None,
    keep_ranges: Optional[List[Dict[str, float]]] = None,
    export_video: bool = False,
    export_filmcraft: bool = True,
    export_davinci: bool = False,
    export_premiere: bool = False,
    video_render_mode: str = "studio",
    enable_semantic_cut: bool = False,
    semantic_cuts: Optional[List[Dict[str, Any]]] = None,
    crossfade_ms: float = 0.0,
    auto_load: bool = False
) -> Dict[str, Any]:
    """
    Execute silence and semantic cutting on a video or audio file.
    Supports FilmCraft .fcproj (clean straight cuts by default, optional crossfade_ms), DaVinci Resolve FCPXML, and Premiere Pro Sequence.
    
    Args:
        file_path: Path to the input video or audio file.
        intensity: Preset ('natural', 'compact', 'super'). Default 'compact'.
        thresh_db: Optional custom decibel threshold (e.g. -35.0).
        output_dir: Destination folder. Defaults to the configured export directory.
        keep_ranges: Optional pre-calculated keep ranges from Pass 1.
        export_video: Export clean MP4/audio file (default False).
        export_filmcraft: Export native FilmCraft Project .fcproj on Track 1 (default True).
        export_davinci: Export DaVinci Resolve Timeline .fcpxml on Track 1 (default False).
        export_premiere: Export Adobe Premiere Pro Sequence .xml on Track 1 (default False).
        video_render_mode: 'studio' (pristine frame-accurate cuts) or 'stream_copy'.
        enable_semantic_cut: Whether to apply approved AI semantic cuts (default False).
        semantic_cuts: List of approved cut candidates with ID and enabled flag.
        auto_load: Automatically import into open editor (default False).
    """
    p = Path(file_path)
    if not p.exists():
        return {"error": f"Media file not found: {file_path}"}

    app_cfg = server.load_config()
    out_directory = Path(output_dir) if (output_dir and output_dir.strip()) else Path(app_cfg["export_dir"])
    out_directory.mkdir(parents=True, exist_ok=True)

    result = server.export_cut_video_direct(
        video_path=p,
        intensity=intensity,
        thresh_db=thresh_db,
        target_dir=out_directory,
        keep_ranges=keep_ranges,
        export_video=export_video,
        export_filmcraft=export_filmcraft,
        export_davinci=export_davinci,
        export_premiere=export_premiere,
        video_render_mode=video_render_mode,
        enable_semantic_cut=enable_semantic_cut,
        semantic_cuts=semantic_cuts,
        crossfade_ms=crossfade_ms
    )

    if auto_load and result.get("status") == "success":
        auto_load_res = editor_integrator.auto_load_exported_files(
            resolve_fcpxml=result.get("resolve_fcpxml"),
            premiere_xml=result.get("premiere_xml"),
            clean_file=result.get("clean_file")
        )
        result["editor_auto_load"] = auto_load_res

    return result


@mcp.tool()
def detect_editors() -> Dict[str, Any]:
    """
    Check if video editing applications (DaVinci Resolve, Adobe Premiere Pro) are currently open on the system.
    """
    editors = editor_integrator.detect_open_editors()
    return {
        "status": "success",
        "count": len(editors),
        "editors": editors
    }


@mcp.tool()
def open_in_editor(
    file_path: str,
    is_timeline: bool = True
) -> Dict[str, Any]:
    """
    Directly import an exported timeline (.fcpxml / .xml) or clean media file (.mp4) into an active editor.
    
    Args:
        file_path: Path to the exported timeline or media file.
        is_timeline: True if loading a sequence/timeline, False if importing raw media.
    """
    p = Path(file_path)
    if not p.exists():
        return {"error": f"File not found: {file_path}"}

    editors = editor_integrator.detect_open_editors()
    if not editors:
        return {"status": "no_editor_open", "message": "No running video editor detected."}

    for ed in editors:
        if ed["type"] == "davinci":
            return editor_integrator.import_to_davinci_resolve(p, is_timeline=is_timeline, pid=ed.get("pid"))
        elif ed["type"] == "premiere":
            return editor_integrator.import_to_premiere_pro(p, is_timeline=is_timeline, pid=ed.get("pid"))

    return {"status": "unsupported", "message": f"Detected editor {editors[0]['name']} is not yet bridged."}


@mcp.tool()
def browse_recordings(folder: Optional[str] = None) -> Dict[str, Any]:
    """
    List available raw screen recordings and audio takes.
    Defaults to the configured recordings directory.
    
    Args:
        folder: Optional custom folder. If omitted, uses configured recordings folder.
    """
    app_cfg = server.load_config()
    target_dir = Path(folder) if (folder and folder.strip()) else Path(app_cfg["recordings_dir"])

    results = []
    if target_dir.exists():
        for ext in ("*.mp4", "*.mov", "*.mkv", "*.webm", "*.wav", "*.mp3", "*.m4a"):
            for f in target_dir.glob(ext):
                try:
                    stat = f.stat()
                    results.append({
                        "file_name": f.name,
                        "file_path": str(f.resolve()),
                        "size_mb": round(stat.st_size / (1024 * 1024), 2),
                        "modified": stat.st_mtime
                    })
                except Exception:
                    pass

    return {
        "status": "success",
        "folder": str(target_dir.resolve()),
        "total_files": len(results),
        "files": sorted(results, key=lambda x: x["modified"], reverse=True)
    }


@mcp.tool()
def launch_gui(file_path: Optional[str] = None) -> Dict[str, Any]:
    """
    Launch the native FastCut Pro desktop application window.
    Optionally preloads and displays a video or audio file for visual scrubbing.
    
    Args:
        file_path: Optional path to a video or audio file to open immediately.
    """
    installed_exe = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "FastCut" / "FastCut.exe"
    if installed_exe.exists():
        cmd = [str(installed_exe)]
    else:
        cmd = [sys.executable, str(APP_DIR / "desktop_app.py")]

    if file_path:
        cmd.append(file_path)

    creationflags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
    proc = subprocess.Popen(cmd, cwd=str(APP_DIR), creationflags=creationflags)

    return {
        "status": "launched",
        "pid": proc.pid,
        "preloaded_file": file_path,
        "web_url": "http://127.0.0.1:8586"
    }


@mcp.tool()
def get_presets() -> Dict[str, Any]:
    """
    Retrieve available silence cutting intensity presets and padding configurations.
    """
    return {
        "presets": server.INTENSITY_PRESETS,
        "default": "compact"
    }


if __name__ == "__main__":
    mcp.run()
