#!/usr/bin/env python3
"""Generate TrueOS branding, boot backgrounds, and animated Plymouth Loading Screen.
   Uses transparent cutout TrueOS logo + Google Sans typography (pure Pillow, zero numpy)."""

from __future__ import annotations

import argparse
import math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ASSETS_DIR = Path(__file__).resolve().parent
REPO_ROOT = ASSETS_DIR.parent.parent


def make_linear_gradient(
    w: int, h: int, top_rgb: tuple[int, int, int], bot_rgb: tuple[int, int, int]
) -> Image.Image:
    base = Image.new("RGB", (w, h))
    draw = ImageDraw.Draw(base)
    for y in range(h):
        t = y / max(1, h - 1)
        r = int(top_rgb[0] * (1.0 - t) + bot_rgb[0] * t)
        g = int(top_rgb[1] * (1.0 - t) + bot_rgb[1] * t)
        b = int(top_rgb[2] * (1.0 - t) + bot_rgb[2] * t)
        draw.line([(0, y), (w, y)], fill=(r, g, b))
    return base.convert("RGBA")


def make_radial_glow(size: int, rgb: tuple[int, int, int], max_alpha: int = 68) -> Image.Image:
    """Smooth radial aura sprite with quadratic falloff (pure Pillow, zero blur filter)."""
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    cx = (size - 1) / 2.0
    cy = (size - 1) / 2.0
    max_r = size / 2.0
    pixels: list[tuple[int, int, int, int]] = []
    r_c, g_c, b_c = rgb
    for y in range(size):
        dy = y - cy
        for x in range(size):
            dx = x - cx
            dist = math.hypot(dx, dy)
            if dist >= max_r:
                pixels.append((0, 0, 0, 0))
            else:
                norm = 1.0 - (dist / max_r)
                a = int(round(max_alpha * (norm * norm)))
                pixels.append((r_c, g_c, b_c, a))
    img.putdata(pixels)
    return img


def _load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        str(REPO_ROOT / "edu-store-web" / "public" / "fonts" / "GoogleSans.ttf"),
        "/usr/local/share/fonts/google-sans/GoogleSans.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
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


def _load_logo_cutout() -> Image.Image:
    logo_png = ASSETS_DIR / "trueos-logo.png"
    if logo_png.exists():
        return Image.open(str(logo_png)).convert("RGBA")
    # Fallback cutout from source JPG if PNG missing
    src_jpg = ASSETS_DIR / "trueos-logo-source.jpg"
    src = Image.open(str(src_jpg)).convert("RGB")
    out = Image.new("RGBA", src.size, (0, 0, 0, 0))
    cleaned: list[tuple[int, int, int, int]] = []
    for r, g, b in src.getdata():
        dist = max(252 - r, 252 - g, 252 - b)
        if dist <= 10:
            cleaned.append((0, 0, 0, 0))
            continue
        af = min(1.0, (dist - 10) / 225.0)
        if af < 0.06:
            cleaned.append((0, 0, 0, 0))
            continue
        inv = 1.0 / af
        cr = max(0.0, (r - 254.0 * (1.0 - af)) * inv)
        cg = max(0.0, (g - 254.0 * (1.0 - af)) * inv)
        cb = max(0.0, (b - 254.0 * (1.0 - af)) * inv)
        if cb > cg + 35:
            cr = min(255.0, cr * 0.9 + 28.0)
            cg = min(255.0, cg * 1.15 + 34.0)
            cb = min(255.0, cb * 1.12 + 32.0)
        else:
            cg = min(255.0, cg * 1.08 + 12.0)
            cb = min(255.0, cb * 1.08 + 12.0)
        cleaned.append((int(round(cr)), int(round(cg)), int(round(cb)), int(round(af * 255.0))))
    out.putdata(cleaned)
    bbox = out.getbbox()
    if bbox:
        out = out.crop(bbox)
    return out


def _load_mark_cutout() -> Image.Image:
    mark_png = ASSETS_DIR / "trueos-mark.png"
    if mark_png.exists():
        return Image.open(str(mark_png)).convert("RGBA")
    return _load_logo_cutout()


