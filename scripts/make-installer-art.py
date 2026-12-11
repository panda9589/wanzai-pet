"""Rebuild the NSIS installer bitmaps so setup no longer shows the upstream cat.

Usage: python scripts/make-installer-art.py <icon.png> <icons-dir>

NSIS wants 24-bit BMPs: header 150x57 (top strip) and sidebar 164x314 (the tall
panel on the welcome/finish pages). Both are painted in the same cream/orange
palette as the app icon.
"""

import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

src = Path(sys.argv[1])
icons = Path(sys.argv[2])

CREAM = (253, 246, 232)
ORANGE = (240, 145, 58)
INK = (107, 67, 34)


def font(size: int):
    for name in ("msyhbd.ttc", "msyh.ttc", "segoeuib.ttf"):
        p = Path("C:/Windows/Fonts") / name
        if p.exists():
            try:
                return ImageFont.truetype(str(p), size)
            except OSError:
                continue
    return ImageFont.load_default()


def rounded_art(size: int) -> Image.Image:
    art = Image.open(src).convert("RGBA").resize((size, size), Image.LANCZOS)
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, size - 1, size - 1], radius=size // 5, fill=255)
    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    out.paste(art, (0, 0), mask)
    return out


def header() -> None:
    w, h = 150, 57
    img = Image.new("RGB", (w, h), CREAM)
    d = ImageDraw.Draw(img)
    d.rectangle([0, h - 5, w, h], fill=ORANGE)
    icon = rounded_art(44)
    img.paste(icon, (8, 6), icon)
    d.text((60, 12), "顽崽桌宠", font=font(16), fill=INK)
    d.text((61, 32), "WanZai Pet", font=font(10), fill=(160, 120, 80))
    img.save(icons / "nsis-header.bmp")


def sidebar() -> None:
    w, h = 164, 314
    img = Image.new("RGB", (w, h), CREAM)
    d = ImageDraw.Draw(img)
    for y in range(h):  # soft vertical wash instead of a flat fill
        t = y / h
        d.line(
            [(0, y), (w, y)],
            fill=(
                int(CREAM[0] * (1 - t) + 245 * t),
                int(CREAM[1] * (1 - t) + 226 * t),
                int(CREAM[2] * (1 - t) + 205 * t),
            ),
        )
    icon = rounded_art(112)
    img.paste(icon, ((w - 112) // 2, 34), icon)
    d.text((30, 168), "顽崽桌宠", font=font(20), fill=INK)
    d.text((44, 196), "WanZai Pet", font=font(11), fill=(160, 120, 80))
    d.text((30, 264), "非官方同人 · 不商用", font=font(11), fill=(150, 110, 75))
    d.rectangle([0, h - 6, w, h], fill=ORANGE)
    img.save(icons / "nsis-sidebar.bmp")


if __name__ == "__main__":
    header()
    sidebar()
    for n in ("nsis-header.bmp", "nsis-sidebar.bmp"):
        print(f"{n}: {(icons / n).stat().st_size // 1024} KB")