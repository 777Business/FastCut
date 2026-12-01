"""
semantic_engine.py — AI Semantic Take Cutter, Repetition Pruner & Profanity Filter for FastCut
Detects and eliminates:
  1. Repeated takes, false starts, and stumbles
  2. Custom filler & repetition words (e.g. "so", "um", "uh", "like", "you know")
  3. Bad words & profanities
Using word-level timestamp alignment and sequence matching.
"""

import os
import sys
import re
import shutil
import tempfile
import subprocess
from pathlib import Path
from difflib import SequenceMatcher
from typing import List, Dict, Any, Tuple, Optional, Set

# Configure CUDA library search paths if available in virtualenv
def _setup_cuda_env():
    venv_base = Path(sys.prefix)
    site_packages = venv_base / "lib" / f"python{sys.version_info.major}.{sys.version_info.minor}" / "site-packages"
    if not site_packages.exists():
        site_packages = venv_base / "Lib" / "site-packages"
    
    cuda_dirs = [
        str(site_packages / "nvidia" / "cublas" / "lib"),
        str(site_packages / "nvidia" / "cudnn" / "lib"),
        str(site_packages / "nvidia" / "cuda_nvrtc" / "lib")
    ]
    existing_ld = os.environ.get("LD_LIBRARY_PATH", "")
    new_paths = [d for d in cuda_dirs if os.path.exists(d)]
    if new_paths:
        os.environ["LD_LIBRARY_PATH"] = ":".join(new_paths) + (":" + existing_ld if existing_ld else "")
        # Pre-load libraries with ctypes if on Linux
        if sys.platform.startswith("linux"):
            import ctypes
            for lib in ["libcublas.so.12", "libcudnn.so.9"]:
                for p in new_paths:
                    full_p = Path(p) / lib
                    if full_p.exists():
                        try:
                            ctypes.CDLL(str(full_p))
                        except Exception:
                            pass

_setup_cuda_env()

_MODEL_CACHE = {}

DEFAULT_BAD_WORDS: Set[str] = {
    "fuck", "fucking", "fucked", "fucker", "fuckers", "motherfucker", "motherfucking",
    "shit", "shits", "shitty", "bullshit", "bitch", "bitches", "bitching",
    "bastard", "bastards", "damn", "damned", "goddamn", "goddamned",
    "asshole", "assholes", "crap", "crappy", "dick", "dicks", "pussy", "cunt", "cunts"
}

DEFAULT_FILLER_WORDS: List[str] = ["so", "um", "uh", "like", "you know"]


DEFAULT_WHISPER_MODEL: str = os.environ.get("FASTCUT_WHISPER_MODEL", "large-v3")


def get_whisper_model(model_name: str = DEFAULT_WHISPER_MODEL):
    """Loads faster-whisper model on GPU with graceful fallback to CPU small."""
    global _MODEL_CACHE
    if model_name in _MODEL_CACHE:
        return _MODEL_CACHE[model_name]

    from faster_whisper import WhisperModel
    try:
        model = WhisperModel(model_name, device="cuda", compute_type="float16")
    except Exception as cuda_err:
        print(f"[FastCut] CUDA load failed for {model_name} ({cuda_err}); falling back to CPU int8 small.")
        try:
            model = WhisperModel(model_name, device="cpu", compute_type="int8")
        except Exception:
            model = WhisperModel("small", device="cpu", compute_type="int8")

    _MODEL_CACHE[model_name] = model
    return model


def clean_text(text: str) -> str:
    """Normalize text: strip punctuation and lowercase."""
    return re.sub(r"[^\w\s]", "", text).strip().lower()


def extract_audio_for_transcription(media_path: Path, audio_stream_idx: int = 0) -> Path:
    """Extracts 16kHz mono WAV for high-speed Whisper transcription."""
    ffmpeg_bin = shutil.which("ffmpeg") or "ffmpeg"
    tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
    tmp_path = Path(tmp.name)
    tmp.close()

    cmd = [
        ffmpeg_bin, "-y",
        "-i", str(media_path),
        "-map", f"0:a:{audio_stream_idx}?",
        "-vn",
        "-acodec", "pcm_s16le",
        "-ar", "16000",
        "-ac", "1",
        str(tmp_path)
    ]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    return tmp_path


