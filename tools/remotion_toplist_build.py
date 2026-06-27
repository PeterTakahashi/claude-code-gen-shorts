#!/usr/bin/env python
"""Build narration + SFX assets for a Remotion `toplist` composition.

Takes a YAML like remotion/data/fastest_animals.yaml, generates:
  - per-segment Aivis TTS mp3 under remotion/public/audio/<id>/narr_NN.mp3
  - per-segment ElevenLabs SFX mp3 under remotion/public/audio/<id>/sfx_NN.mp3
  - one scene-change whoosh under remotion/public/audio/<id>/whoosh.mp3
  - a derived JSON at remotion/public/data/<id>.json that the React composition
    imports verbatim (with actual durations probed via ffprobe).

Usage:
  .venv/bin/python tools/remotion_toplist_build.py remotion/data/fastest_animals.yaml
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
sys.path.insert(0, str(REPO_ROOT))

from src.aivis import AivisClient  # noqa: E402
from src.elevenlabs_sfx import generate_sfx  # noqa: E402
from src.image_generator import generate_image  # noqa: E402
from src.irodori_tts import IrodoriTTSClient  # noqa: E402

sys.path.insert(0, str(REPO_ROOT / "tools"))
from heygen_lipsync import lipsync as heygen_lipsync  # noqa: E402

import requests  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402


WIKI_UA = "webtoon-gen/0.1 (https://github.com/PeterTakahashi/webtoon-gen)"


def fetch_wiki_photo(title: str, dest: Path, lang: str = "en") -> Path:
    """Fetch the lead photo of a Wikipedia article and save raw to dest."""
    if dest.exists():
        return dest
    safe_title = title.replace(" ", "_")
    url = f"https://{lang}.wikipedia.org/api/rest_v1/page/summary/{safe_title}"
    r = requests.get(url, headers={"User-Agent": WIKI_UA}, timeout=30)
    r.raise_for_status()
    data = r.json()
    img_url = (data.get("originalimage") or data.get("thumbnail") or {}).get("source")
    if not img_url:
        raise RuntimeError(f"no image on Wikipedia for {title!r} ({lang})")
    img_r = requests.get(img_url, headers={"User-Agent": WIKI_UA}, timeout=60)
    img_r.raise_for_status()
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(img_r.content)
    return dest


def _circle_crop(src: Path, dst: Path, size: int = 1024) -> None:
    """Resize to square `size`, apply a soft circular alpha mask, save as PNG."""
    img = Image.open(src).convert("RGBA")
    w, h = img.size
    # center-crop to square
    s = min(w, h)
    img = img.crop(((w - s) // 2, (h - s) // 2, (w + s) // 2, (h + s) // 2))
    img = img.resize((size, size), Image.LANCZOS)

    mask = Image.new("L", (size, size), 0)
    draw = ImageDraw.Draw(mask)
    draw.ellipse((0, 0, size - 1, size - 1), fill=255)
    img.putalpha(mask)

    dst.parent.mkdir(parents=True, exist_ok=True)
    img.save(dst, "PNG")


def gen_portrait(prompt: str, out_png: Path, force: bool = False) -> Path:
    if out_png.exists() and not force:
        return out_png
    raw = out_png.with_name(out_png.stem + "_raw.png")
    generate_image(prompt, raw)
    _circle_crop(raw, out_png)
    return out_png


def wiki_portrait(title: str, out_png: Path, lang: str = "en", force: bool = False) -> Path:
    """Fetch Wikipedia lead photo and circle-crop to out_png."""
    if out_png.exists() and not force:
        return out_png
    raw = out_png.with_suffix(".raw")
    fetch_wiki_photo(title, raw, lang=lang)
    _circle_crop(raw, out_png)
    raw.unlink(missing_ok=True)
    return out_png


def make_portrait(spec: dict, out_png: Path, force: bool = False) -> Path:
    """spec: {wiki: ..., wiki_lang: ...} or {image_prompt: ...} or {url: ...}.
    Returns the path; tries wiki first, falls back to image_prompt."""
    if spec.get("wiki"):
        try:
            return wiki_portrait(spec["wiki"], out_png, spec.get("wiki_lang", "en"), force)
        except Exception as ex:  # noqa: BLE001
            print(f"  [warn] wiki fetch failed for {spec['wiki']!r}: {ex}", flush=True)
    if spec.get("url"):
        if out_png.exists() and not force:
            return out_png
        raw = out_png.with_suffix(".raw")
        r = requests.get(spec["url"], headers={"User-Agent": WIKI_UA}, timeout=60)
        r.raise_for_status()
        raw.write_bytes(r.content)
        _circle_crop(raw, out_png)
        raw.unlink(missing_ok=True)
        return out_png
    if spec.get("image_prompt"):
        return gen_portrait(spec["image_prompt"], out_png, force)
    raise RuntimeError("portrait spec needs one of: wiki, url, image_prompt")


def probe_duration(path: Path) -> float:
    out = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=nw=1:nk=1",
            str(path),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    return float(out.stdout.strip())


# Energetic delivery caption for the opening hook (Irodori VoiceDesign). The
# ref_wav still pins timbre, so this only steers DELIVERY — high tension for the
# critical first 3 seconds. Falls back gracefully for Aivis (caption ignored).
HOOK_CAPTION = (
    "とても明るくテンション高めに、ワクワクと勢いを込めて、力強くグイグイ語る男性の声。"
)


class VoiceSynth:
    """Narration backend abstraction: Irodori (VoiceDesign, caption-driven) when
    the spec sets ``voice.engine: irodori``, otherwise Aivis (preset style id).

    ``say()`` accepts a per-segment ``speed`` and ``caption`` so the opening hook
    can be delivered faster + higher-energy than the body.
    """

    def __init__(self, spec: dict):
        self.voice = spec.get("voice") or {}
        self.engine = str(self.voice.get("engine", "aivis"))
        self.base_speed = float(spec.get("voice_speed", 1.4))
        self.style_id = int(spec.get("voice_style_id", 1310138977))
        if self.engine == "irodori":
            ep = self.voice.get("endpoint")
            self.iro = IrodoriTTSClient(endpoint=ep) if ep else IrodoriTTSClient()
            self.caption = self.voice.get("caption")
            self.ref_wav = self.voice.get("ref_wav")
            self.gap = float(self.voice.get("segment_gap_sec", 0.0) or 0.0)
        else:
            self.aivis = AivisClient()

    def say(
        self,
        text: str,
        out: Path,
        *,
        speed: float | None = None,
        caption: str | None = None,
        force: bool = False,
    ) -> float:
        if out.exists() and not force:
            return probe_duration(out)
        out.parent.mkdir(parents=True, exist_ok=True)
        sp = self.base_speed if speed is None else speed
        if self.engine == "irodori":
            self.iro.synthesize(
                text,
                out,
                caption=caption or self.caption,
                speed=sp,
                ref_wav=self.ref_wav,
                gap_sec=self.gap,
            )
        else:
            self.aivis.synthesize(text, self.style_id, out, speed=sp)
        return probe_duration(out)

    def close(self) -> None:
        if self.engine != "irodori":
            self.aivis.close()


def gen_sfx(prompt: str, out: Path, duration: float, force: bool = False) -> float:
    if out.exists() and not force:
        return probe_duration(out)
    generate_sfx(prompt, out, duration_seconds=duration)
    return probe_duration(out)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("yaml_path", type=Path)
    ap.add_argument("--force", action="store_true", help="regen all audio")
    ap.add_argument("--no-sfx", action="store_true", help="skip ElevenLabs SFX")
    args = ap.parse_args()

    spec = yaml.safe_load(args.yaml_path.read_text())
    sid = spec["id"]
    style_id = int(spec.get("voice_style_id", 1310138977))
    speed = float(spec.get("voice_speed", 1.4))
    # Hook delivery: faster + higher-energy for the critical first ~3 seconds.
    hook_speed = float(spec.get("hook", {}).get("speed", round(speed * 1.18, 3))) if spec.get("hook") else speed

    pub_audio = REPO_ROOT / "remotion" / "public" / "audio" / sid
    pub_data = REPO_ROOT / "remotion" / "public" / "data"
    pub_audio.mkdir(parents=True, exist_ok=True)
    pub_data.mkdir(parents=True, exist_ok=True)

    voice = VoiceSynth(spec)

    segments: list[dict] = []

    # HeyGen opener — optional, runs before title
    hg = spec.get("heygen")
    if hg and hg.get("avatar_id") and hg.get("opener_text"):
        opener_mp4 = REPO_ROOT / "remotion" / "public" / "video" / sid / "heygen_opener.mp4"
        opener_mp4.parent.mkdir(parents=True, exist_ok=True)
        if not opener_mp4.exists() or args.force:
            opener_mp3 = pub_audio / "narr_heygen_opener.mp3"
            voice.say(hg["opener_text"], opener_mp3, speed=hook_speed,
                      caption=HOOK_CAPTION if voice.engine == "irodori" else None,
                      force=args.force)
            heygen_lipsync(hg["avatar_id"], opener_mp3, opener_mp4)
        dur = probe_duration(opener_mp4)
        segments.append({
            "kind": "heygen_opener",
            "narration": hg["opener_text"],
            "clip": f"video/{sid}/heygen_opener.mp4",
            "duration_sec": dur,
            "narration_duration": dur,
            "title_text": spec.get("title", {}).get("text", ""),
        })

    # Hook (stock + Aivis pre-segment, shown before HeyGen opener for retention)
    hook = spec.get("hook")
    if hook:
        hook_narr = pub_audio / "narr_hook.mp3"
        dur = voice.say(hook["narration"], hook_narr, speed=hook_speed,
                        caption=HOOK_CAPTION if voice.engine == "irodori" else None,
                        force=args.force)
        seg = {
            "kind": "hook",
            "narration": hook["narration"],
            "narration_file": f"audio/{sid}/{hook_narr.name}",
            "narration_duration": dur,
            "duration_sec": max(dur + 0.2, float(hook.get("duration_sec", dur + 0.2))),
            "title_text": spec.get("title", {}).get("text", ""),
            "clips": hook.get("clips", []),
        }
        # Insert hook before HeyGen opener if both exist; else just append
        hg_idx = next((i for i, s in enumerate(segments) if s.get("kind") == "heygen_opener"), None)
        if hg_idx is not None:
            segments.insert(hg_idx, seg)
        else:
            segments.append(seg)

    # Title (skipped when HeyGen opener already shows the title text)
    has_heygen_opener = any(s.get("kind") == "heygen_opener" for s in segments)
    title = spec["title"]
    if not has_heygen_opener:
        narr = pub_audio / "narr_00_title.mp3"
        dur = voice.say(title["narration"], narr, force=args.force)
        seg = {
            "kind": "title",
            "narration": title["narration"],
            "narration_file": f"audio/{sid}/{narr.name}",
            "narration_duration": dur,
            "duration_sec": max(dur + 0.5, float(title.get("duration_sec", 3.0))),
            "title_text": title["text"],
            "subtitle_text": title.get("subtitle", ""),
            "clip": title["clip"],
        }
        segments.append(seg)

    # Entries
    for i, e in enumerate(spec["entries"], start=1):
        narr = pub_audio / f"narr_{i:02d}_rank{e['rank']}.mp3"
        dur = voice.say(e["narration"], narr, force=args.force)
        seg = {
            "kind": "rank",
            "rank": e["rank"],
            "ja_name": e["ja_name"],
            "en_name": e.get("en_name", ""),
            "caption": e["caption"],
            "narration": e["narration"],
            "narration_file": f"audio/{sid}/{narr.name}",
            "narration_duration": dur,
            "duration_sec": max(dur + 0.7, float(e.get("duration_sec", 5.5))),
            "clip": e["clip"],
            "clip_offset_sec": float(e.get("clip_offset_sec", 0.0)),
        }
        if e.get("clips"):
            seg["clips"] = e["clips"]
        if "speed_kmh" in e:
            seg["speed_kmh"] = e["speed_kmh"]
        if "value" in e:
            seg["value"] = e["value"]
            seg["value_unit"] = e.get("value_unit", "")
        if not args.no_sfx and e.get("sfx_prompt"):
            sfx = pub_audio / f"sfx_{i:02d}_rank{e['rank']}.mp3"
            sfx_dur_request = min(seg["duration_sec"] - 0.5, 6.0)
            try:
                sfx_dur = gen_sfx(e["sfx_prompt"], sfx, sfx_dur_request, args.force)
                seg["sfx_file"] = f"audio/{sid}/{sfx.name}"
                seg["sfx_duration"] = sfx_dur
                seg["sfx_prompt"] = e["sfx_prompt"]
            except Exception as ex:  # noqa: BLE001
                print(f"  [warn] SFX skipped for rank {e['rank']}: {ex}", flush=True)
        # Portraits: support {wiki|image_prompt|url} for main + extra_photos[] cycling
        img_dir = REPO_ROOT / "remotion" / "public" / "images" / sid
        portrait_specs: list[dict] = []
        main_spec = {
            k: e[k]
            for k in ("wiki", "wiki_lang", "url", "image_prompt")
            if k in e
        }
        if main_spec:
            portrait_specs.append(main_spec)
        for x in e.get("extra_photos", []) or []:
            portrait_specs.append(x)
        portrait_files: list[str] = []
        for k, pspec in enumerate(portrait_specs):
            img_path = img_dir / f"portrait_{i:02d}_rank{e['rank']}_{k}.png"
            try:
                make_portrait(pspec, img_path, args.force)
                portrait_files.append(f"images/{sid}/{img_path.name}")
            except Exception as ex:  # noqa: BLE001
                print(f"  [warn] portrait[{k}] for rank {e['rank']}: {ex}", flush=True)
        if portrait_files:
            seg["portrait_file"] = portrait_files[0]
            if len(portrait_files) > 1:
                seg["portrait_files"] = portrait_files
        segments.append(seg)

    # Outro is fully optional now; skip if not in spec
    if not spec.get("outro"):
        outro = None
    else:
        outro = spec["outro"]
    if outro is None:
        # write JSON without outro
        out_json = pub_data / f"{sid}.json"
        payload = {
            "id": sid,
            "fps": 30,
            "width": 1080,
            "height": 1920,
            "segments": segments,
            "scene_change_sfx": (f"audio/{sid}/whoosh.mp3"
                                 if not args.no_sfx and spec.get("scene_change_sfx") else None),
            "total_duration_sec": sum(s["duration_sec"] for s in segments),
        }
        # Scene-change whoosh
        if not args.no_sfx and spec.get("scene_change_sfx"):
            whoosh_path = pub_audio / "whoosh.mp3"
            try:
                gen_sfx(spec["scene_change_sfx"], whoosh_path, 1.0, args.force)
            except Exception as ex:  # noqa: BLE001
                print(f"  [warn] scene-change SFX skipped: {ex}", flush=True)
                payload["scene_change_sfx"] = None
        out_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2))
        print(f"wrote {out_json} (total {payload['total_duration_sec']:.2f}s, {len(segments)} segments)")
        voice.close()
        return 0
    seg = {
        "kind": "outro",
        "ja_main": outro["ja_main"],
        "ja_sub": outro.get("ja_sub", ""),
        "caption": outro.get("caption", ""),
        "duration_sec": float(outro.get("duration_sec", 2.2)),
    }
    if outro.get("narration"):
        narr = pub_audio / "narr_99_outro.mp3"
        dur = voice.say(outro["narration"], narr, force=args.force)
        seg["narration"] = outro["narration"]
        seg["narration_file"] = f"audio/{sid}/{narr.name}"
        seg["narration_duration"] = dur
        seg["duration_sec"] = max(dur + 0.3, seg["duration_sec"])
    # default clip = the rank-1 (last-added) entry's clip if not specified
    if outro.get("clip"):
        seg["clip"] = outro["clip"]
        seg["clip_offset_sec"] = float(outro.get("clip_offset_sec", 0.0))
    else:
        # find last rank seg (entries are appended in spec order; rank 1 is last)
        for rseg in reversed(segments):
            if rseg.get("kind") == "rank" and rseg.get("clip"):
                seg["clip"] = rseg["clip"]
                seg["clip_offset_sec"] = float(rseg.get("clip_offset_sec", 0.0)) + 2.0
                break
    if not args.no_sfx:
        sfx_prompt = outro.get("sfx_prompt") or "short cinematic finale ding, success chime, brief"
        sfx = pub_audio / "sfx_99_outro.mp3"
        try:
            gen_sfx(sfx_prompt, sfx, min(seg["duration_sec"], 2.5), args.force)
            seg["sfx_file"] = f"audio/{sid}/{sfx.name}"
        except Exception as ex:  # noqa: BLE001
            print(f"  [warn] outro SFX skipped: {ex}", flush=True)
    segments.append(seg)

    # Scene-change whoosh
    whoosh_path = pub_audio / "whoosh.mp3"
    whoosh_rel: str | None = None
    if not args.no_sfx and spec.get("scene_change_sfx"):
        try:
            gen_sfx(spec["scene_change_sfx"], whoosh_path, 1.0, args.force)
            whoosh_rel = f"audio/{sid}/{whoosh_path.name}"
        except Exception as ex:  # noqa: BLE001
            print(f"  [warn] scene-change SFX skipped: {ex}", flush=True)

    out_json = pub_data / f"{sid}.json"
    payload = {
        "id": sid,
        "fps": 30,
        "width": 1080,
        "height": 1920,
        "segments": segments,
        "scene_change_sfx": whoosh_rel,
        "bgm": spec.get("bgm"),
        "bgm_volume": spec.get("bgm_volume", 0.12),
        "total_duration_sec": sum(s["duration_sec"] for s in segments),
    }
    out_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2))

    print(f"wrote {out_json} (total {payload['total_duration_sec']:.2f}s, {len(segments)} segments)")
    voice.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
