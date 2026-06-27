"""Generate HeyGen Photo Avatar candidates: same user face, SF tech engineer
casual fashion, dark room with gaming PC / RGB monitor setup in the background.
Medium close-up framing for HeyGen avatar quality.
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
    "(5) neat short black hair, side-parted or modern textured. "
    "Setting: dark moody bedroom-office at night, behind him a custom gaming "
    "PC setup softly out of focus — RGB LED lighting (subtle teal, magenta, "
    "and blue glow), dual ultrawide monitors with code on screen, a "
    "mechanical keyboard, headphones hanging visible, soft bokeh of LED "
    "strips along the desk edge. Atmosphere: late-night San Francisco "
    "software-engineer apartment vibe, cinematic moody lighting on the "
    "subject's face from a soft cool key light plus warm RGB rim light from "
    "behind. Medium close-up framing: head and upper chest dominate the frame. "
    "Direct relaxed gaze at the camera, slight confident smile. "
    "Sharp focus on face, professional photography, HeyGen photo-avatar quality. "
    "No logos, no text, no watermarks."
)

VARIANTS = [
    (
        "E01_black_hoodie_casual_hacker",
        "Wearing a black premium zip-up hoodie over a plain dark gray t-shirt. "
        "Slightly tousled modern hair. Casual confident hacker-aesthetic look, "
        "relaxed slight smile.",
    ),
    (
        "E02_gray_henley_minimalist",
        "Wearing a charcoal gray long-sleeve henley shirt, top button undone, "
        "an analog dive watch visible on his wrist. Minimalist SF founder vibe, "
        "calm confident expression, faint smile.",
    ),
    (
        "E03_vintage_tee_denim_jacket",
        "Wearing a faded vintage band-style black t-shirt under an unzipped "
        "indigo denim jacket. Modern textured hair. Cool relaxed creative-engineer "
        "look, slight playful smile.",
    ),
    (
        "E04_techwear_black_jacket",
        "Wearing modern techwear: a sleek matte black bomber jacket with subtle "
        "ribbed collar over a charcoal t-shirt. Sharp confident expression, "
        "intentional cinematic vibe.",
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
