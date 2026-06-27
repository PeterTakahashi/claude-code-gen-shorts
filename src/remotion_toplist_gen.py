"""End-to-end Remotion TOP-N short generator.

Reads a project YAML at projects/<proj>/shorts/<id>.yaml with:
  composition: remotion-toplist
  title:    {text, subtitle, narration, stock_query}
  outro:    {ja_main, ja_sub, caption, narration}
  entries:  [{rank, ja_name, en_name, speed_kmh|value, caption, narration,
              stock_query, sfx_prompt, clip_offset_sec?}, ...]
  scene_change_sfx: text prompt

Pipeline:
  1) for each entry's stock_query: tools/stock_video_fetch.py (cached)
  2) write derived spec YAML under remotion/data/<id>.yaml resolving local clips
  3) tools/remotion_toplist_build.py to produce audio + remotion/public/data/<id>.json
  4) npx remotion render Toplist projects/<proj>/output/shorts/<id>/ja/short.mp4

Usage:
  .venv/bin/python -m src.remotion_toplist_gen <proj> <short_id>
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import yaml
from dotenv import load_dotenv

load_dotenv()

REPO_ROOT = Path(__file__).resolve().parents[1]


# Stock source: "both" (Pexels+Pixabay, free), "pexels", "pixabay", or "envato"
# (premium 4K via the logged-in envato-agent-browser session). Override per run
# with --source / the STOCK_SOURCE env var.
STOCK_SOURCE = os.environ.get("STOCK_SOURCE", "both")


def slugify(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def fetch_stock(query: str, sub_dir: Path, count: int = 2, force: bool = False) -> Path | None:
    """Return path to first vertical-cropped clip, or None if none was produced
    (e.g. a clip whose source format couldn't be transcoded). Callers skip None.

    Envato downloads cost a subscription credit each, so we fetch a single clip
    per query there; free libraries fetch `count` for variety.
    """
    sub_dir.mkdir(parents=True, exist_ok=True)
    # Ignore 0-byte / empty files left behind by a previously-failed crop, so a
    # broken cache entry isn't mistaken for a valid clip (Remotion 500s on those).
    existing = [p for p in sorted(sub_dir.glob("v_*.mp4")) if p.stat().st_size > 1024]
    if existing and not force:
        return existing[0]
    eff_count = 1 if STOCK_SOURCE == "envato" else count
    cmd = [
        sys.executable,
        str(REPO_ROOT / "tools" / "stock_video_fetch.py"),
        query,
        "--out",
        str(sub_dir),
        "--count",
        str(eff_count),
        "--crop",
        "--source",
        STOCK_SOURCE,
    ]
    print(f"[stock:{STOCK_SOURCE}] {query!r} -> {sub_dir.relative_to(REPO_ROOT)}", flush=True)
    subprocess.run(cmd, check=True)
    produced = sorted(sub_dir.glob("v_*.mp4"))
    if not produced:
        print(f"[stock:{STOCK_SOURCE}] no usable clip for {query!r} — skipping", flush=True)
        return None
    return produced[0]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("project")
    ap.add_argument("short_id")
    ap.add_argument("--force-stock", action="store_true", help="re-download stock clips")
    ap.add_argument("--force-audio", action="store_true", help="re-synth narration + SFX")
    ap.add_argument(
        "--source",
        choices=["both", "pexels", "pixabay", "envato"],
        default=None,
        help="stock source (default: STOCK_SOURCE env or 'both'); 'envato' uses "
        "the logged-in envato-agent-browser session",
    )
    args = ap.parse_args()

    global STOCK_SOURCE
    if args.source:
        STOCK_SOURCE = args.source

    proj_dir = REPO_ROOT / "projects" / args.project
    yaml_path = proj_dir / "shorts" / f"{args.short_id}.yaml"
    if not yaml_path.exists():
        print(f"not found: {yaml_path}", file=sys.stderr)
        return 1

    spec = yaml.safe_load(yaml_path.read_text())
    if spec.get("composition") != "remotion-toplist":
        print(f"composition must be 'remotion-toplist', got {spec.get('composition')!r}", file=sys.stderr)
        return 1

    sid = spec.get("id") or args.short_id

    # 1) Fetch stock per query
    stock_root = REPO_ROOT / "remotion" / "public" / "stock" / sid

    def rel_clip(p: Path) -> str:
        return str(p.relative_to(REPO_ROOT / "remotion" / "public"))

    derived: dict = {
        "id": sid,
        "voice_style_id": int(spec.get("voice_style_id", 1310138977)),
        "voice_speed": float(spec.get("voice_speed", 1.4)),
        "scene_change_sfx": spec.get("scene_change_sfx"),
    }

    # Carry the project's narration backend into the derived spec so the build
    # step can pick Irodori (VoiceDesign male) over the Aivis default. Resolve
    # the timbre ref_wav to an absolute path here (build runs from a different cwd).
    proj_yaml = proj_dir / "project.yaml"
    pdata = yaml.safe_load(proj_yaml.read_text()) if proj_yaml.exists() else {}
    pvoice = pdata.get("voice", {}) or {}
    pnarr = pdata.get("narrator", {}) or {}
    if pvoice.get("engine") == "irodori":
        ref = pnarr.get("voice_ref_wav")
        ref_abs = None
        if ref:
            rp = Path(ref)
            ref_abs = str(rp if rp.is_absolute() else proj_dir / rp)
        derived["voice"] = {
            "engine": "irodori",
            "endpoint": pvoice.get("endpoint"),
            "caption": pnarr.get("voice_caption"),
            "ref_wav": ref_abs,
            "segment_gap_sec": float(pnarr.get("segment_gap_sec", 0.0) or 0.0),
        }
    if spec.get("heygen"):
        derived["heygen"] = spec["heygen"]
    if spec.get("bgm"):
        derived["bgm"] = spec["bgm"]
    if spec.get("bgm_volume") is not None:
        derived["bgm_volume"] = spec["bgm_volume"]

    t = spec["title"]
    title_clip = fetch_stock(t["stock_query"], stock_root / "title", count=1, force=args.force_stock)
    derived["title"] = {
        "text": t["text"],
        "subtitle": t.get("subtitle", ""),
        "narration": t["narration"],
        "duration_sec": float(t.get("duration_sec", 3.0)),
        # clip filled below — fall back to an entry clip if the title fetch failed
        "clip": rel_clip(title_clip) if title_clip is not None else None,
    }

    derived["entries"] = []
    for e in spec["entries"]:
        slug = slugify(e.get("en_name") or e["ja_name"])
        # Stock clips — accept either `stock_query` (single, legacy) or
        # `stock_queries` (list, cycled within the rank segment for ≤3s rule).
        queries: list[str] = []
        if e.get("stock_queries"):
            queries = list(e["stock_queries"])
        elif e.get("stock_query"):
            queries = [e["stock_query"]]
        clip_paths: list[Path] = []
        for qi, q in enumerate(queries):
            sub = stock_root / f"rank{e['rank']}_{slug}_q{qi}"
            p = fetch_stock(q, sub, count=2, force=args.force_stock)
            if p is not None:
                clip_paths.append(p)
        if not clip_paths:
            print(f"[warn] rank {e['rank']} has no usable clip; skipping entry", flush=True)
            continue
        ed = {
            "rank": e["rank"],
            "ja_name": e["ja_name"],
            "en_name": e.get("en_name", ""),
            "caption": e["caption"],
            "narration": e["narration"],
            "duration_sec": float(e.get("duration_sec", 5.5)),
            "clip": rel_clip(clip_paths[0]),
            "clips": [rel_clip(p) for p in clip_paths],
            "clip_offset_sec": float(e.get("clip_offset_sec", 0.0)),
            "sfx_prompt": e.get("sfx_prompt"),
        }
        if "speed_kmh" in e:
            ed["speed_kmh"] = e["speed_kmh"]
        if "value" in e:
            ed["value"] = e["value"]
            ed["value_unit"] = e.get("value_unit", "")
        if "image_prompt" in e:
            ed["image_prompt"] = e["image_prompt"]
        if "wiki" in e:
            ed["wiki"] = e["wiki"]
        if "wiki_lang" in e:
            ed["wiki_lang"] = e["wiki_lang"]
        if "url" in e:
            ed["url"] = e["url"]
        if "extra_photos" in e:
            ed["extra_photos"] = e["extra_photos"]
        derived["entries"].append(ed)

    # Title clip fallback: if the title's own stock query produced nothing
    # (e.g. every candidate timed out), borrow an entry clip so the title still
    # has a background — and if there are no clips at all, skip the short rather
    # than crash.
    if derived["title"].get("clip") is None:
        borrow = next((ed["clip"] for ed in derived["entries"] if ed.get("clip")), None)
        if borrow is None:
            print(f"[warn] {sid}: no usable clips at all — skipping short", flush=True)
            return 0
        derived["title"]["clip"] = borrow

    if spec.get("hook"):
        h = spec["hook"]
        hook_clips: list[Path] = []
        for qi, q in enumerate(h.get("stock_queries", [])):
            sub = stock_root / f"hook_q{qi}"
            p = fetch_stock(q, sub, count=2, force=args.force_stock)
            if p is not None:
                hook_clips.append(p)
        derived["hook"] = {
            "narration": h["narration"],
            "duration_sec": float(h.get("duration_sec", 4.0)),
        }
        if hook_clips:
            derived["hook"]["clips"] = [rel_clip(p) for p in hook_clips]
        else:
            # Hook queries all failed (e.g. every candidate timed out). Reuse the
            # entry clips so the hook still has a background and the composition
            # never receives an undefined clip (which crashes the render).
            borrowed = [ed["clip"] for ed in derived["entries"] if ed.get("clip")]
            if borrowed:
                derived["hook"]["clips"] = borrowed[:3]
            else:
                # no clips anywhere → drop the hook segment entirely
                derived.pop("hook", None)
    if spec.get("outro"):
        o = spec["outro"]
        derived["outro"] = {
            "ja_main": o["ja_main"],
            "ja_sub": o.get("ja_sub", ""),
            "caption": o.get("caption", ""),
            "duration_sec": float(o.get("duration_sec", 2.2)),
        }
        if o.get("narration"):
            derived["outro"]["narration"] = o["narration"]
        if o.get("sfx_prompt"):
            derived["outro"]["sfx_prompt"] = o["sfx_prompt"]
        if o.get("clip"):
            derived["outro"]["clip"] = o["clip"]
            derived["outro"]["clip_offset_sec"] = float(o.get("clip_offset_sec", 0.0))

    # 2) Write derived YAML
    derived_yaml = REPO_ROOT / "remotion" / "data" / f"{sid}.yaml"
    derived_yaml.parent.mkdir(parents=True, exist_ok=True)
    derived_yaml.write_text(yaml.safe_dump(derived, allow_unicode=True, sort_keys=False))

    # 3) Audio + JSON
    build_cmd = [
        sys.executable,
        str(REPO_ROOT / "tools" / "remotion_toplist_build.py"),
        str(derived_yaml),
    ]
    if args.force_audio:
        build_cmd.append("--force")
    print("[build] generating narration + SFX + data JSON", flush=True)
    subprocess.run(build_cmd, check=True)

    # 4) Render
    out_dir = proj_dir / "output" / "shorts" / sid / "ja"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_mp4 = out_dir / "short.mp4"
    props = json.dumps({"dataPath": f"data/{sid}.json"})
    render_cmd = [
        "npx",
        "remotion",
        "render",
        "Toplist",
        str(out_mp4),
        "--props",
        props,
    ]
    print(f"[render] -> {out_mp4.relative_to(REPO_ROOT)}", flush=True)
    subprocess.run(render_cmd, check=True, cwd=REPO_ROOT / "remotion")

    print(f"\n✓ done: {out_mp4}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
