#!/usr/bin/env python3
"""Generate EduOS Bloom branding assets — Fluent 2 Solid, zero blur, Pillow-only.
   DESIGN_PLAN.md §3 is the authoritative spec."""

from __future__ import annotations

import argparse
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont


def make_linear_gradient(w: int, h: int, top_rgb: tuple[int, int, int], bot_rgb: tuple[int, int, int]) -> Image.Image:
    base = Image.new("RGB", (w, h))
    draw = ImageDraw.Draw(base)
    for y in range(h):
        t = y / max(1, h - 1)
        r = int(top_rgb[0] * (1.0 - t) + bot_rgb[0] * t)
        g = int(top_rgb[1] * (1.0 - t) + bot_rgb[1] * t)
        b = int(top_rgb[2] * (1.0 - t) + bot_rgb[2] * t)
        draw.line([(0, y), (w, y)], fill=(r, g, b))
    return base.convert("RGBA")


def _load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "/usr/share/fonts/truetype/roboto/unhinted/RobotoTTF/Roboto-Bold.ttf",
        "/usr/share/fonts/truetype/roboto/hinted/Roboto-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ]
    for c in candidates:
        p = Path(c)
        if p.exists():
            try:
                return ImageFont.truetype(str(p), size)
            except Exception:
                pass
    return ImageFont.load_default()


def _draw_bloom_petals(draw: ImageDraw.ImageDraw, cx: int, cy: int, color: tuple, border_color: tuple):
    """Draw 5 petal ellipses rotated ~45° around center (cx, cy).
       Radii 180 → 520, alpha decreases with each layer.
       Solid overlay technique — no blur."""
    radii = [180, 265, 350, 435, 520]
    for i, r in enumerate(radii):
        alpha = max(20, 80 - i * 15)
        fill = (*color[:3], alpha)
        outline = (*border_color[:3], max(30, 60 - i * 8))
        bbox = (cx - r // 2, cy - r, cx + r // 2, cy + r)
        if i % 2 == 1:
            bbox = (cx - r, cy - r // 3, cx + r, cy + r // 3)
        draw.ellipse(bbox, fill=fill, outline=outline, width=1)


def build_bloom_light(out_path: Path) -> None:
    """§3 Bloom Light: gradient #EAF3FB→#F3F3F3, petals #0067C0 alpha layers + border #005BA8."""
    img = make_linear_gradient(1920, 1080, (234, 243, 251), (243, 243, 243))
    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    _draw_bloom_petals(draw, 960, 540, (0, 103, 192), (0, 91, 168))
    img = Image.alpha_composite(img, overlay)
    img.convert("RGB").save(str(out_path), format="PNG", optimize=True)


def build_bloom_dark(out_path: Path) -> None:
    """§3 Bloom Dark: gradient #0F1A24→#202020, petals #4CC2FF dimmed + border #3AAEE8."""
    img = make_linear_gradient(1920, 1080, (15, 26, 36), (32, 32, 32))
    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    _draw_bloom_petals(draw, 960, 540, (76, 194, 255), (58, 174, 232))
    img = Image.alpha_composite(img, overlay)
    img.convert("RGB").save(str(out_path), format="PNG", optimize=True)


def build_start_icon(out_path: Path) -> None:
    """§3 Start icon 4 ô: 4 rounded-rect 22×22, gap 6px, radius 5px,
       placed bottom-left at 48px from edges. 64×64 canvas."""
    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    # 4 tiles in a 2×2 grid, bottom-left aligned at (6, 14)
    tile_size = 22
    gap = 6
    radius = 5
    colors = [
        (56, 189, 248, 255),   # light blue — top-left
        (14, 165, 233, 255),   # medium blue — top-right
        (14, 165, 233, 255),   # medium blue — bottom-left
        (0, 103, 192, 255),    # dark blue — bottom-right
    ]
    # Bottom-left corner: x=48px, y=48px from bottom-right -> origin at (48-44, 48) = (4, 48)
    ox, oy = 4, 44  # top-left of the 2×2 grid
    for i, col in enumerate(colors):
        ix = i % 2
        iy = i // 2
        x = ox + ix * (tile_size + gap)
        y = oy + iy * (tile_size + gap)
        draw.rounded_rectangle((x, y, x + tile_size, y + tile_size), radius=radius, fill=col)
    img.save(str(out_path), format="PNG")


def build_avatar(out_path: Path) -> None:
    """§3 Avatar: circle 96px white, initial letter (#0067C0) Roboto Bold 40px,
       border 2px #0067C0, bottom-right corner 48px from edges."""
    img = Image.new("RGBA", (96, 96), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    # Circle
    draw.ellipse((2, 2, 94, 94), fill=(255, 255, 255, 255), outline=(0, 103, 192, 255), width=3)
    # Letter "E" — Roboto Bold 40
    font = _load_font(40)
    letter = "E"
    bbox = draw.textbbox((0, 0), letter, font=font)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    tx = (96 - tw) // 2 - bbox[0]
    ty = (96 - th) // 2 - bbox[1]
    draw.text((tx, ty), letter, fill=(0, 103, 192, 255), font=font)
    img.save(str(out_path), format="PNG")


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate EduOS Bloom branding assets")
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()
    args.out_dir.mkdir(parents=True, exist_ok=True)

    build_bloom_light(args.out_dir / "eduos-bloom-light.png")
    build_bloom_dark(args.out_dir / "eduos-bloom-dark.png")
    build_start_icon(args.out_dir / "eduos-start.png")
    build_avatar(args.out_dir / "eduos-avatar.png")
    print(f"Generated EduOS Bloom branding assets in {args.out_dir}")


if __name__ == "__main__":
    main()