def transcribe_media_words(
    media_path: Path,
    progress_cb=None,
    audio_stream_idx: int = 0,
    initial_prompt: str = "",
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """
    Transcribes media and returns:
      1. List of words with timestamps: [{ 'word', 'start', 'end', 'prob' }, ...]
      2. List of raw segments: [{ 'text', 'start', 'end', 'words' }, ...]
    """
    media_path = Path(media_path)
    if progress_cb: progress_cb(15, "Extracting audio for speech transcription...")
    
    wav_path = extract_audio_for_transcription(media_path, audio_stream_idx=audio_stream_idx)
    try:
        if progress_cb: progress_cb(25, f"Loading AI speech model ({DEFAULT_WHISPER_MODEL})...")
        model = get_whisper_model(DEFAULT_WHISPER_MODEL)

        if progress_cb: progress_cb(40, "Transcribing speech with word-level timestamps...")
        kwargs = {
            "word_timestamps": True,
            "beam_size": 5,
            "vad_filter": True,
            "vad_parameters": dict(min_silence_duration_ms=250),
            "condition_on_previous_text": False,
        }
        if initial_prompt:
            kwargs["initial_prompt"] = initial_prompt
        segments_gen, info = model.transcribe(str(wav_path), **kwargs)

        all_words = []
        all_segments = []

        for seg in segments_gen:
            seg_words = []
            if seg.words:
                for w in seg.words:
                    word_obj = {
                        "word": w.word.strip(),
                        "raw": w.word,
                        "start": round(float(w.start), 3),
                        "end": round(float(w.end), 3),
                        "prob": round(float(w.probability), 2)
                    }
                    if word_obj["word"]:
                        all_words.append(word_obj)
                        seg_words.append(word_obj)

            all_segments.append({
                "text": seg.text.strip(),
                "start": round(float(seg.start), 3),
                "end": round(float(seg.end), 3),
                "words": seg_words
            })

        return all_words, all_segments
    finally:
        try:
            wav_path.unlink()
        except Exception:
            pass


_ORDINAL_PAT = re.compile(r"\b(first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|eleventh|twelfth|1st|2nd|3rd|4th|5th|6th|7th|8th|9th|10th|rule\s+\w+|step\s+\w+|point\s+\w+)\b", re.I)


def _has_conflicting_ordinal(t1: str, t2: str) -> bool:
    m1 = _ORDINAL_PAT.search(t1)
    m2 = _ORDINAL_PAT.search(t2)
    return bool(m1 and m2 and m1.group(1).lower() != m2.group(1).lower())


def find_repetitions_and_stumbles(
    words: List[Dict[str, Any]],
    segments: List[Dict[str, Any]],
    max_window_sec: float = 25.0,
    similarity_thresh: float = 0.68
) -> List[Dict[str, Any]]:
    """
    Detects repeated takes, false starts, and stumbles.
    Identifies clauses where the speaker retakes a thought or sentence and marks earlier
    abandoned attempt for excision, keeping the final successful take.
    """
    cuts = []
    if not words:
        return cuts

    # 1. Cluster words into speech clauses
    clauses = []
    curr_clause_words = []
    for i, w in enumerate(words):
        curr_clause_words.append(w)
        has_pause = False
        if i + 1 < len(words):
            pause = words[i+1]["start"] - w["end"]
            if pause >= 0.45:
                has_pause = True
        
        ends_punct = any(w["raw"].endswith(p) for p in [".", "!", "?", ","])
        if ends_punct or has_pause or len(curr_clause_words) >= 12:
            clause_text = clean_text(" ".join(x["word"] for x in curr_clause_words))
            if clause_text:
                clauses.append({
                    "words": list(curr_clause_words),
                    "text": clause_text,
                    "start": curr_clause_words[0]["start"],
                    "end": curr_clause_words[-1]["end"]
                })
            curr_clause_words = []

    if curr_clause_words:
        clause_text = clean_text(" ".join(x["word"] for x in curr_clause_words))
        if clause_text:
            clauses.append({
                "words": list(curr_clause_words),
                "text": clause_text,
                "start": curr_clause_words[0]["start"],
                "end": curr_clause_words[-1]["end"]
            })

    # 2. Compare adjacent and near-adjacent clauses (up to 4 clauses ahead within max_window_sec)
    pruned_clause_indices = set()
    cut_idx = 1

    for i in range(len(clauses) - 1):
        if i in pruned_clause_indices:
            continue
        c1 = clauses[i]
        text1 = c1["text"]
        w1_tokens = text1.split()
        if len(w1_tokens) < 2:
            continue

        for j in range(i + 1, min(i + 5, len(clauses))):
            if j in pruned_clause_indices:
                continue
            c2 = clauses[j]
            if c2["start"] - c1["start"] > max_window_sec:
                break
            
            text2 = c2["text"]
            w2_tokens = text2.split()
            if len(w2_tokens) < 2:
                continue

            if _has_conflicting_ordinal(text1, text2):
                continue

            sim = SequenceMatcher(None, text1, text2).ratio()
            
            # Check prefix match (e.g. "so today we are going to look at... -> so today we are going to...")
            prefix_match = False
            if len(w1_tokens) >= 2 and len(w2_tokens) >= 2:
                check_len = min(len(w1_tokens), len(w2_tokens), 4)
                if w1_tokens[:check_len] == w2_tokens[:check_len]:
                    prefix_match = True

            if sim >= similarity_thresh or prefix_match:
                # Clause 1 is the abandoned/stumbled take, Clause 2 is the kept take
                pruned_clause_indices.add(i)
                dur = round(c1["end"] - c1["start"], 2)
                cuts.append({
                    "id": f"rep_{cut_idx}",
                    "type": "repetition",
                    "label": "Repeated Take",
                    "text": f'"{c1["text"]}" ➔ "{c2["text"]}"',
                    "stumble_text": c1["text"],
                    "kept_text": c2["text"],
                    "start": c1["start"],
                    "end": c1["end"],
                    "duration": dur,
                    "enabled": True
                })
                cut_idx += 1
                break

    # 3. Detect immediate stutter / repeated word phrases (e.g., "we are we are", "the the")
    for i in range(len(words) - 1):
        w1 = clean_text(words[i]["word"])
        w2 = clean_text(words[i+1]["word"])
        if w1 and w1 == w2 and len(w1) > 1:
            pause = words[i+1]["start"] - words[i]["end"]
            if pause < 0.8:
                cuts.append({
                    "id": f"stutter_{cut_idx}",
                    "type": "repetition",
                    "label": "Stutter Repetition",
                    "text": f'"{w1} {w2}" (cut first "{w1}")',
                    "stumble_text": w1,
                    "kept_text": w2,
                    "start": words[i]["start"],
                    "end": words[i]["end"],
                    "duration": round(words[i]["end"] - words[i]["start"], 2),
                    "enabled": True
                })
                cut_idx += 1

    return cuts


def find_custom_fillers(
    words: List[Dict[str, Any]],
    filler_words: List[str]
) -> List[Dict[str, Any]]:
    """
    Detects occurrences of custom filler and repetition words (such as "so", "um", "uh", "like").
    Includes surrounding sentence snippet context for preview.
    """
    cuts = []
    if not words or not filler_words:
        return cuts

    target_set = {clean_text(w) for w in filler_words if clean_text(w)}
    if not target_set:
        return cuts

    for i, w in enumerate(words):
        cleaned = clean_text(w["word"])
        if cleaned in target_set:
            # Build context snippet: 3 words before + [WORD] + 3 words after
            prev_words = [words[k]["word"] for k in range(max(0, i-3), i)]
            next_words = [words[k]["word"] for k in range(i+1, min(len(words), i+4))]
            context_str = f"{' '.join(prev_words)} [{w['word']}] {' '.join(next_words)}".strip()

            dur = round(w["end"] - w["start"], 2)
            cuts.append({
                "id": f"filler_{i}",
                "type": "filler",
                "label": f'Filler Word: "{cleaned}"',
                "target_word": cleaned,
                "text": context_str,
                "start": max(0.0, round(w["start"] - 0.02, 3)),
                "end": round(w["end"] + 0.02, 3),
                "duration": dur,
                "enabled": True
            })

    return cuts


def find_bad_words(
    words: List[Dict[str, Any]],
    custom_bad_words: Optional[List[str]] = None
) -> List[Dict[str, Any]]:
    """
    Detects occurrences of profanities and custom bad words.
    """
    cuts = []
    if not words:
        return cuts

    bad_set = set(DEFAULT_BAD_WORDS)
    if custom_bad_words:
        for bw in custom_bad_words:
            c = clean_text(bw)
            if c:
                bad_set.add(c)

    for i, w in enumerate(words):
        cleaned = clean_text(w["word"])
        if cleaned in bad_set:
            prev_words = [words[k]["word"] for k in range(max(0, i-2), i)]
            next_words = [words[k]["word"] for k in range(i+1, min(len(words), i+3))]
            context_str = f"{' '.join(prev_words)} [{w['word']}] {' '.join(next_words)}".strip()

            dur = round(w["end"] - w["start"], 2)
            cuts.append({
                "id": f"bad_{i}",
                "type": "badword",
                "label": f'Bad Word: "{cleaned}"',
                "target_word": cleaned,
                "text": context_str,
                "start": max(0.0, round(w["start"] - 0.03, 3)),
                "end": round(w["end"] + 0.03, 3),
                "duration": dur,
                "enabled": True
            })

    return cuts


def run_full_semantic_scan(
    media_path: Path,
    prune_repetitions: bool = True,
    prune_fillers: bool = True,
    custom_fillers: Optional[List[str]] = None,
    prune_bad_words: bool = True,
    custom_bad_words: Optional[List[str]] = None,
    progress_cb = None,
    audio_stream_idx: int = 0,
    initial_prompt: str = "",
) -> Dict[str, Any]:
    """
    High-level entry point to scan media for repetitions, custom fillers, and bad words.
    Returns detected items sorted by timestamp and a comprehensive summary.
    """
    words, segments = transcribe_media_words(
        media_path,
        progress_cb,
        audio_stream_idx=audio_stream_idx,
        initial_prompt=initial_prompt,
    )

    if progress_cb: progress_cb(80, "Detecting stumbles, repeated takes, and words...")

    all_detected_cuts = []

    if prune_repetitions:
        rep_cuts = find_repetitions_and_stumbles(words, segments)
        all_detected_cuts.extend(rep_cuts)

    if prune_fillers:
        fillers = custom_fillers if custom_fillers is not None else DEFAULT_FILLER_WORDS
        filler_cuts = find_custom_fillers(words, fillers)
        all_detected_cuts.extend(filler_cuts)

    if prune_bad_words:
        bad_cuts = find_bad_words(words, custom_bad_words)
        all_detected_cuts.extend(bad_cuts)

    # Sort all cuts chronologically
    all_detected_cuts.sort(key=lambda x: x["start"])

    # Calculate summary metrics
    rep_count = sum(1 for c in all_detected_cuts if c["type"] == "repetition")
    filler_count = sum(1 for c in all_detected_cuts if c["type"] == "filler")
    bad_count = sum(1 for c in all_detected_cuts if c["type"] == "badword")
    total_cut_sec = sum(c["duration"] for c in all_detected_cuts)

    if progress_cb: progress_cb(100, f"Found {len(all_detected_cuts)} AI speech cuts")

    full_transcript = " ".join(s["text"] for s in segments if s.get("text"))
    clean_segments = [{"start": s["start"], "end": s["end"], "text": s["text"]} for s in segments]

    return {
        "status": "success",
        "detected_items": all_detected_cuts,
        "summary": {
            "total_items": len(all_detected_cuts),
            "repetitions_count": rep_count,
            "fillers_count": filler_count,
            "bad_words_count": bad_count,
            "total_ai_cuts_sec": round(total_cut_sec, 2)
        },
        "transcript_segments_count": len(segments),
        "total_words": len(words),
        "transcript": full_transcript,
        "segments": clean_segments,
        "words": words
    }


def apply_semantic_cuts_to_keep_ranges(
    raw_keep_ranges: List[Dict[str, float]],
    selected_cuts: List[Dict[str, Any]],
    min_keep_duration: float = 0.18
) -> List[Dict[str, float]]:
    """
    Subdivides and subtracts active semantic cut intervals from FastCut keep_ranges.
    """
    active_cuts = [c for c in selected_cuts if c.get("enabled", True)]
    if not active_cuts:
        return raw_keep_ranges

    # Normalize cut intervals
    intervals = []
    for c in active_cuts:
        s = c["start"]
        e = c["end"]
        if e > s:
            intervals.append({"start": s, "end": e})

    if not intervals:
        return raw_keep_ranges

    # Merge overlapping cut intervals
    intervals.sort(key=lambda x: x["start"])
    merged_cuts = []
    for cut in intervals:
        if not merged_cuts:
            merged_cuts.append(cut)
        else:
            prev = merged_cuts[-1]
            if cut["start"] <= prev["end"]:
                prev["end"] = max(prev["end"], cut["end"])
            else:
                merged_cuts.append(cut)

    # Subtract merged cuts from keep_ranges
    refined_ranges = []
    for r in raw_keep_ranges:
        r_start = r["start"]
        r_end = r["end"]

        pieces = [(r_start, r_end)]
        for cut in merged_cuts:
            new_pieces = []
            c_start = cut["start"]
            c_end = cut["end"]
            for p_start, p_end in pieces:
                if c_end <= p_start or c_start >= p_end:
                    new_pieces.append((p_start, p_end))
                else:
                    if c_start > p_start:
                        new_pieces.append((p_start, c_start))
                    if c_end < p_end:
                        new_pieces.append((c_end, p_end))
            pieces = new_pieces

        for p_start, p_end in pieces:
            dur = round(p_end - p_start, 3)
            if dur >= min_keep_duration:
                refined_ranges.append({
                    "start": round(p_start, 3),
                    "end": round(p_end, 3),
                    "duration": dur
                })

    return refined_ranges
