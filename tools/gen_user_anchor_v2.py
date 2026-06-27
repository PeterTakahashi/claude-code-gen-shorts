"""Generate HeyGen avatar candidates from the user's NEW reference photo
(IMG_0046.jpeg), with modifications: sharper face contour, slightly more
refined / handsome features. 4 variants across lecturer + engineer styles.
"""
from __future__ import annotations

import sys
from pathlib import Path

from dotenv import load_dotenv
from PIL import Image, ExifTags

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

load_dotenv()

from src.image_generator import generate_image  # noqa: E402

REF_SRC = Path(
    "/Users/apple/.claude/uploads/d73e30cf-995f-4948-9641-63f1817bb964/07e5022e-IMG_0046.jpeg"
)
OUT_DIR = REPO_ROOT / "remotion" / "anchor_drafts"
OUT_DIR.mkdir(parents=True, exist_ok=True)
REF = OUT_DIR / "_user_reference_v2_upright.jpg"


def _exif_rotated(src: Path, dst: Path) -> Path:
    img = Image.open(src)
    try:
        exif = img._getexif() or {}
        orient_key = next(
            (k for k, v in ExifTags.TAGS.items() if v == "Orientation"), None
        )
        o = exif.get(orient_key) if orient_key else None
        if o == 3:
            img = img.rotate(180, expand=True)
        elif o == 6:
            img = img.rotate(270, expand=True)
        elif o == 8:
            img = img.rotate(90, expand=True)
    except Exception:
        pass
    img.convert("RGB").save(dst, "JPEG", quality=92)
    return dst


COMMON = (
    "A 1:1 square photorealistic medium close-up portrait based on the reference "
    "photo. Same Japanese man, early 30s, similar identity to the reference. "
    "Modifications: "
    "(1) sharper more defined face contour — more chiseled jawline, more "
    "pronounced cheekbones, slightly tighter cheek lines giving a fit "
    "athletic facial structure; "
    "(2) slightly more refined and handsome features — clean smooth skin, "
    "well-groomed eyebrows, subtle clean look; "
    "(3) keep his natural eye shape and hair texture; "
    "(4) neat freshly-styled short black hair, suitable to the outfit context. "
    "Head and upper chest dominate the frame. Direct relaxed gaze at the "
    "camera. Sharp focus on face, professional photography, HeyGen "
    "photo-avatar quality. No logos, no text, no watermarks."
)

VARIANTS = [
    (
        "v2_N01_navy_suit_studio",
        "Wearing a navy business suit with crisp white shirt and a deep red silk "
        "tie. Plain neutral light gray studio background. Confident friendly "
        "slight smile, warm trustworthy expression, broadcast news anchor look.",
    ),
    (
        "v2_N02_charcoal_studio_serious",
        "Wearing a charcoal gray business suit with white shirt and a navy blue "
        "tie. Plain neutral studio background. Calm serious confident expression, "
        "professional authoritative news-anchor energy.",
    ),
    (
        "v2_L05_lecturer_podium",
        "Setting: standing behind a wooden university lecture podium, front edge "
        "of the podium visible in the lower frame, soft warm lecture-hall "
        "background slightly out of focus. Wearing a navy business suit with "
        "white shirt and a red tie. Engaged friendly teaching expression as if "
        "addressing students.",
    ),
    (
        "v2_E05_sf_engineer_dark_room",
        "Setting: dark moody bedroom-office at night with a gaming PC setup "
        "softly out of focus — RGB LED lighting (subtle teal and magenta glow), "
        "dual monitors with code, mechanical keyboard visible. Wearing a black "
        "premium zip-up hoodie over a dark gray t-shirt. Cool cinematic lighting, "
        "relaxed confident slight smile.",
    ),
]


def main() -> int:
    if not REF.exists():
        _exif_rotated(REF_SRC, REF)
        print(f"  wrote upright reference: {REF.name}", flush=True)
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
