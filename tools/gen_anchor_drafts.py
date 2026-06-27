"""Generate 6 HeyGen Photo Avatar candidate portraits via nanobanana.

Outputs to remotion/anchor_drafts/anchor_NN.png (1024x1024).
The user picks one or two they like, uploads to HeyGen as a Photo Avatar source.
"""
from __future__ import annotations

import sys
from pathlib import Path

from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

load_dotenv()

from src.image_generator import generate_image  # noqa: E402

OUT_DIR = REPO_ROOT / "remotion" / "anchor_drafts"
OUT_DIR.mkdir(parents=True, exist_ok=True)

COMMON = (
    "1:1 square photorealistic studio portrait of a handsome Korean man in his "
    "early 30s, fit athletic build, sharp jawline, neat short black hair, "
    "clear bright eyes, professional broadcast news anchor energy, front-facing, "
    "shoulders visible, sharp focus on face, soft key lighting, high quality "
    "photography, plain neutral background. The image should look like a HeyGen "
    "photo avatar source — clean, well-lit, single subject, no logos or text."
)

VARIANTS = [
    (
        "01_navy_red_friendly",
        "Wearing a navy business suit with white dress shirt and a red silk tie, "
        "friendly confident slight smile, warm trustworthy expression.",
    ),
    (
        "02_charcoal_blue_serious",
        "Wearing a charcoal gray business suit with white dress shirt and a "
        "navy blue tie, serious confident professional expression, slight head tilt, "
        "authoritative news-anchor posture.",
    ),
    (
        "03_navy_notie_warm",
        "Wearing an open-collar navy business suit with crisp white shirt and no tie, "
        "casual confident expression, warm approachable slight smile.",
    ),
    (
        "04_black_silver_authority",
        "Wearing a sharp black business suit with white shirt and a silver gray "
        "tie, calm authoritative expression, clean composed posture.",
    ),
    (
        "05_beige_navy_approachable",
        "Wearing a light beige business suit with white shirt and navy tie, "
        "approachable warm smile, gentle confident expression, soft natural lighting.",
    ),
    (
        "06_navy_glasses_intellectual",
        "Wearing a navy business suit with white shirt and burgundy tie, modern "
        "rectangular black glasses, intellectual thoughtful expression, slight smile.",
    ),
]


def main() -> int:
    for slug, addition in VARIANTS:
        out = OUT_DIR / f"anchor_{slug}.png"
        if out.exists():
            print(f"  skip (exists): {out.name}")
            continue
        prompt = COMMON + " " + addition
        print(f"  generating: {out.name}", flush=True)
        try:
            generate_image(prompt, out)
        except Exception as ex:  # noqa: BLE001
            print(f"    [fail] {ex}")
    print(f"\ndone → {OUT_DIR}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
