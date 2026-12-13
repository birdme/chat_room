"""Generate PWA icon set from the same geometry as web/public/favicon.svg.

Outputs (web/public/icons):
  pwa-192.png            192x192, purpose=any
  pwa-512.png            512x512, purpose=any
  pwa-maskable-512.png   512x512, purpose=maskable (full-bleed, 60% safe zone)
  apple-touch-icon.png   180x180, opaque (iOS ignores transparency)

Run: python tools/gen_pwa_icons.py
"""

from pathlib import Path

from PIL import Image, ImageDraw

BRAND = (59, 130, 246)  # #3b82f6, same as favicon.svg
WHITE = (255, 255, 255)
OUT_DIR = Path(__file__).resolve().parent.parent / "web" / "public" / "icons"
SUPERSAMPLE = 4

# favicon.svg viewBox is 64x64; these are the exact source coordinates.
VIEWBOX = 64.0
BODY = (14.0, 14.0, 50.0, 42.0)  # rounded rect
BODY_RADIUS = 6.0
TAIL = [(30.0, 42.0), (20.0, 50.0), (20.0, 42.0)]
DOT_CENTERS = [(24.0, 28.0), (32.0, 28.0), (40.0, 28.0)]
DOT_RADIUS = 3.0


def _draw_logo(draw: ImageDraw.ImageDraw, scale: float, ox: float, oy: float) -> None:
    """Draw the speech-bubble mark; coordinates are viewBox units * scale."""

    def pt(x: float, y: float) -> tuple[float, float]:
        return (ox + x * scale, oy + y * scale)

    draw.rounded_rectangle(
        [pt(BODY[0], BODY[1]), pt(BODY[2], BODY[3])],
        radius=BODY_RADIUS * scale,
        fill=WHITE,
    )
    draw.polygon([pt(x, y) for x, y in TAIL], fill=WHITE)
    for cx, cy in DOT_CENTERS:
        draw.ellipse(
            [pt(cx - DOT_RADIUS, cy - DOT_RADIUS), pt(cx + DOT_RADIUS, cy + DOT_RADIUS)],
            fill=BRAND,
        )


def build(size: int, *, maskable: bool, opaque: bool = False) -> Image.Image:
    canvas = size * SUPERSAMPLE
    img = Image.new("RGBA", (canvas, canvas), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    if maskable:
        # Full-bleed background: the OS applies its own mask.
        draw.rectangle([0, 0, canvas, canvas], fill=BRAND)
        logo_scale = canvas * 0.56 / (VIEWBOX - 4)
    else:
        radius = canvas * 0.22 if not opaque else 0
        if opaque:
            draw.rectangle([0, 0, canvas, canvas], fill=BRAND)
        else:
            draw.rounded_rectangle([0, 0, canvas, canvas], radius=radius, fill=BRAND)
        logo_scale = canvas * 0.76 / VIEWBOX

    # Center the visual mass (bubble + tail spans y=14..50 in the viewBox).
    logo_w = (BODY[2] - BODY[0]) * logo_scale
    logo_h = (TAIL[1][1] - BODY[1]) * logo_scale
    ox = (canvas - logo_w) / 2 - BODY[0] * logo_scale
    oy = (canvas - logo_h) / 2 - BODY[1] * logo_scale
    _draw_logo(draw, logo_scale, ox, oy)

    return img.resize((size, size), Image.LANCZOS)


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    targets = [
        ("pwa-192.png", 192, dict(maskable=False)),
        ("pwa-512.png", 512, dict(maskable=False)),
        ("pwa-maskable-512.png", 512, dict(maskable=True)),
        ("apple-touch-icon.png", 180, dict(maskable=False, opaque=True)),
    ]
    for name, size, kwargs in targets:
        img = build(size, **kwargs)
        path = OUT_DIR / name
        img.save(path, "PNG", optimize=True)
        print(f"{name}: {size}x{size}, {path.stat().st_size} bytes")


if __name__ == "__main__":
    main()
