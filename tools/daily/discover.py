#!/usr/bin/env python
"""Shared discovery for the daily pipeline. No manifest needed — state is the
filesystem: a toplist short is 'to generate' if it has no rendered mp4, and 'to
upload' if it has a valid mp4 but isn't in the channel's uploads record yet."""
from __future__ import annotations

import json
import os
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[2]

# The 8 trivia channels that use the Envato+Irodori toplist format, with their
# YouTube upload tokens.
CHANNELS = [
    ("animals", "baltoon_animals"),
    ("astronomy", "baltoon_astronomy"),
    ("japan_praise", "baltoon_japan_praise"),
    ("math", "baltoon_math"),
    ("physics_anime", "baltoon_physics"),
    ("sports_legends", "baltoon_sports_legends"),
    ("love_psych", "baltoon_love_psych"),
    ("mens_love", "baltoon_mens_love"),
]


def _is_toplist(yaml_path: Path) -> str | None:
    try:
        d = yaml.safe_load(yaml_path.read_text())
    except Exception:
        return None
    if not isinstance(d, dict) or d.get("composition") != "remotion-toplist":
        return None
    return d.get("id") or yaml_path.stem


def mp4_path(proj: str, sid: str) -> Path:
    return REPO / "projects" / proj / "output" / "shorts" / sid / "ja" / "short.mp4"


def uploaded_sids(proj: str) -> set[str]:
    f = REPO / "projects" / proj / ".youtube_shorts_uploads.json"
    if not f.exists():
        return set()
    try:
        return set(json.loads(f.read_text()).get("uploads", {}).keys())
    except Exception:
        return set()


def to_generate() -> list[tuple[str, str]]:
    """toplist shorts with no rendered mp4 yet."""
    out = []
    for proj, _tok in CHANNELS:
        d = REPO / "projects" / proj / "shorts"
        if not d.is_dir():
            continue
        for y in sorted(d.glob("*.yaml")):
            sid = _is_toplist(y)
            if sid and not mp4_path(proj, sid).exists():
                out.append((proj, sid))
    return out


def to_upload() -> list[tuple[str, str, str]]:
    """(proj, sid, token) for toplist shorts with a valid mp4 not yet uploaded."""
    out = []
    for proj, tok in CHANNELS:
        d = REPO / "projects" / proj / "shorts"
        if not d.is_dir():
            continue
        up = uploaded_sids(proj)
        for y in sorted(d.glob("*.yaml")):
            sid = _is_toplist(y)
            if not sid or sid in up:
                continue
            mp = mp4_path(proj, sid)
            if mp.exists() and mp.stat().st_size > 100_000:
                out.append((proj, sid, tok))
    return out


if __name__ == "__main__":
    import sys
    what = sys.argv[1] if len(sys.argv) > 1 else "generate"
    if what == "generate":
        for proj, sid in to_generate():
            print(f"{proj} {sid}")
    else:
        for proj, sid, tok in to_upload():
            print(f"{proj} {sid} {tok}")
