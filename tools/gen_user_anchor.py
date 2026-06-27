"""Generate HeyGen Photo Avatar candidate images based on the user's reference
photo, with requested feature modifications (symmetric face, stronger jaw,
single-fold eyelids, slightly more handsome, business suit).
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
    "/Users/apple/.claude/uploads/d73e30cf-995f-4948-9641-63f1817bb964/4397fe98-IMG_4611.jpeg"
)
OUT_DIR = REPO_ROOT / "remotion" / "anchor_drafts"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def _exif_rotated(src: Path, dst: Path) -> Path:
    """Apply EXIF orientation transform so the saved image is upright."""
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
    "A 1:1 square photorealistic studio portrait based on the reference photo. "
    "Use the reference person as the base subject — same Japanese man, early 30s, "
    "similar face shape and identity. Apply the following modifications carefully: "
    "(1) the face MUST be perfectly bilaterally symmetric, both sides identical "
    "in size and shape; "
    "(2) stronger more defined angular jaw, prominent jawline, sharper chin, "
    "subtly hollow cheeks giving a fit athletic look; "
    "(3) single-fold eyelids — monolid style, with sharp outer corners and "
    "less visible upper-lid creases; "
    "(4) slightly more refined handsome features, smooth clear skin, "
    "professional grooming; "
    "(5) neat short black hair, side-parted, freshly styled. "
    "Wearing a sharp business suit, professional broadcast news anchor look, "
    "front-facing, shoulders visible. Soft studio key lighting, plain neutral "
    "background. Sharp focus on face, high quality professional photography. "
    "HeyGen photo avatar quality: clean, well-lit, single subject, no logos, "
    "no text, no watermarks."
)

VARIANTS = [
    (
        "u01_navy_red_friendly",
        "Wearing a navy business suit with crisp white shirt and a deep red silk "
        "tie. Confident friendly slight smile, warm trustworthy expression.",
    ),
    (
        "u02_charcoal_blue_serious",
        "Wearing a charcoal gray business suit with crisp white shirt and a "
        "navy blue tie. Serious confident professional expression, calm "
        "authoritative news-anchor energy.",
    ),
    (
        "u03_navy_burgundy_intellectual",
        "Wearing a navy business suit with white shirt and a burgundy tie. "
        "Calm thoughtful intellectual expression, slight knowing smile.",
    ),
    (
        "u04_black_silver_authority",
        "Wearing a sharp black business suit with crisp white shirt and a silver "
        "gray tie. Calm composed authoritative expression, news-anchor posture.",
    ),
]


def main() -> int:
    ref = OUT_DIR / "_user_reference_upright.jpg"
    if not ref.exists():
        _exif_rotated(REF_SRC, ref)
        print(f"  wrote upright reference: {ref.name}", flush=True)
    for slug, addition in VARIANTS:
        out = OUT_DIR / f"anchor_{slug}.png"
        if out.exists():
            print(f"  skip (exists): {out.name}")
            continue
        prompt = COMMON + " " + addition
        print(f"  generating: {out.name}", flush=True)
        try:
            generate_image(prompt, out, reference_images=[ref])
        except Exception as ex:  # noqa: BLE001
            print(f"    [fail] {ex}")
    print(f"\ndone → {OUT_DIR}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
