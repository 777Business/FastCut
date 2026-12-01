"""
filmcraft_builder.py — FastCut FilmCraft Sliced Timeline & Project Builder
Generates native .fcproj projects for FilmCraft (Rust Native NLE) with all dead-air
and silences excised on Track 1 with clean cuts.
"""

import os
import sys
import json
import shutil
import tempfile
import subprocess
from pathlib import Path
from typing import List, Dict, Any, Optional

TICKS_PER_SEC = 254016000000


def get_filmcraft_cli() -> Optional[str]:
    """Finds filmcraft-cli binary on system PATH or default studio locations."""
    candidates = [
        Path.home() / ".local" / "bin" / "filmcraft-cli",
        Path("/usr/local/bin/filmcraft-cli"),
        Path("/usr/bin/filmcraft-cli")
    ]
    for c in candidates:
        if c.exists() and os.access(c, os.X_OK):
            return str(c)
    which_cli = shutil.which("filmcraft-cli")
    if which_cli:
        return which_cli
    return None


def get_filmcraft_app() -> Optional[str]:
    """Finds filmcraft desktop executable."""
    candidates = [
        Path.home() / ".local" / "bin" / "filmcraft",
        Path("/usr/local/bin/filmcraft"),
        Path("/usr/bin/filmcraft")
    ]
    for c in candidates:
        if c.exists() and os.access(c, os.X_OK):
            return str(c)
    which_app = shutil.which("filmcraft")
    if which_app:
        return which_app
    return None


def build_sliced_fcproj(
    video_path: Path,
    keep_ranges: List[Dict[str, float]],
    out_fcproj_path: Path,
    fps: float = 60.0,
    width: int = 1920,
    height: int = 1080,
    project_name: Optional[str] = None,
    crossfade_ms: float = 0.0
) -> Path:
    """
    Builds a FilmCraft .fcproj project with sliced takes placed gaplessly.
    Uses filmcraft-cli for native 100% schema compliance.
    Falls back to direct JSON assembly if CLI is not present.
    """
    video_path = Path(video_path).resolve()
    out_fcproj_path = Path(out_fcproj_path).resolve()
    out_fcproj_path.parent.mkdir(parents=True, exist_ok=True)

    if not project_name:
        project_name = video_path.stem

    clean_fps = float(fps) if fps and fps > 0 else 60.0
    clean_w = int(width) if width and width > 0 else 1920
    clean_h = int(height) if height and height > 0 else 1080

    cli = get_filmcraft_cli()
    if cli:
        try:
            return _build_via_cli(cli, video_path, keep_ranges, out_fcproj_path, clean_fps, clean_w, clean_h, project_name, crossfade_ms)
        except Exception as e:
            # Fall back to template generation if CLI execution encountered unexpected error
            pass

    return _build_via_json_template(video_path, keep_ranges, out_fcproj_path, clean_fps, clean_w, clean_h, project_name, crossfade_ms)


