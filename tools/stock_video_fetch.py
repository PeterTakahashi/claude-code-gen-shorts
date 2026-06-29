#!/usr/bin/env python
"""Fetch landscape stock video clips from Pexels / Pixabay / Envato and
(optionally) center-crop them to 9:16 1080x1920 via ffmpeg.

Usage:
  PEXELS_API_KEY=... PIXABAY_API_KEY=... \
    python tools/stock_video_fetch.py "cheetah running" \
      --out remotion/public/stock/cheetah --count 3 --source both --crop

  # Envato (uses the persistent browser session from envato-mcp):
  python tools/stock_video_fetch.py "Burj Khalifa drone aerial" \
      --out remotion/public/stock/burj --count 1 --source envato --crop

Writes downloaded files and a _meta.json (attribution + original urls) into --out.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import requests
from dotenv import load_dotenv

load_dotenv()

PEXELS = os.environ.get("PEXELS_API_KEY")
PIXABAY = os.environ.get("PIXABAY_API_KEY")


def pexels_search(query: str, per_page: int = 10) -> list[dict[str, Any]]:
    if not PEXELS:
        return []
    r = requests.get(
        "https://api.pexels.com/videos/search",
        params={"query": query, "per_page": per_page, "orientation": "landscape"},
        headers={"Authorization": PEXELS},
        timeout=30,
    )
    r.raise_for_status()
    out: list[dict[str, Any]] = []
    for v in r.json().get("videos", []):
        files = sorted(
            [f for f in v["video_files"] if f.get("file_type") == "video/mp4"],
            key=lambda f: f.get("width", 0),
            reverse=True,
        )
        if not files:
            continue
        best = files[0]
        out.append(
            {
                "source": "pexels",
                "id": v["id"],
                "url": best["link"],
                "width": best["width"],
                "height": best["height"],
                "duration": v["duration"],
                "user": v["user"]["name"],
                "user_url": v["user"]["url"],
                "page_url": v["url"],
            }
        )
    return out


def envato_search_and_download(query: str, out_dir: Path, count: int = 1) -> list[dict[str, Any]]:
    """Search Envato Stock and download `count` items into `out_dir`.

    Uses the persistent browser session managed by envato-mcp
    (~/.envato-mcp/profile). The user must have signed in once via
    `envato-mcp login` or the agent-browser CLI before this works.

    Returns the same shape as pexels/pixabay results plus a `raw_file` /
    `vertical_file` path so the rest of the pipeline can treat them uniformly.
    """
    try:
        from envato_mcp.browser import Browser, BrowserConfig
        from envato_mcp.envato import item_url, search_url
    except ImportError as ex:  # noqa: BLE001
        raise RuntimeError(
            "envato_mcp not installed. Run `uv pip install -e "
            "/Users/apple/dev/claude-code/envato-agent-browser/envato_mcp` "
            "or pip install envato-mcp."
        ) from ex
    import json
    import re
    import zipfile

    out_dir.mkdir(parents=True, exist_ok=True)
    # Only ONE Chrome can hold the persistent --profile at a time (Chrome's
    # singleton lock), and a still-running daemon ignores this call's
    # --download-path (agent-browser honors it only at first launch). So close
    # any stale "envato" daemon first, do the work, then close ours. The login
    # lives in the Chrome --profile; force the signed-in profile dir + skip the
    # "Who's using Chrome?" picker via AGENT_BROWSER_ARGS=--profile-directory=...
    import glob as _glob
    import time as _time
    _sess = os.environ.get("ENVATO_MCP_SESSION", "envato")
    subprocess.run(["agent-browser", "--session-name", _sess, "close"],
                   capture_output=True, timeout=30)
    # Clear this profile's stale singleton lock before opening. Under parallel
    # workers the previous Chrome may not release the lock before the next open,
    # causing "SingletonLock: File exists" — remove it explicitly.
    _prof = os.path.expanduser(os.environ.get("ENVATO_MCP_PROFILE", "~/.envato-mcp/profile"))
    # Reap any leftover Chrome on THIS profile (helper processes accumulate across
    # the ~14 per-query opens otherwise). Safe: each worker uses this profile
    # sequentially, so nothing live is killed. Profile path is unique per worker.
    subprocess.run(["pkill", "-9", "-f", f"user-data-dir={_prof}"], capture_output=True)
    for _f in _glob.glob(os.path.join(_prof, "Singleton*")):
        try:
            os.remove(_f)
        except OSError:
            pass
    _time.sleep(0.5)
    cfg = BrowserConfig(download_path=out_dir / ".dl")
    cfg.download_path.mkdir(parents=True, exist_ok=True)
    b = Browser(cfg)
    try:
        return _envato_collect(b, query, out_dir, count)
    finally:
        try:
            b.close()
        except Exception:  # noqa: BLE001
            pass


def _envato_collect(b: "Browser", query: str, out_dir: Path, count: int) -> list[dict[str, Any]]:
    import json
    import re
    import zipfile

    from envato_mcp.envato import item_url, search_url

    b.open(search_url(query, "stock-video"), wait=True, timeout=60.0)
    expr = (
        "JSON.stringify("
        "Array.from(document.querySelectorAll('a[href*=\"/search/stock-video/\"]'))"
        ".map(a => {"
        "  const m = a.href.match(/\\/search\\/stock-video\\/([a-f0-9-]{36})/);"
        "  if (!m) return null;"
        "  const card = a.closest('div, li, article');"
        "  const author = ((card && card.querySelector('a[href*=\"filter.portfolio=\"]')) || {}).textContent || '';"
        "  return {id: m[1], url: a.href, author: author.trim()};"
        "}).filter(Boolean).slice(0, 12))"
    )
    raw = b.eval_js(expr).strip().strip('"').replace('\\"', '"').replace("\\\\", "\\")
    try:
        items = json.loads(raw)
    except json.JSONDecodeError:
        items = []

    seen: set[str] = set()
    picked: list[dict[str, Any]] = []
    for it in items:
        if it["id"] in seen:
            continue
        seen.add(it["id"])
        picked.append(it)
        # Keep ONE spare so a timed-out/failed download can fall back to the
        # next candidate without spending too long on a single slow query.
        if len(picked) >= count + 1:
            break

    out: list[dict[str, Any]] = []
    for it in picked:
        if len(out) >= count:
            break
        try:
            b.open(item_url(it["id"], "stock-video"), wait=True, timeout=60.0)
            snap = b.snapshot_text()
            m = re.search(r'button "Download[^"]*" \[ref=(@?e\d+)\]', snap)
            if not m:
                print(f"  [envato] no Download button for {it['id']}", flush=True)
                continue
            ref = m.group(1)
            if not ref.startswith("@"):
                ref = "@" + ref
            b.click_ref(ref)
            # 180s is plenty for a normal clip; a slower one is likely stuck, and
            # waiting 7min × multiple candidates would blow the daily batch budget.
            dl_path = b.wait_download_complete(timeout_s=180.0)
            # Envato delivers either a ZIP (with the video inside) or the raw
            # .mov/.mp4 directly. Handle both.
            if zipfile.is_zipfile(dl_path):
                with zipfile.ZipFile(dl_path, "r") as zf:
                    names = [n for n in zf.namelist() if not n.endswith("/")]
                    zf.extractall(out_dir)
                dl_path.unlink(missing_ok=True)
                candidates = [out_dir / n for n in names]
                video = max(candidates, key=lambda p: p.stat().st_size)
            else:
                video = dl_path
        except Exception as ex:  # noqa: BLE001
            # Download timeout / page issue / extract error — skip this item and
            # try the next candidate rather than aborting the whole short.
            print(f"  [envato] item {it['id'][:8]} failed, skipping: {ex}",
                  file=sys.stderr, flush=True)
            continue
        target = out_dir / f"raw_envato_{it['id'][:8]}{video.suffix}"
        if video.resolve() != target.resolve():
            video.replace(target)
        out.append(
            {
                "source": "envato",
                "id": it["id"],
                "url": it["url"],
                "user": it.get("author", ""),
                "user_url": "",
                "page_url": it["url"],
                "raw_file": target.name,
                "duration": None,
                "width": None,
                "height": None,
            }
        )
    return out


def pixabay_search(query: str, per_page: int = 10) -> list[dict[str, Any]]:
    if not PIXABAY:
        return []
    r = requests.get(
        "https://pixabay.com/api/videos/",
        params={"key": PIXABAY, "q": query, "per_page": per_page},
        timeout=30,
    )
    r.raise_for_status()
    out: list[dict[str, Any]] = []
    for v in r.json().get("hits", []):
        files = v["videos"]
        best = files.get("large") or files.get("medium") or files.get("small")
        if not best or not best.get("url"):
            continue
        out.append(
            {
                "source": "pixabay",
                "id": v["id"],
                "url": best["url"],
                "width": best["width"],
                "height": best["height"],
                "duration": v["duration"],
                "user": v.get("user", ""),
                "user_url": f"https://pixabay.com/users/{v.get('user', '')}-{v.get('user_id', '')}/",
                "page_url": v.get("pageURL", ""),
            }
        )
    return out


def download(url: str, dest: Path) -> None:
    print(f"  -> {dest.name}", flush=True)
    headers = {"User-Agent": "Mozilla/5.0 (webtoon-gen stock fetcher)"}
    with requests.get(url, headers=headers, stream=True, timeout=120) as r:
        r.raise_for_status()
        with open(dest, "wb") as f:
            for chunk in r.iter_content(chunk_size=1 << 20):
                if chunk:
                    f.write(chunk)


def _probe_dims(src: Path) -> tuple[int, int]:
    """Return (width, height) of the source video, or (0, 0) on failure."""
    try:
        out = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "v:0",
             "-show_entries", "stream=width,height", "-of", "csv=p=0:s=x", str(src)],
            check=True, capture_output=True, text=True,
        ).stdout.strip()
        w, h = out.split("x")[:2]
        return int(w), int(h)
    except Exception:
        return 0, 0


def _detect_subject_center_x(frame_path: Path, query: str) -> float | None:
    """Use Gemini vision on a single frame to locate the query's main subject.
    Returns its normalized horizontal centre (0..1), or None if not found / unavailable.
    Only the FIRST frame is inspected (subject barely moves in a few-second clip),
    keeping the recognition cost to one call per clip."""
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        return None
    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=key)
        prompt = (
            f'This is a single frame from a stock video found with the search query: "{query}". '
            "Locate the MAIN subject of that query in the image. "
            'Respond with ONLY a JSON object {"xmin":N,"xmax":N} giving the subject\'s horizontal '
            "extent as integers 0-1000 (left=0, right=1000). "
            "If that subject is NOT clearly visible in this frame, respond with exactly: null"
        )
        resp = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=[
                types.Part.from_bytes(data=frame_path.read_bytes(), mime_type="image/jpeg"),
                prompt,
            ],
        )
        txt = (resp.text or "").strip()
        if txt.startswith("```"):
            txt = txt.strip("`")
            if txt.lower().startswith("json"):
                txt = txt[4:]
        txt = txt.strip()
        if txt.lower() == "null" or not txt:
            return None
        bb = json.loads(txt)
        cx = (float(bb["xmin"]) + float(bb["xmax"])) / 2.0 / 1000.0
        return max(0.0, min(1.0, cx))
    except Exception as ex:  # noqa: BLE001
        print(f"  [warn] subject detect failed: {ex}", file=sys.stderr, flush=True)
        return None


def crop_vertical(src: Path, dst: Path, w: int = 1080, h: int = 1920, query: str | None = None) -> None:
    """Crop the source to 9:16 (1080x1920). When `query` is given, detect the
    subject on the first frame and position the crop window so the subject stays
    in frame (instead of a blind centre-crop)."""
    vf = f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}"  # default: centre
    if query:
        ow, oh = _probe_dims(src)
        # subject-aware horizontal crop only matters for landscape-ish clips
        scaled_w = round(ow * h / oh) if oh else 0
        scaled_w -= scaled_w % 2
        if scaled_w > w:
            frame = dst.with_name(dst.stem + "_ff.jpg")
            try:
                subprocess.run(
                    ["ffmpeg", "-y", "-ss", "0", "-i", str(src), "-map", "0:v:0",
                     "-vframes", "1", str(frame)],
                    check=True, capture_output=True,
                )
                center = _detect_subject_center_x(frame, query) if frame.exists() else None
            except Exception:
                center = None
            finally:
                frame.unlink(missing_ok=True)
            if center is not None:
                x = int(max(0, min(scaled_w - w, round(center * scaled_w - w / 2))))
                vf = f"scale={scaled_w}:{h},crop={w}:{h}:{x}:0"
                print(f"  subject@{center:.2f} -> crop x={x}/{scaled_w - w}", flush=True)
    cmd = [
        "ffmpeg",
        "-y",
        "-i",
        str(src),
        "-map",
        "0:v:0",  # video only — ignore timecode/data streams (common in ProRes .mov)
        "-vf",
        vf,
        "-an",
        "-c:v",
        "libx264",
        "-preset",
        "fast",
        "-crf",
        "20",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        str(dst),
    ]
    print(f"  crop -> {dst.name}", flush=True)
    subprocess.run(cmd, check=True, capture_output=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("query", help="search query in English")
    ap.add_argument("--out", required=True, help="output directory")
    ap.add_argument(
        "--source",
        choices=["pexels", "pixabay", "both", "envato"],
        default="both",
        help="envato uses the browser session from envato-mcp; sign in once first",
    )
    ap.add_argument("--count", type=int, default=3)
    ap.add_argument("--crop", action="store_true", help="also produce 1080x1920 vertical mp4")
    args = ap.parse_args()

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    hits: list[dict[str, Any]] = []
    if args.source == "envato":
        # Try Envato; on ANY failure (no clip, timeout, or a browser/daemon
        # exception) fall back to the free Pexels/Pixabay APIs so the short still
        # completes. The whole Envato attempt is guarded so browser flakiness
        # (e.g. "daemon already running") never aborts the query.
        produced: list = []
        try:
            chosen = envato_search_and_download(args.query, out_dir, count=args.count)
            for h in chosen:
                if args.crop and h.get("raw_file"):
                    raw_path = out_dir / h["raw_file"]
                    v_name = f"v_{h['source']}_{h['id'][:8]}.mp4"
                    v_path = out_dir / v_name
                    if not v_path.exists():
                        try:
                            crop_vertical(raw_path, v_path, query=args.query)
                        except subprocess.CalledProcessError as ex:
                            v_path.unlink(missing_ok=True)
                            print(f"  [warn] crop failed for {h['id'][:8]}, skipping clip: {ex}",
                                  file=sys.stderr, flush=True)
                            continue
                    h["vertical_file"] = v_name
            produced = list(out_dir.glob("v_*.mp4")) if args.crop else [h for h in chosen if h.get("raw_file")]
        except Exception as ex:  # noqa: BLE001
            print(f"  [warn] envato error for {args.query!r}: {ex}", file=sys.stderr, flush=True)
            chosen = []
        if chosen and produced:
            meta_path = out_dir / "_meta.json"
            existing = json.loads(meta_path.read_text()) if meta_path.exists() else {}
            existing[args.query] = chosen
            meta_path.write_text(json.dumps(existing, indent=2, ensure_ascii=False))
            print(f"saved {meta_path}")
            return 0
        print(f"[fallback] envato gave no usable clip for {args.query!r} — trying Pexels/Pixabay",
              file=sys.stderr, flush=True)
        args.source = "both"
        # fall through to the pexels/pixabay block

    if args.source in ("pexels", "both"):
        hits += pexels_search(args.query)
    if args.source in ("pixabay", "both"):
        hits += pixabay_search(args.query)

    if not hits:
        print(f"no results for {args.query!r}", file=sys.stderr)
        return 1

    print(f"found {len(hits)} candidates for {args.query!r}, picking top {args.count}")
    chosen = hits[: args.count]

    for i, h in enumerate(chosen):
        raw_name = f"raw_{i:02d}_{h['source']}_{h['id']}.mp4"
        raw_path = out_dir / raw_name
        if not raw_path.exists():
            download(h["url"], raw_path)
        h["raw_file"] = raw_name
        if args.crop:
            v_name = f"v_{i:02d}_{h['source']}_{h['id']}.mp4"
            v_path = out_dir / v_name
            if not v_path.exists():
                crop_vertical(raw_path, v_path, query=args.query)
            h["vertical_file"] = v_name

    meta_path = out_dir / "_meta.json"
    existing: dict[str, Any] = {}
    if meta_path.exists():
        existing = json.loads(meta_path.read_text())
    existing[args.query] = chosen
    meta_path.write_text(json.dumps(existing, indent=2, ensure_ascii=False))
    print(f"saved {meta_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
