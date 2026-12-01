"""
fcpxml_builder.py — Fast Cutter DaVinci Resolve Sliced Timeline Builder
Generates clean Apple Final Cut Pro XML (FCPXML v1.9) timelines compatible
with DaVinci Resolve (Free & Studio), Final Cut Pro, and Premiere Pro.

Fast Cutter Public Edition:
- Track 1 physically sliced dialogue / video takes with dead air trimmed.
- Clean standard timeline with zero stumble / red markers, zero purple privacy markers,
  and zero Track 2 overlay clutter.
"""

from pathlib import Path
from typing import List, Dict, Any, Optional


def sec_to_timecode(sec: float, fps: int = 60) -> str:
    """Converts seconds float to HH:MM:SS:FF non-drop frame timecode."""
    total_frames = int(round(max(0.0, sec) * fps))
    ff = total_frames % fps
    total_sec = total_frames // fps
    ss = total_sec % 60
    total_min = total_sec // 60
    mm = total_min % 60
    hh = total_min // 60
    return f"{hh:02d}:{mm:02d}:{ss:02d}:{ff:02d}"


def build_sliced_fcpxml(
    video_path: Path,
    keep_ranges: List[Dict[str, float]],
    out_xml_path: Path,
    fps: int = 60,
    width: int = 1920,
    height: int = 1080,
    total_source_duration: float = 0.0,
    is_audio_only: bool = False
) -> Path:
    """
    Builds a clean, single-track sliced timeline FCPXML for DaVinci Resolve.
    Each speech take is an asset-clip positioned back-to-back on the spine.
    Dead-air silences are physically omitted.
    """
    video_path = Path(video_path).resolve()
    out_xml_path = Path(out_xml_path).resolve()
    clean_fps = max(1, int(round(fps))) if fps else 60

    if total_source_duration <= 0.0:
        total_source_duration = sum(k.get("duration", 0.0) for k in keep_ranges)

    total_source_frames = int(round(total_source_duration * clean_fps))
    if total_source_frames <= 0:
        total_source_frames = 1

    format_id = "r1"
    asset_id = "r2"

    # Assemble resources
    resources_xml = [
        f'    <format id="{format_id}" name="FFVideoFormat{height}p{clean_fps}" frameDuration="1/{clean_fps}s" width="{width}" height="{height}"/>',
        f'    <asset id="{asset_id}" name="{video_path.name}" src="{video_path.as_uri()}" duration="{total_source_frames}/{clean_fps}s" hasVideo="{"0" if is_audio_only else "1"}" hasAudio="1"/>'
    ]

    clips_xml = []
    curr_offset_frames = 0

    for i, k in enumerate(keep_ranges):
        start_f = int(round(k["start"] * clean_fps))
        dur_f = max(1, int(round(k["duration"] * clean_fps)))
        offset_f = curr_offset_frames

        clip_name = f"{video_path.stem}_take_{i+1:03d}"
        clips_xml.append(
            f'            <asset-clip name="{clip_name}" ref="{asset_id}" offset="{offset_f}/{clean_fps}s" start="{start_f}/{clean_fps}s" duration="{dur_f}/{clean_fps}s" audioRole="dialogue"/>'
        )

        curr_offset_frames += dur_f

    body = "\n".join(clips_xml)
    total_kept_frames = max(1, curr_offset_frames)
    resources_body = "\n".join(resources_xml)

    xml_content = f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE fcpxml>
<fcpxml version="1.9">
  <resources>
{resources_body}
  </resources>
  <library>
    <event name="FastCut Takes">
      <project name="{video_path.stem} Clean Take">
        <sequence format="{format_id}" duration="{total_kept_frames}/{clean_fps}s">
          <spine>
{body}
          </spine>
        </sequence>
      </project>
    </event>
  </library>
</fcpxml>"""

    with open(out_xml_path, "w", encoding="utf-8") as f:
        f.write(xml_content)

    return out_xml_path
