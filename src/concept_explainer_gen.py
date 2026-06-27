"""End-to-end generator for the data-driven ConceptExplainer Remotion comp
(fully code-generated explainer shorts — no stock video).

Reads projects/<proj>/shorts/<id>.yaml with:
  composition: concept-explainer
  voice_speed: 1.35
  scenes: [ {kind: title|diagram|formula|points, ..., narration, caption}, ... ]

Per scene: synthesize Irodori narration (first scene = energetic hook), probe
duration, write remotion/public/data/<id>.json, then render via the
ConceptExplainer composition.

Usage:
  .venv/bin/python -m src.concept_explainer_gen <project> <short_id>
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

import yaml
from dotenv import load_dotenv

load_dotenv()

REPO_ROOT = Path(__file__).resolve().parents[1]

from src.irodori_tts import IrodoriTTSClient  # noqa: E402

HOOK_CAPTION = "とても明るくテンション高めに、ワクワクと勢いを込めて、力強くグイグイ語る男性の声。"
MIN_DUR = {"title": 2.5, "diagram": 4.0, "formula": 3.5, "points": 4.0}


def probe_duration(path: Path) -> float:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=nw=1:nk=1", str(path)],
        check=True, capture_output=True, text=True,
    )
    return float(out.stdout.strip())


def fetch_bg(query: str, sub_dir: Path) -> str | None:
    """Fetch a 9:16 background clip (Pexels/Pixabay) for `query`, cached. Returns
    path relative to remotion/public, or None if nothing found."""
    sub_dir.mkdir(parents=True, exist_ok=True)
    existing = sorted(sub_dir.glob("v_*.mp4"))
    if not existing:
        cmd = [sys.executable, str(REPO_ROOT / "tools" / "stock_video_fetch.py"),
               query, "--out", str(sub_dir), "--count", "1", "--crop", "--source", "both"]
        print(f"[bg] {query!r} -> {sub_dir.relative_to(REPO_ROOT)}", flush=True)
        try:
            subprocess.run(cmd, check=True)
        except subprocess.CalledProcessError:
            return None
        existing = sorted(sub_dir.glob("v_*.mp4"))
    if not existing:
        return None
    return str(existing[0].relative_to(REPO_ROOT / "remotion" / "public"))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("project")
    ap.add_argument("short_id")
    ap.add_argument("--force-audio", action="store_true")
    args = ap.parse_args()

    proj_dir = REPO_ROOT / "projects" / args.project
    yaml_path = proj_dir / "shorts" / f"{args.short_id}.yaml"
    if not yaml_path.exists():
        print(f"not found: {yaml_path}", file=sys.stderr)
        return 1
    spec = yaml.safe_load(yaml_path.read_text())
    if spec.get("composition") != "concept-explainer":
        print(f"composition must be 'concept-explainer', got {spec.get('composition')!r}", file=sys.stderr)
        return 1
    sid = spec.get("id") or args.short_id
    base_speed = float(spec.get("voice_speed", 1.35))

    # voice config from project.yaml (Irodori male)
    pdata = yaml.safe_load((proj_dir / "project.yaml").read_text()) if (proj_dir / "project.yaml").exists() else {}
    pvoice = pdata.get("voice", {}) or {}
    pnarr = pdata.get("narrator", {}) or {}
    endpoint = pvoice.get("endpoint")
    caption = pnarr.get("voice_caption")
    ref = pnarr.get("voice_ref_wav")
    ref_abs = None
    if ref:
        rp = Path(ref)
        ref_abs = str(rp if rp.is_absolute() else proj_dir / rp)
    gap = float(pnarr.get("segment_gap_sec", 0.4) or 0.4)

    client = IrodoriTTSClient(endpoint=endpoint) if endpoint else IrodoriTTSClient()

    pub_audio = REPO_ROOT / "remotion" / "public" / "audio" / sid
    pub_data = REPO_ROOT / "remotion" / "public" / "data"
    pub_audio.mkdir(parents=True, exist_ok=True)
    pub_data.mkdir(parents=True, exist_ok=True)

    stock_root = REPO_ROOT / "remotion" / "public" / "stock" / sid
    global_bg = spec.get("background")
    bg_cache: dict[str, str | None] = {}

    scenes_out = []
    for i, sc in enumerate(spec["scenes"]):
        kind = sc["kind"]
        out_scene = {k: v for k, v in sc.items() if k not in ("narration", "bg_query", "bg_queries")}
        # darkened stock-video background(s). Multiple queries => the scene cuts
        # between several clips over its duration (so a long scene isn't one shot).
        queries = sc.get("bg_queries") or ([sc["bg_query"]] if sc.get("bg_query") else ([global_bg] if global_bg else []))
        bgs = []
        for q in queries:
            if q not in bg_cache:
                bg_cache[q] = fetch_bg(q, stock_root / f"bg_{len(bg_cache)}")
            if bg_cache[q]:
                bgs.append(bg_cache[q])
        if bgs:
            out_scene["backgrounds"] = bgs
        narr = sc.get("narration")
        dur = 0.0
        if narr:
            mp3 = pub_audio / f"narr_{i:02d}.mp3"
            if not mp3.exists() or args.force_audio:
                # first scene = energetic hook (faster + high-tension caption)
                spd = round(base_speed * 1.18, 3) if i == 0 else base_speed
                cap = HOOK_CAPTION if i == 0 else caption
                client.synthesize(narr, mp3, caption=cap, speed=spd, ref_wav=ref_abs, gap_sec=gap)
            dur = probe_duration(mp3)
            out_scene["narration_file"] = f"audio/{sid}/{mp3.name}"
            out_scene["text"] = narr          # spoken text -> active (karaoke) captions
            out_scene["narr_sec"] = round(dur, 3)
        out_scene["duration_sec"] = round(max(dur + 0.4, MIN_DUR.get(kind, 4.0)), 3)
        scenes_out.append(out_scene)

    payload = {
        "id": sid,
        "fps": 30,
        "width": 1080,
        "height": 1920,
        "accent": spec.get("accent"),
        "scenes": scenes_out,
        "total_duration_sec": round(sum(s["duration_sec"] for s in scenes_out), 3),
    }
    out_json = pub_data / f"{sid}.json"
    out_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2))
    print(f"wrote {out_json} ({payload['total_duration_sec']:.1f}s, {len(scenes_out)} scenes)", flush=True)
    client.close()

    out_dir = proj_dir / "output" / "shorts" / sid / "ja"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_mp4 = out_dir / "short.mp4"
    props = json.dumps({"dataPath": f"data/{sid}.json"})
    print(f"[render] -> {out_mp4.relative_to(REPO_ROOT)}", flush=True)
    subprocess.run(["npx", "remotion", "render", "ConceptExplainer", str(out_mp4), "--props", props],
                   check=True, cwd=REPO_ROOT / "remotion")
    print(f"\n✓ done: {out_mp4}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
