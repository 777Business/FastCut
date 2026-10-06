"""
premiere_xml_builder.py — FastCut Adobe Premiere Pro Sliced Timeline Builder
Generates standard Final Cut Pro 7 / Adobe Premiere Pro XML (xmeml v4/v5) timelines.
Compatible with:
- Adobe Premiere Pro (all versions: CS6 through CC 2025+)
- DaVinci Resolve (File > Import > Timeline)
- Final Cut Pro 7

Features:
- Track 1 physically sliced video/dialogue takes with dead air trimmed.
- Dual-channel audio synchronization (A1 / A2 stereo tracks).
- Preserves native inpoints, outpoints, and media handles for instant editing.
"""

from pathlib import Path
from typing import List, Dict, Any, Optional
import urllib.parse


def build_premiere_xml(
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
    Builds a clean, multi-track sliced timeline FCP 7 / Premiere Pro XML (xmeml) file.
    Each keep range is placed sequentially on the timeline.
    Dead-air silences are omitted.
    """
    video_path = Path(video_path).resolve()
    out_xml_path = Path(out_xml_path).resolve()
    clean_fps = max(1, int(round(fps))) if fps else 60

    if total_source_duration <= 0.0:
        total_source_duration = sum(k.get("duration", 0.0) for k in keep_ranges)

    total_source_frames = int(round(total_source_duration * clean_fps))
    if total_source_frames <= 0:
        total_source_frames = 1

    file_uri = video_path.as_uri()

    # Build clipitems for video and audio
    video_clipitems = []
    audio1_clipitems = []
    audio2_clipitems = []

    curr_timeline_frame = 0

    for i, k in enumerate(keep_ranges):
        take_num = i + 1
        clip_name = f"{video_path.stem}_take_{take_num:03d}"
        
        in_frame = int(round(k["start"] * clean_fps))
        dur_frame = max(1, int(round(k["duration"] * clean_fps)))
        out_frame = in_frame + dur_frame
        
        start_frame = curr_timeline_frame
        end_frame = start_frame + dur_frame

        # File element definition (shared by all clips)
        file_elem = f"""                <file id="file-1">
                  <name>{video_path.name}</name>
                  <pathurl>{file_uri}</pathurl>
                  <rate>
                    <timebase>{clean_fps}</timebase>
                    <ntsc>FALSE</ntsc>
                  </rate>
                  <duration>{total_source_frames}</duration>
                  <media>
                    {"<video><samplecharacteristics><width>" + str(width) + "</width><height>" + str(height) + "</height></samplecharacteristics></video>" if not is_audio_only else ""}
                    <audio>
                      <samplecharacteristics>
                        <samplerate>48000</samplerate>
                        <depth>16</depth>
                      </samplecharacteristics>
                      <channelcount>2</channelcount>
                    </audio>
                  </media>
                </file>"""

        # Video clipitem
        if not is_audio_only:
            v_item = f"""          <clipitem id="clipitem-v-{take_num}">
            <name>{clip_name}</name>
            <duration>{total_source_frames}</duration>
            <rate>
              <timebase>{clean_fps}</timebase>
              <ntsc>FALSE</ntsc>
            </rate>
            <start>{start_frame}</start>
            <end>{end_frame}</end>
            <in>{in_frame}</in>
            <out>{out_frame}</out>
            <enabled>TRUE</enabled>
{file_elem}
            <sourcetrack>
              <mediatype>video</mediatype>
              <trackindex>1</trackindex>
            </sourcetrack>
          </clipitem>"""
            video_clipitems.append(v_item)

        # Audio Track 1 clipitem (Channel 1)
        a1_item = f"""          <clipitem id="clipitem-a1-{take_num}">
            <name>{clip_name}</name>
            <duration>{total_source_frames}</duration>
            <rate>
              <timebase>{clean_fps}</timebase>
              <ntsc>FALSE</ntsc>
            </rate>
            <start>{start_frame}</start>
            <end>{end_frame}</end>
            <in>{in_frame}</in>
            <out>{out_frame}</out>
            <enabled>TRUE</enabled>
{file_elem}
            <sourcetrack>
              <mediatype>audio</mediatype>
              <trackindex>1</trackindex>
            </sourcetrack>
          </clipitem>"""
        audio1_clipitems.append(a1_item)

        # Audio Track 2 clipitem (Channel 2)
        a2_item = f"""          <clipitem id="clipitem-a2-{take_num}">
            <name>{clip_name}</name>
            <duration>{total_source_frames}</duration>
            <rate>
              <timebase>{clean_fps}</timebase>
              <ntsc>FALSE</ntsc>
            </rate>
            <start>{start_frame}</start>
            <end>{end_frame}</end>
            <in>{in_frame}</in>
            <out>{out_frame}</out>
            <enabled>TRUE</enabled>
{file_elem}
            <sourcetrack>
              <mediatype>audio</mediatype>
              <trackindex>2</trackindex>
            </sourcetrack>
          </clipitem>"""
        audio2_clipitems.append(a2_item)

        curr_timeline_frame += dur_frame

    total_sequence_frames = max(1, curr_timeline_frame)

    video_track_section = ""
    if not is_audio_only:
        video_track_section = f"""      <video>
        <format>
          <samplecharacteristics>
            <width>{width}</width>
            <height>{height}</height>
            <pixelaspectratio>square</pixelaspectratio>
            <rate>
              <timebase>{clean_fps}</timebase>
              <ntsc>FALSE</ntsc>
            </rate>
          </samplecharacteristics>
        </format>
        <track>
          <enabled>TRUE</enabled>
          <locked>FALSE</locked>
{chr(10).join(video_clipitems)}
        </track>
      </video>"""

    audio_track_section = f"""      <audio>
        <numOutputChannels>2</numOutputChannels>
        <format>
          <samplecharacteristics>
            <samplerate>48000</samplerate>
            <depth>16</depth>
          </samplecharacteristics>
        </format>
        <track>
          <enabled>TRUE</enabled>
          <locked>FALSE</locked>
{chr(10).join(audio1_clipitems)}
        </track>
        <track>
          <enabled>TRUE</enabled>
          <locked>FALSE</locked>
{chr(10).join(audio2_clipitems)}
        </track>
      </audio>"""

    xml_content = f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE xmeml>
<xmeml version="4">
  <sequence id="sequence-1">
    <name>{video_path.stem} Clean Take</name>
    <duration>{total_sequence_frames}</duration>
    <rate>
      <timebase>{clean_fps}</timebase>
      <ntsc>FALSE</ntsc>
    </rate>
    <timecode>
      <rate>
        <timebase>{clean_fps}</timebase>
        <ntsc>FALSE</ntsc>
      </rate>
      <string>00:00:00:00</string>
      <frame>0</frame>
      <displayformat>NDF</displayformat>
    </timecode>
    <media>
{video_track_section}
{audio_track_section}
    </media>
  </sequence>
</xmeml>"""

    with open(out_xml_path, "w", encoding="utf-8") as f:
        f.write(xml_content)

    return out_xml_path