def _draw_bloom_petals(
    draw: ImageDraw.ImageDraw, cx: int, cy: int, color: tuple[int, int, int], border_color: tuple[int, int, int]
) -> None:
    radii = [180, 265, 350, 435, 520]
    for i, r in enumerate(radii):
        alpha = max(18, 72 - i * 13)
        fill = (*color[:3], alpha)
        outline = (*border_color[:3], max(24, 54 - i * 8))
        bbox = (cx - r // 2, cy - r, cx + r // 2, cy + r)
        if i % 2 == 1:
            bbox = (cx - r, cy - r // 3, cx + r, cy + r // 3)
        draw.ellipse(bbox, fill=fill, outline=outline, width=1)


def build_bloom_light(out_path: Path) -> None:
    img = make_linear_gradient(1920, 1080, (234, 243, 251), (243, 245, 250))
    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    _draw_bloom_petals(draw, 960, 540, (29, 114, 245), (0, 91, 188))
    img = Image.alpha_composite(img, overlay)
    img.convert("RGB").save(str(out_path), format="PNG", optimize=True)


def build_bloom_dark(out_path: Path) -> None:
    img = make_linear_gradient(1920, 1080, (12, 16, 24), (20, 25, 35))
    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    _draw_bloom_petals(draw, 960, 540, (44, 167, 248), (0, 196, 184))
    img = Image.alpha_composite(img, overlay)
    # Subtle corner TrueOS credit watermark on desktop wallpaper
    font = _load_font(18)
    wdraw = ImageDraw.Draw(img)
    credit = "TrueOS Powered by Deepin"
    bbox = wdraw.textbbox((0, 0), credit, font=font)
    tw = bbox[2] - bbox[0]
    wdraw.text((1920 - tw - 36, 1080 - 78), credit, fill=(148, 163, 184, 145), font=font)
    img.convert("RGB").save(str(out_path), format="PNG", optimize=True)


def build_start_icon(out_path: Path) -> None:
    mark = _load_mark_cutout().resize((56, 56), Image.Resampling.LANCZOS)
    canvas = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    canvas.alpha_composite(mark, (4, 4))
    canvas.save(str(out_path), format="PNG")


def build_avatar(out_path: Path) -> None:
    img = Image.new("RGBA", (96, 96), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.ellipse((2, 2, 94, 94), fill=(18, 23, 33, 255), outline=(44, 167, 248, 255), width=3)
    mark = _load_mark_cutout().resize((60, 60), Image.Resampling.LANCZOS)
    img.alpha_composite(mark, (18, 18))
    img.save(str(out_path), format="PNG")


def build_boot_background(
    out_path: Path, width: int, height: int, menu_safe_top: bool = True
) -> None:
    """Render dark obsidian boot screen with cutout TrueOS logo & 'TrueOS Powered by Deepin'."""
    canvas = make_linear_gradient(width, height, (11, 14, 20), (17, 22, 32))
    logo = _load_logo_cutout()

    if menu_safe_top:
        # Place logo in upper header zone so ISOLINUX / GRUB menu items below stay 100% readable
        logo_h = max(110, int(height * 0.28))
        cy = int(height * 0.20)
    else:
        logo_h = max(150, int(height * 0.36))
        cy = int(height * 0.43)

    glow_sz = int(logo_h * 1.85)
    glow = make_radial_glow(glow_sz, (36, 142, 248), max_alpha=62)
    canvas.alpha_composite(glow, (width // 2 - glow_sz // 2, cy - glow_sz // 2))

    logo_resized = logo.resize((logo_h, logo_h), Image.Resampling.LANCZOS)
    canvas.alpha_composite(logo_resized, (width // 2 - logo_h // 2, cy - logo_h // 2))

    draw = ImageDraw.Draw(canvas)
    font_sz = max(13, int(height * 0.024))
    font = _load_font(font_sz)
    credit = "TrueOS Powered by Deepin"
    bbox = draw.textbbox((0, 0), credit, font=font)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    tx = (width - tw) // 2
    ty = height - th - max(14, int(height * 0.042))
    draw.text((tx, ty), credit, fill=(196, 208, 226, 235), font=font)

    canvas.convert("RGB").save(str(out_path), format="PNG", optimize=True)


def build_plymouth_theme(ply_dir: Path) -> None:
    """Generate animated Plymouth 'trueos' script theme with Logo entrance & credit reveal."""
    ply_dir.mkdir(parents=True, exist_ok=True)

    # 1. Cutout TrueOS logo (300x300)
    logo = _load_logo_cutout().resize((300, 300), Image.Resampling.LANCZOS)
    logo.save(str(ply_dir / "logo.png"), format="PNG")

    # 2. Radial ambient glow sprite (480x480)
    glow = make_radial_glow(480, (38, 150, 248), max_alpha=72)
    glow.save(str(ply_dir / "glow.png"), format="PNG")

    # 3. Credit badge sprite: "TrueOS Powered by Deepin"
    credit_img = Image.new("RGBA", (520, 54), (0, 0, 0, 0))
    cdraw = ImageDraw.Draw(credit_img)
    font = _load_font(21)
    text = "TrueOS Powered by Deepin"
    bbox = cdraw.textbbox((0, 0), text, font=font)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    total_w = tw + 20
    start_x = (520 - total_w) // 2
    dot_y = 27
    cdraw.ellipse((start_x, dot_y - 4, start_x + 8, dot_y + 4), fill=(0, 201, 188, 255))
    cdraw.text(
        (start_x + 18, (54 - th) // 2 - bbox[1]),
        text,
        fill=(216, 226, 240, 245),
        font=font,
    )
    credit_img.save(str(ply_dir / "credit.png"), format="PNG")

    # 4. Progress track & pill
    box_img = Image.new("RGBA", (240, 6), (0, 0, 0, 0))
    bdraw = ImageDraw.Draw(box_img)
    bdraw.rounded_rectangle((0, 0, 239, 5), radius=3, fill=(38, 46, 62, 220))
    box_img.save(str(ply_dir / "progress_box.png"), format="PNG")

    bar_img = Image.new("RGBA", (84, 6), (0, 0, 0, 0))
    pdraw = ImageDraw.Draw(bar_img)
    pdraw.rounded_rectangle((0, 0, 83, 5), radius=3, fill=(44, 167, 248, 255))
    bar_img.save(str(ply_dir / "progress_bar.png"), format="PNG")

    # 5. Plymouth descriptor
    (ply_dir / "trueos.plymouth").write_text(
        "[Plymouth Theme]\n"
        "Name=TrueOS Splash\n"
        "Description=TrueOS Powered by Deepin Animated Loading Screen\n"
        "ModuleName=script\n\n"
        "[script]\n"
        "ImageDir=/usr/share/plymouth/themes/trueos\n"
        "ScriptFile=/usr/share/plymouth/themes/trueos/trueos.script\n",
        encoding="utf-8",
    )

    # 6. Plymouth animation script (50fps entrance rise + fade + breathing glow + shuttle bar)
    (ply_dir / "trueos.script").write_text(
        """Window.SetBackgroundTopColor(0.043, 0.055, 0.078);
Window.SetBackgroundBottomColor(0.067, 0.086, 0.125);

sw = Window.GetWidth();
sh = Window.GetHeight();
wx = Window.GetX();
wy = Window.GetY();

glow_img = Image("glow.png");
glow_sp = Sprite(glow_img);
base_glow_x = wx + sw / 2 - glow_img.GetWidth() / 2;
base_glow_y = wy + sh * 0.42 - glow_img.GetHeight() / 2;
glow_sp.SetPosition(base_glow_x, base_glow_y, 1);
glow_sp.SetOpacity(0);

logo_img = Image("logo.png");
logo_sp = Sprite(logo_img);
base_logo_x = wx + sw / 2 - logo_img.GetWidth() / 2;
base_logo_y = wy + sh * 0.42 - logo_img.GetHeight() / 2;
logo_sp.SetPosition(base_logo_x, base_logo_y + 28, 2);
logo_sp.SetOpacity(0);

box_img = Image("progress_box.png");
box_sp = Sprite(box_img);
base_box_x = wx + sw / 2 - box_img.GetWidth() / 2;
base_box_y = base_logo_y + logo_img.GetHeight() + 26;
box_sp.SetPosition(base_box_x, base_box_y, 2);
box_sp.SetOpacity(0);

bar_img = Image("progress_bar.png");
bar_sp = Sprite(bar_img);
travel = box_img.GetWidth() - bar_img.GetWidth();
bar_sp.SetPosition(base_box_x, base_box_y, 3);
bar_sp.SetOpacity(0);

credit_img = Image("credit.png");
credit_sp = Sprite(credit_img);
base_credit_x = wx + sw / 2 - credit_img.GetWidth() / 2;
base_credit_y = wy + sh - credit_img.GetHeight() - 44;
credit_sp.SetPosition(base_credit_x, base_credit_y + 16, 2);
credit_sp.SetOpacity(0);

tick = 0;

fun refresh_callback () {
    tick++;

    # 1. Logo entrance (0..45 ticks ~ 0.9s): cubic ease-out rise + fade-in
    if (tick <= 45) {
        p = tick / 45.0;
        inv = 1.0 - p;
        ease = 1.0 - inv * inv * inv;
        logo_sp.SetOpacity(ease);
        logo_sp.SetPosition(base_logo_x, base_logo_y + (1.0 - ease) * 28.0, 2);
        glow_sp.SetOpacity(ease * 0.85);
    } else {
        logo_sp.SetOpacity(1.0);
        logo_sp.SetPosition(base_logo_x, base_logo_y, 2);
        # Smooth triangle-smoothstep breathing aura (period 120 ticks)
        cyc = (tick - 45) % 120;
        if (cyc > 60) cyc = 120 - cyc;
        b = cyc / 60.0;
        bs = b * b * (3.0 - 2.0 * b);
        glow_sp.SetOpacity(0.45 + 0.50 * bs);
    }

    # 2. Credit 'TrueOS Powered by Deepin' staggered entrance (18..58 ticks)
    if (tick > 18) {
        cp = (tick - 18) / 40.0;
        if (cp > 1.0) cp = 1.0;
        cinv = 1.0 - cp;
        cease = 1.0 - cinv * cinv * cinv;
        credit_sp.SetOpacity(cease);
        credit_sp.SetPosition(base_credit_x, base_credit_y + (1.0 - cease) * 16.0, 2);
        box_sp.SetOpacity(cease);
        bar_sp.SetOpacity(cease);
    }

    # 3. Animated shuttle loading indicator
    sc = tick % 90;
    if (sc > 45) sc = 90 - sc;
    sp = sc / 45.0;
    ss = sp * sp * (3.0 - 2.0 * sp);
    bar_sp.SetPosition(base_box_x + travel * ss, base_box_y, 3);
}

Plymouth.SetRefreshFunction(refresh_callback);
""",
        encoding="utf-8",
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate TrueOS branding & animated splash assets")
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()
    out = args.out_dir
    out.mkdir(parents=True, exist_ok=True)

    build_bloom_light(out / "trueos-bloom-light.png")
    build_bloom_dark(out / "trueos-bloom-dark.png")
    build_start_icon(out / "trueos-start.png")
    build_avatar(out / "trueos-avatar.png")

    # Bootloader backgrounds (exact Deepin ISO dimensions)
    build_boot_background(out / "grub-background.png", 1920, 1080, menu_safe_top=True)
    build_boot_background(out / "isolinux-background.png", 640, 480, menu_safe_top=True)
    build_boot_background(out / "isolinux-background1.png", 1024, 768, menu_safe_top=True)
    build_boot_background(out / "isolinux-splash.png", 640, 480, menu_safe_top=False)

    # Plymouth animated theme
    build_plymouth_theme(out / "plymouth")
    print(f"Generated TrueOS branding & animated Plymouth Loading Screen in {out}")


if __name__ == "__main__":
    main()
