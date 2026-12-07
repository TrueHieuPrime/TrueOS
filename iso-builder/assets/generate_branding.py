#!/usr/bin/env python3
"""Generate Windows 11 Bloom-inspired branding assets for TrueEdu OS."""

from __future__ import annotations

import argparse
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont


def make_gradient_bg(w: int, h: int, top_rgb: tuple[int, int, int], bot_rgb: tuple[int, int, int]) -> Image.Image:
    y = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
    x = np.linspace(0.0, 1.0, w, dtype=np.float32)[None, :]
    t = 0.65 * y + 0.35 * x
    arr = np.zeros((h, w, 3), dtype=np.uint8)
    for c in range(3):
        arr[..., c] = np.clip(top_rgb[c] * (1.0 - t) + bot_rgb[c] * t, 0, 255).astype(np.uint8)
    return Image.fromarray(arr, mode="RGB").convert("RGBA")


def add_petal(
    canvas: Image.Image,
    bbox: tuple[int, int, int, int],
    angle: float,
    fill_rgba: tuple[int, int, int, int],
    blur_radius: int,
) -> Image.Image:
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    draw.ellipse(bbox, fill=fill_rgba)
    if angle != 0:
        cx = (bbox[0] + bbox[2]) / 2.0
        cy = (bbox[1] + bbox[3]) / 2.0
        layer = layer.rotate(angle, resample=Image.BICUBIC, center=(cx, cy))
    if blur_radius > 0:
        layer = layer.filter(ImageFilter.GaussianBlur(radius=blur_radius))
    return Image.alpha_composite(canvas, layer)


def draw_subtle_watermark(img: Image.Image, text_color: tuple[int, int, int, int]) -> Image.Image:
    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    font = None
    for candidate in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/roboto/unhinted/RobotoTTF/Roboto-Medium.ttf",
    ):
        p = Path(candidate)
        if p.exists():
            try:
                font = ImageFont.truetype(str(p), 22)
                break
            except Exception:
                pass
    if font is None:
        font = ImageFont.load_default()
    label = "TrueEdu OS  •  THPT Xuân Phương"
    bbox = draw.textbbox((0, 0), label, font=font)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    draw.text((img.width - tw - 42, img.height - th - 68), label, fill=text_color, font=font)
    return Image.alpha_composite(img, overlay)


def build_dark_wallpaper(out_path: Path) -> None:
    w, h = 1920, 1080
    img = make_gradient_bg(w, h, (6, 14, 34), (11, 28, 66))
    # Soft ambient bloom core
    img = add_petal(img, (420, 160, 1540, 980), -18, (24, 96, 210, 95), 110)
    # Sculpted overlapping translucent blue/cyan/indigo petals
    img = add_petal(img, (520, 260, 1340, 820), -26, (14, 165, 233, 125), 55)
    img = add_petal(img, (680, 180, 1420, 740), 20, (56, 189, 248, 115), 48)
    img = add_petal(img, (560, 390, 1300, 900), 14, (37, 99, 235, 135), 42)
    img = add_petal(img, (760, 290, 1290, 760), -12, (125, 211, 252, 95), 32)
    img = add_petal(img, (860, 380, 1180, 680), 8, (186, 230, 253, 85), 24)
    img = draw_subtle_watermark(img, (203, 213, 225, 115))
    img.convert("RGB").save(out_path, format="PNG", optimize=True)


def build_light_wallpaper(out_path: Path) -> None:
    w, h = 1920, 1080
    img = make_gradient_bg(w, h, (232, 243, 255), (206, 228, 252))
    img = add_petal(img, (460, 180, 1520, 960), -18, (59, 130, 246, 95), 110)
    img = add_petal(img, (540, 250, 1340, 820), -24, (14, 165, 233, 120), 52)
    img = add_petal(img, (690, 190, 1410, 730), 22, (96, 165, 250, 115), 44)
    img = add_petal(img, (580, 390, 1290, 890), 12, (37, 99, 235, 100), 38)
    img = add_petal(img, (790, 300, 1260, 740), -10, (255, 255, 255, 125), 30)
    img = draw_subtle_watermark(img, (30, 58, 138, 120))
    img.convert("RGB").save(out_path, format="PNG", optimize=True)


def build_start_icon(out_path: Path) -> None:
    size = 64
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    glow = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(glow)
    gdraw.rounded_rectangle((8, 8, 56, 56), radius=10, fill=(56, 189, 248, 70))
    glow = glow.filter(ImageFilter.GaussianBlur(radius=6))
    img = Image.alpha_composite(img, glow)

    draw = ImageDraw.Draw(img)
    tiles = [
        ((10, 10, 30, 30), (125, 211, 252, 255)),
        ((34, 10, 54, 30), (56, 189, 248, 255)),
        ((10, 34, 30, 54), (56, 189, 248, 255)),
        ((34, 34, 54, 54), (14, 165, 233, 255)),
    ]
    for box, col in tiles:
        draw.rounded_rectangle(box, radius=4, fill=col)
    img.save(out_path, format="PNG")


def build_avatar(out_path: Path) -> None:
    size = 160
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    # Blue gradient circular disc
    y, x = np.ogrid[:size, :size]
    cx, cy, r = size / 2.0, size / 2.0, size / 2.0 - 2.0
    dist = np.sqrt((x - cx) ** 2 + (y - cy) ** 2)
    mask = dist <= r
    arr = np.zeros((size, size, 4), dtype=np.uint8)
    t = np.clip((y + x) / (2.0 * size), 0.0, 1.0)
    arr[..., 0] = (14 * (1 - t) + 37 * t).astype(np.uint8)
    arr[..., 1] = (165 * (1 - t) + 99 * t).astype(np.uint8)
    arr[..., 2] = (233 * (1 - t) + 235 * t).astype(np.uint8)
    arr[..., 3] = np.where(mask, 255, 0).astype(np.uint8)
    img = Image.fromarray(arr, mode="RGBA")

    draw = ImageDraw.Draw(img)
    # Clean crisp silhouette (head + shoulders)
    draw.ellipse((56, 36, 104, 84), fill=(240, 249, 255, 245))
    draw.chord((34, 88, 126, 152), start=180, end=360, fill=(240, 249, 255, 245))
    draw.ellipse((2, 2, size - 3, size - 3), outline=(186, 230, 253, 180), width=3)
    img.save(out_path, format="PNG")


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate TrueEdu OS Windows 11 Bloom branding assets")
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()
    args.out_dir.mkdir(parents=True, exist_ok=True)

    build_dark_wallpaper(args.out_dir / "trueedu-wallpaper-dark.png")
    build_light_wallpaper(args.out_dir / "trueedu-wallpaper-light.png")
    build_start_icon(args.out_dir / "trueedu-start.png")
    build_avatar(args.out_dir / "trueedu-avatar.png")
    print(f"Generated TrueEdu branding assets in {args.out_dir}")


if __name__ == "__main__":
    main()
