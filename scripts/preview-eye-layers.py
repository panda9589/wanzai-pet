"""Eye layer QA sheet: pristine vs repaired body vs eyes layer vs shifted gaze."""
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
L = ROOT / "skin-pack" / "layers"
CROP = (140, 110, 380, 250)
Z = 4

pristine = Image.open(L / "base-eyes-intact.png").convert("RGBA")
base = Image.open(L / "base.png").convert("RGBA")
eyes = Image.open(L / "eyes.png").convert("RGBA")


def on_white(img):
    bg = Image.new("RGBA", img.size, (255, 255, 255, 255))
    bg.alpha_composite(img)
    return bg.convert("RGB")


tiles = []
titles = []

tiles.append(on_white(pristine).crop(CROP))
titles.append("pristine")

tiles.append(on_white(base).crop(CROP))
titles.append("body (pupils removed)")

tiles.append(on_white(eyes).crop(CROP))
titles.append("eyes layer")

comp = base.copy()
comp.alpha_composite(eyes)
tiles.append(on_white(comp).crop(CROP))
titles.append("body + eyes")

for dx, dy in ((9, 0), (0, -7)):
    g = base.copy()
    shifted = Image.new("RGBA", eyes.size, (0, 0, 0, 0))
    shifted.alpha_composite(eyes, (dx, dy))
    g.alpha_composite(shifted)
    tiles.append(on_white(g).crop(CROP))
    titles.append(f"gaze {dx:+d},{dy:+d}")

w = sum(t.width for t in tiles) * Z + 10 * (len(tiles) - 1)
h = max(t.height for t in tiles) * Z + 24
sheet = Image.new("RGB", (w, h), (255, 255, 255))
d = ImageDraw.Draw(sheet)
x = 0
for t, name in zip(tiles, titles):
    big = t.resize((t.width * Z, t.height * Z), Image.LANCZOS)
    sheet.paste(big, (x, 24))
    d.text((x + 4, 6), name, fill=(10, 10, 10))
    x += big.width + 10
out = ROOT.parent / "_eye-qa.png"
sheet.save(out)
print("wrote", out, sheet.size)