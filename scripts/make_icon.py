#!/usr/bin/env python3
"""Generate DOVIA icon assets from logo-dovia.png.

Outputs:
- packaging/dovia.ico        multi-resolution Windows icon (exe + installer)
- dovia/frontend/favicon.png resized PNG favicon for the dashboard
"""
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
LOGO = ROOT / "logo-dovia.png"
ICO_OUT = ROOT / "packaging" / "dovia.ico"
FAVICON_OUT = ROOT / "dovia" / "frontend" / "favicon.png"
ICO_SIZES = [16, 24, 32, 48, 64, 128, 256]
FAVICON_SIZE = 128


def to_square_rgba(img: Image.Image) -> Image.Image:
    """Fit a non-square image onto a transparent square canvas."""
    img = img.convert("RGBA")
    side = max(img.size)
    canvas = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    canvas.paste(img, ((side - img.width) // 2, (side - img.height) // 2))
    return canvas


def main() -> None:
    if not LOGO.is_file():
        raise SystemExit(f"Logo tidak ditemukan: {LOGO}")
    img = to_square_rgba(Image.open(LOGO))

    ICO_OUT.parent.mkdir(parents=True, exist_ok=True)
    img.save(ICO_OUT, format="ICO", sizes=[(s, s) for s in ICO_SIZES])

    FAVICON_OUT.parent.mkdir(parents=True, exist_ok=True)
    img.resize((FAVICON_SIZE, FAVICON_SIZE), Image.LANCZOS).save(
        FAVICON_OUT, format="PNG", optimize=True
    )

    print(f"OK ico     : {ICO_OUT.relative_to(ROOT)} ({ICO_OUT.stat().st_size} bytes)")
    print(f"OK favicon : {FAVICON_OUT.relative_to(ROOT)} ({FAVICON_OUT.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