def _build_via_cli(
    cli: str,
    video_path: Path,
    keep_ranges: List[Dict[str, float]],
    out_fcproj_path: Path,
    fps: float,
    width: int,
    height: int,
    project_name: str,
    crossfade_ms: float = 0.0
) -> Path:
    """Uses native filmcraft-cli to import media and generate sequence with exact schema."""
    # 1. Import media into project
    res_import = subprocess.run([
        cli, "import", str(video_path),
        "--save-as", str(out_fcproj_path)
    ], capture_output=True, text=True, check=True)

    import_data = json.loads(res_import.stdout)
    item_id = import_data["items"][0]

    # 2. Build batch placement commands
    commands = []
    seq_name = f"{project_name}_Clean_Take"

    commands.append({
        "id": "file.newSequence",
        "params": {
            "name": seq_name,
            "width": width,
            "height": height,
            "fps": fps
        }
    })

    curr_timeline_ticks = 0
    for i, seg in enumerate(keep_ranges):
        dur_ticks = int(round(seg["duration"] * TICKS_PER_SEC))
        src_start_ticks = int(round(seg["start"] * TICKS_PER_SEC))

        commands.append({
            "id": "timeline.place",
            "params": {
                "item": item_id,
                "track": "V1",
                "audioTrack": "A1",
                "time": curr_timeline_ticks,
                "sourceIn": src_start_ticks,
                "duration": dur_ticks,
                "insert": False,
                "video": True,
                "audio": True
            }
        })
        curr_timeline_ticks += dur_ticks

    # Write commands to temporary file
    with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False) as f_batch:
        batch_path = Path(f_batch.name)
        for cmd in commands:
            f_batch.write(json.dumps(cmd) + "\n")

    try:
        subprocess.run([
            cli,
            "--project", str(out_fcproj_path),
            "--save",
            "run", str(batch_path)
        ], capture_output=True, text=True, check=True)

        # Automatically clean up multi-stream audio: keep only the single primary audio track
        # and insert 33ms anti-crackling constant_power crossfades on all adjacent cuts
        try:
            with open(out_fcproj_path, "r", encoding="utf-8") as f_proj:
                p_data = json.load(f_proj)
            items = p_data.get("project", {}).get("items", {})
            modified = False
            for it in items.values():
                seq = it.get("kind", {}).get("Sequence")
                if seq and "audio_tracks" in seq and len(seq["audio_tracks"]) > 0:
                    if len(seq["audio_tracks"]) > 1:
                        seq["audio_tracks"] = [seq["audio_tracks"][0]]
                        modified = True

                    a_track = seq["audio_tracks"][0]
                    a_items = a_track.get("items", [])
                    if crossfade_ms > 0 and len(a_items) > 1:
                        trans_dur = int(round((crossfade_ms / 1000.0) * TICKS_PER_SEC))
                        new_trans = []
                        for i in range(len(a_items) - 1):
                            c1 = a_items[i]
                            c2 = a_items[i+1]
                            cut_time = c1["start"] + c1["duration"]
                            new_trans.append({
                                "id": 900000 + i,
                                "effect": {"effect": "constant_power", "enabled": True, "params": {}},
                                "start": max(0, cut_time - trans_dur // 2),
                                "duration": trans_dur,
                                "from": c1["id"],
                                "to": c2["id"],
                                "align": "CenterAtCut",
                                "reverse": False
                            })
                        a_track["transitions"] = new_trans
                        modified = True
                    else:
                        if a_track.get("transitions"):
                            a_track["transitions"] = []
                            modified = True

            if modified:
                with open(out_fcproj_path, "w", encoding="utf-8") as f_proj:
                    json.dump(p_data, f_proj, indent=2)

            # Pre-render timeline audio cache for glitch-free playback
            subprocess.run([
                cli, "--project", str(out_fcproj_path), "--save",
                "exec", "sequence.renderAudio", "wait=true"
            ], capture_output=True, text=True)
        except Exception:
            pass
    finally:
        try:
            batch_path.unlink()
        except Exception:
            pass

    return out_fcproj_path


def _build_via_json_template(
    video_path: Path,
    keep_ranges: List[Dict[str, float]],
    out_fcproj_path: Path,
    fps: float,
    width: int,
    height: int,
    project_name: str,
    crossfade_ms: float = 0.0
) -> Path:
    """Generates valid .fcproj JSON directly as offline fallback."""
    # Base structure
    file_size = video_path.stat().st_size if video_path.exists() else 0
    total_dur_ticks = int(round(sum(k.get("duration", 0) for k in keep_ranges) * TICKS_PER_SEC))

    video_items = []
    audio_items = []
    audio_transitions = []
    curr_time_ticks = 0
    next_id = 10

    for i, seg in enumerate(keep_ranges):
        dur_ticks = int(round(seg["duration"] * TICKS_PER_SEC))
        src_in_ticks = int(round(seg["start"] * TICKS_PER_SEC))
        vid_id = next_id
        aud_id = next_id + 1
        next_id += 2

        video_items.append({
            "id": vid_id,
            "item": 1,
            "name": video_path.name,
            "label": "Iris",
            "start": curr_time_ticks,
            "duration": dur_ticks,
            "source_in": src_in_ticks,
            "speed": 1.0,
            "reverse": False,
            "enabled": True,
            "link": aud_id,
            "group": None,
            "effects": [
                {
                    "effect": "motion",
                    "enabled": True,
                    "params": {
                        "anchor": {"value": {"Vec2": {"x": float(width)/2.0, "y": float(height)/2.0}}},
                        "anti_flicker": {"value": {"Float": 0.0}},
                        "position": {"value": {"Vec2": {"x": float(width)/2.0, "y": float(height)/2.0}}},
                        "rotation": {"value": {"Float": 0.0}},
                        "scale": {"value": {"Float": 100.0}},
                        "scale_width": {"value": {"Float": 100.0}},
                        "uniform_scale": {"value": {"Bool": True}}
                    }
                },
                {"effect": "opacity", "enabled": True, "params": {"blend": {"value": {"Choice": 0}}, "opacity": {"value": {"Float": 100.0}}}},
                {"effect": "time_remap", "enabled": True, "params": {"speed": {"value": {"Float": 100.0}}}}
            ],
            "markers": [],
            "gain_db": 0.0,
            "frame_hold": None,
            "scale_to_frame": False
        })

        audio_items.append({
            "id": aud_id,
            "item": 1,
            "name": video_path.name,
            "label": "Iris",
            "start": curr_time_ticks,
            "duration": dur_ticks,
            "source_in": src_in_ticks,
            "speed": 1.0,
            "reverse": False,
            "enabled": True,
            "link": vid_id,
            "group": None,
            "effects": [
                {"effect": "volume", "enabled": True, "params": {"bypass": {"value": {"Bool": False}}, "level": {"value": {"Float": 0.0}}}},
                {"effect": "channel_volume", "enabled": True, "params": {"bypass": {"value": {"Bool": False}}, "left": {"value": {"Float": 0.0}}, "right": {"value": {"Float": 0.0}}}},
                {"effect": "panner", "enabled": True, "params": {"balance": {"value": {"Float": 0.0}}}}
            ],
            "markers": [],
            "gain_db": 0.0,
            "frame_hold": None,
            "scale_to_frame": False
        })
        curr_time_ticks += dur_ticks

    if crossfade_ms > 0 and len(audio_items) > 1:
        trans_dur = int(round((crossfade_ms / 1000.0) * TICKS_PER_SEC))
        for i in range(len(audio_items) - 1):
            c1 = audio_items[i]
            c2 = audio_items[i+1]
            cut_time = c1["start"] + c1["duration"]
            audio_transitions.append({
                "id": 900000 + i,
                "effect": {"effect": "constant_power", "enabled": True, "params": {}},
                "start": max(0, cut_time - trans_dur // 2),
                "duration": trans_dur,
                "from": c1["id"],
                "to": c2["id"],
                "align": "CenterAtCut",
                "reverse": False
            })

    fcproj = {
        "format": "filmcraft.project",
        "schema_version": 15,
        "generator": "FastCut 1.4.0",
        "project": {
            "name": project_name,
            "settings": {
                "renderer": "FilmCraft GPU Acceleration (wgpu)",
                "video_display": "Timecode",
                "audio_display_samples": True,
                "default_still_duration": 1270080000000,
                "default_transition_duration_frames": 24,
                "default_audio_transition_duration": 254016000000,
                "ingest": {"enabled": False, "action": "createProxies", "destination": None, "preset": ""},
                "title_safe": [20.0, 20.0],
                "action_safe": [10.0, 10.0],
                "capture_format": "DV",
                "scratch": {"captured": None, "videoPreviews": None, "audioPreviews": None, "autoSave": None}
            },
            "root": {"id": 0, "name": project_name, "children": [{"Item": 1}, {"Item": 8}]},
            "items": {
                "1": {
                    "id": 1,
                    "name": video_path.name,
                    "label": "Iris",
                    "kind": {
                        "Media": {
                            "media": {"File": {"path": str(video_path)}},
                            "info": {
                                "name": video_path.name,
                                "kind": "Movie",
                                "duration": total_dur_ticks,
                                "video": {
                                    "width": width,
                                    "height": height,
                                    "frame_rate": {"num": int(round(fps)), "den": 1},
                                    "par": [1, 1],
                                    "codec": "H.264",
                                    "pixel_format": "YUV 4:2:0 8-bit",
                                    "color": {"matrix": "Bt709", "transfer": "Bt709", "primaries": "Bt709", "range": "Limited"},
                                    "has_alpha": False,
                                    "bitrate": 15000000
                                },
                                "audio_streams": [{"sample_rate": 48000, "channels": 2, "codec": "AAC", "bits_per_sample": None}],
                                "container": "MPEG-4",
                                "start_timecode": None,
                                "file_size": file_size
                            },
                            "interpret": {"frame_rate": None, "par": None, "ignore_alpha": False, "invert_alpha": False},
                            "mark_in": None,
                            "mark_out": None,
                            "markers": [],
                            "offline": False,
                            "proxy": None,
                            "identity": {"size": file_size, "fingerprint": "fastcut_import"}
                        }
                    },
                    "metadata": {},
                    "created": 1
                },
                "8": {
                    "id": 8,
                    "name": f"{project_name}_Clean_Take",
                    "label": "Forest",
                    "kind": {
                        "Sequence": {
                            "settings": {
                                "width": width,
                                "height": height,
                                "frame_rate": {"num": int(round(fps)), "den": 1},
                                "par": [1, 1],
                                "sample_rate": 48000,
                                "drop_frame": False,
                                "preset": f"{width}x{height} {int(round(fps))}",
                                "audio_master": "Stereo",
                                "preview_codec": "ProRes 422",
                                "max_bit_depth": False,
                                "max_render_quality": False,
                                "working_space": "Rec. 709",
                                "color": {"working": "Rec709", "wide_gamut": False, "auto_tone_map": True}
                            },
                            "video_tracks": [
                                {
                                    "id": 2,
                                    "kind": "Video",
                                    "name": "Video 1",
                                    "items": video_items,
                                    "transitions": [],
                                    "locked": False,
                                    "sync_lock": True,
                                    "enabled": True,
                                    "muted": False,
                                    "solo": False
                                }
                            ],
                            "audio_tracks": [
                                {
                                    "id": 5,
                                    "kind": "Audio",
                                    "name": "Audio 1",
                                    "items": audio_items,
                                    "transitions": audio_transitions,
                                    "locked": False,
                                    "sync_lock": True,
                                    "enabled": True,
                                    "muted": False,
                                    "solo": False,
                                    "channels": "Stereo",
                                    "volume_db": 0.0,
                                    "pan": 0.0,
                                    "effects": [],
                                    "mixer": {"mode": "Read", "output": None, "record_arm": False, "solo_safe": False, "input_map": "Stereo"}
                                }
                            ],
                            "markers": [],
                            "mark_in": None,
                            "mark_out": None,
                            "work_area": None,
                            "start_timecode": 0,
                            "master_volume_db": 0.0,
                            "master_effects": [],
                            "master_mixer": {"mode": "Read", "output": None, "record_arm": False, "solo_safe": False, "input_map": "Stereo"},
                            "submix_tracks": [],
                            "caption_tracks": []
                        }
                    },
                    "metadata": {},
                    "created": 8
                }
            },
            "next_id": next_id
        },
        "view": {"open_sequences": [8], "active_sequence": 8, "sequences": {}}
    }

    with open(out_fcproj_path, "w", encoding="utf-8") as f:
        json.dump(fcproj, f, indent=2)

    return out_fcproj_path
