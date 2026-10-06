"""
mcp_server.py — Model Context Protocol (MCP) Server for Fast Cutter
Exposes Fast Cutter tools to AI agents, Antigravity, Claude Desktop, and IDEs.
Open-source edition with zero hardcoded paths.
"""

import os
import sys
import subprocess
from pathlib import Path
from typing import Optional, Dict, Any, List

from fastmcp import FastMCP

# Ensure app directory in sys.path
APP_DIR = Path(__file__).resolve().parent
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

import server

# Initialize FastMCP
mcp = FastMCP(
    "FastCut",
    instructions="High-performance silence & pause cutter for video/audio with lossless stream cutting and DaVinci Resolve sliced timeline export."
)

@mcp.tool()
def get_config() -> Dict[str, Any]:
    """
    Get current configuration for Fast Cutter, including export directory and presets.
    """
    return server.load_config()

@mcp.tool()
def set_config(
    export_dir: Optional[str] = None,
    default_intensity: Optional[str] = None,
    davinci_export_timeline: Optional[bool] = None
) -> Dict[str, Any]:
    """
    Update persistent configuration for Fast Cutter (saved to config.json across sessions).
    
    Args:
        export_dir: Default destination folder where cut videos will be saved.
        default_intensity: Default cutting preset ('natural', 'compact', 'super').
        davinci_export_timeline: Whether to export DaVinci Resolve sliced timeline (.fcpxml).
    """
    updates = {}
    if export_dir is not None: updates["export_dir"] = export_dir
    if default_intensity is not None: updates["default_intensity"] = default_intensity
    if davinci_export_timeline is not None: updates["davinci_export_timeline"] = davinci_export_timeline
    return server.save_config(updates)

@mcp.tool()
def analyze_video(
    file_path: str,
    intensity: str = "compact",
    thresh_db: Optional[float] = None,
    min_silence_sec: Optional[float] = None
) -> Dict[str, Any]:
    """
    Inspect a video or audio file and detect all silence intervals without modifying files.
    
    Args:
        file_path: Absolute path to the source video or audio file.
        intensity: Silence preset ('natural', 'compact', 'super'). Default 'compact'.
        thresh_db: Optional custom noise threshold in decibels (e.g. -35.0).
        min_silence_sec: Optional minimum pause duration in seconds to treat as silence.
    """
    p = Path(file_path)
    if not p.exists():
        return {"error": f"Media file not found: {file_path}"}

    cfg = server.INTENSITY_PRESETS.get(intensity.lower(), server.INTENSITY_PRESETS["compact"])
    selected_thresh = thresh_db if thresh_db is not None else cfg["thresh_db"]
    selected_min_dur = min_silence_sec if min_silence_sec is not None else cfg["min_silence_sec"]

    total_dur = server.get_video_duration(p)
    metadata = server.get_video_metadata(p)
    silences = server.detect_silences_ffmpeg(p, selected_thresh, selected_min_dur)
    keep_ranges = server.build_keep_ranges(silences, total_dur, cfg["pad_start"], cfg["pad_end"])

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
        "keep_ranges_count": len(keep_ranges),
        "keep_ranges": keep_ranges,
        "silences": silences
    }

@mcp.tool()
def cut_video(
    file_path: str,
    intensity: str = "compact",
    thresh_db: Optional[float] = None,
    output_dir: Optional[str] = None,
    export_davinci: bool = True
) -> Dict[str, Any]:
    """
    Execute instant lossless silence cutting on a video or audio file.
    Produces clean media file, DaVinci Resolve sliced FCPXML, and cutlist JSON.
    
    Args:
        file_path: Path to the input video or audio file.
        intensity: Compactness preset ('natural', 'compact', 'super'). Default 'compact'.
        thresh_db: Optional custom decibel threshold (e.g. -35.0).
        output_dir: Optional custom export directory. Defaults to configured directory or next to source file.
        export_davinci: Whether to generate a sliced DaVinci Resolve FCPXML timeline (default True).
    """
    p = Path(file_path)
    if not p.exists():
        return {"error": f"Media file not found: {file_path}"}

    out_directory = Path(output_dir) if output_dir else None

    result = server.export_cut_video_direct(
        video_path=p,
        intensity=intensity,
        thresh_db=thresh_db,
        target_dir=out_directory,
        export_davinci=export_davinci
    )
    return result

@mcp.tool()
def open_in_davinci(fcpxml_path: str) -> Dict[str, Any]:
    """
    Launch DaVinci Resolve and highlight the generated FCPXML timeline.
    
    Args:
        fcpxml_path: Path to the generated .fcpxml file.
    """
    fcpxml_p = Path(fcpxml_path)
    if not fcpxml_p.exists():
        return {"error": f"FCPXML not found: {fcpxml_path}"}

    resolve_candidates = [
        Path(r"C:\Program Files\Blackmagic Design\DaVinci Resolve\Resolve.exe"),
        Path(r"C:\Program Files (x86)\Blackmagic Design\DaVinci Resolve\Resolve.exe")
    ]
    resolve_bin = next((c for c in resolve_candidates if c.exists()), None)
    
    try:
        if resolve_bin:
            task_check = subprocess.run(["tasklist", "/FI", "IMAGENAME eq Resolve.exe"], capture_output=True, text=True)
            if "Resolve.exe" not in task_check.stdout:
                subprocess.Popen([str(resolve_bin)])
        
        if sys.platform == "win32":
            subprocess.Popen(["explorer.exe", f"/select,{str(fcpxml_p.resolve())}"])
        return {"status": "success", "message": f"Revealed {fcpxml_p.name} for DaVinci Resolve"}
    except Exception as e:
        return {"error": str(e)}

@mcp.tool()
def launch_gui(file_path: Optional[str] = None) -> Dict[str, Any]:
    """
    Launch the native Fast Cutter desktop application window.
    Optionally preloads a media file for instant analysis.
    
    Args:
        file_path: Optional path to a video or audio file to open immediately.
    """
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
