"""Generate HeyGen Photo Avatar candidates: same user face, but standing at a
university lecture podium / lectern giving a class, broadcast-anchor style suit.
Medium close-up framing so face stays clear (HeyGen avatar requirement).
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
REF = OUT_DIR / "_user_reference_upright.jpg"

COMMON = (
    "A 1:1 square photorealistic medium close-up portrait based on the reference "
    "photo. Same Japanese man, early 30s, similar identity to the reference. "
    "Apply consistent feature edits: "
    "(1) perfectly bilaterally symmetric face, both sides identical; "
    "(2) stronger angular jawline, prominent chin, fit athletic look; "
    "(3) single-fold eyelids (monolid style); "
    "(4) slightly more refined handsome features, clear smooth skin, "
    "professional grooming; "
    "(5) neat short black hair, side-parted. "
    "Setting: standing behind a wooden university lecture podium / lectern, "
    "front edge of the podium visible in the lower frame, soft warm "
    "lecture-hall background slightly out of focus (wooden walls, blurred "
    "rows of seats, soft daylight). Medium close-up framing: head and upper "
    "chest occupy most of the frame, podium edge at the bottom. "
    "Engaged teaching expression, looking directly at the camera as if "
    "addressing students. Soft natural key lighting, professional photography, "
    "sharp focus on face, HeyGen photo-avatar quality. No logos, no text, "
    "no watermarks."
)

VARIANTS = [
    (
        "L01_navy_suit_friendly_teacher",
        "Wearing a navy business suit with white shirt and a deep red silk tie. "
        "Warm friendly teaching expression, slight inviting smile, as if "
        "explaining a concept to engaged students.",
    ),
    (
        "L02_charcoal_serious_professor",
        "Wearing a charcoal gray business suit with white shirt and a navy "
        "blue tie. Serious confident professorial expression, calm authoritative "
        "presence, slight thoughtful nod.",
    ),
    (
        "L03_open_collar_modern_lecturer",
        "Wearing an open-collar navy business suit jacket over a crisp white "
        "shirt, no tie, looking relaxed and modern. Casual confident expression, "
        "warm engaging slight smile, light gesture with one hand toward the camera.",
    ),
    (
        "L04_beige_jacket_approachable",
        "Wearing a light beige business jacket over a white shirt and navy "
        "tie. Approachable warm expression, gentle confident slight smile, "
        "as if welcoming students to today's lecture.",
    ),
]


def main() -> int:
    if not REF.exists():
        print(f"reference missing: {REF}", file=sys.stderr)
        return 1
    for slug, addition in VARIANTS:
        out = OUT_DIR / f"anchor_{slug}.png"
        if out.exists():
            print(f"  skip (exists): {out.name}")
            continue
        prompt = COMMON + " " + addition
        print(f"  generating: {out.name}", flush=True)
        try:
            generate_image(prompt, out, reference_images=[REF])
        except Exception as ex:  # noqa: BLE001
            print(f"    [fail] {ex}")
    print(f"\ndone → {OUT_DIR}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
