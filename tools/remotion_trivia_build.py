#!/usr/bin/env python
"""Build a Remotion `TriviaShort` from an existing single-topic short.

Reuses already-generated panel images and per-segment narration mp3s from the
standard `short_gen` pipeline (no image/TTS regeneration), then:
  - copies panels -> remotion/public/images/trivia-<sid>/pNN.png
  - copies narration -> remotion/public/audio/trivia-<sid>/seg_NN.mp3
  - splits each narration line into karaoke chunks (timed by char weight)
  - writes remotion/public/data/trivia-<sid>.json for the React composition

Usage:
  .venv/bin/python tools/remotion_trivia_build.py animals animals-octopus-3-hearts
  .venv/bin/python tools/remotion_trivia_build.py animals animals-octopus-3-hearts --language ja
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]

# Reusable scene-change whoosh already rendered for another short (no new cost).
DEFAULT_WHOOSH = REPO_ROOT / "remotion" / "public" / "audio" / "animals-biggest-top5" / "whoosh.mp3"

PANEL_PAD_SEC = 0.35  # tail padding after each narration line


def probe_duration(path: Path) -> float:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=nw=1:nk=1", str(path)],
        check=True, capture_output=True, text=True,
    )
    return float(out.stdout.strip())


def split_chunks(text: str, narration_dur: float, max_len: int = 9) -> list[dict]:
    """Split a JA narration line into short karaoke phrases and assign each a
    [t0, t1] window (fraction of the line) proportional to its character count.

    Speech starts a touch after the audio begins and the last phrase lingers,
    so we map char-weight onto [lead, 1.0] with lead ~0.06."""
    # Normalize, drop spaces.
    s = text.strip().replace("　", "").replace(" ", "")
    # First break on Japanese punctuation, keeping it attached.
    raw = re.split(r"(?<=[、。!?！？])", s)
    pieces: list[str] = []
    for part in raw:
        part = part.strip()
        if not part:
            continue
        # Further chop long runs at ~max_len chars on kana/kanji boundaries.
        while len(part) > max_len:
            cut = max_len
            pieces.append(part[:cut])
            part = part[cut:]
        pieces.append(part)
    if not pieces:
        pieces = [s]

    # Weight by visible char count (punctuation counts a little for the pause).
    weights = [max(1, len(p)) for p in pieces]
    total_w = sum(weights)
    lead = 0.06
    chunks: list[dict] = []
    acc = 0.0
    for p, w in zip(pieces, weights):
        t0 = lead + (1 - lead) * (acc / total_w)
        acc += w
        t1 = lead + (1 - lead) * (acc / total_w)
        chunks.append({"text": p, "t0": round(t0, 4), "t1": round(t1, 4)})
    return chunks


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("project")
    ap.add_argument("short_id")
    ap.add_argument("--language", default="ja")
    args = ap.parse_args()

    proj, sid, lang = args.project, args.short_id, args.language
    yaml_path = REPO_ROOT / "projects" / proj / "shorts" / f"{sid}.yaml"
    spec = yaml.safe_load(yaml_path.read_text())
    block = spec.get(lang) or spec.get("ja")
    narration = block["narration"]

    panels_dir = REPO_ROOT / "projects" / proj / "work" / "shorts" / sid / "panels"
    narr_dir = REPO_ROOT / "projects" / proj / "work" / "shorts" / sid / lang / "narration"

    out_id = f"trivia-{sid}"
    img_out = REPO_ROOT / "remotion" / "public" / "images" / out_id
    aud_out = REPO_ROOT / "remotion" / "public" / "audio" / out_id
    data_out = REPO_ROOT / "remotion" / "public" / "data"
    for d in (img_out, aud_out, data_out):
        d.mkdir(parents=True, exist_ok=True)

    # Scene-change whoosh (reuse an existing one).
    whoosh_rel = None
    if DEFAULT_WHOOSH.exists():
        shutil.copy(DEFAULT_WHOOSH, aud_out / "whoosh.mp3")
        whoosh_rel = f"audio/{out_id}/whoosh.mp3"

    segments: list[dict] = []
    for i, n in enumerate(narration):
        panel_id = n["panel"]  # e.g. "p1"
        # Prefer the canvas-fitted 1080x1920 panel; fall back to raw.
        src_img = panels_dir / f"gen_{panel_id}_fit.png"
        if not src_img.exists():
            src_img = panels_dir / f"gen_{panel_id}.png"
        if not src_img.exists():
            raise FileNotFoundError(f"panel image missing: {src_img}")
        dst_img = img_out / f"p{i:02d}.png"
        shutil.copy(src_img, dst_img)

        src_mp3 = narr_dir / f"seg_{i:02d}.mp3"
        if not src_mp3.exists():
            raise FileNotFoundError(f"narration missing: {src_mp3} (run short_gen first)")
        dst_mp3 = aud_out / f"seg_{i:02d}.mp3"
        shutil.copy(src_mp3, dst_mp3)
        dur = probe_duration(dst_mp3)

        segments.append({
            "image": f"images/{out_id}/{dst_img.name}",
            "narration_file": f"audio/{out_id}/{dst_mp3.name}",
            "narration_duration": round(dur, 3),
            "duration_sec": round(dur + PANEL_PAD_SEC, 3),
            "caption": n.get("caption", ""),
            "chunks": split_chunks(n["text"], dur),
        })

    payload = {
        "id": out_id,
        "fps": 30,
        "width": 1080,
        "height": 1920,
        "hook_caption": block.get("hook_caption", ""),
        "series_brand": block.get("series_brand", ""),
        "emoji": block.get("chip_emoji", "🔎"),
        "scene_change_sfx": whoosh_rel,
        "bgm": None,
        "bgm_volume": 0.1,
        "total_duration_sec": round(sum(s["duration_sec"] for s in segments), 3),
        "segments": segments,
    }
    out_json = data_out / f"{out_id}.json"
    out_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2))
    print(f"wrote {out_json}")
    print(f"  {len(segments)} panels, total {payload['total_duration_sec']:.1f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
