"""Offline preview of the paw rig, using the engine's real geometry.

Mirrors computeTransform() in src/plazaSprite2dRenderer.ts (104-key layout) so
the contact sheet shows what the app draws while the screen is off.
"""

from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
L = ROOT / "skin-pack" / "layers"

CANVAS_W, CANVAS_H = 420, 440
CAT_CX = 196
CAT_TOP_Y = 82
CAT_BASE_Y = 308
KB_CENTER_Y = 353
KB_HEIGHT = 74
KB_TOP = KB_CENTER_Y - KB_HEIGHT / 2
BOX = min(268.0, max(216.0, (CAT_BASE_Y - CAT_TOP_Y) * 1.18))
CY = KB_TOP - BOX * 0.26
Z = 3


def px(n: float) -> float:
    return n * BOX


def rotate_about(layer: Image.Image, pivot, deg: float) -> Image.Image:
    pad = 512 * 3
    big = Image.new("RGBA", (pad, pad), (0, 0, 0, 0))
    big.paste(layer, (pad // 2 - 256, pad // 2 - 256))
    rot = big.rotate(-deg, resample=Image.BICUBIC,
                     center=(pad // 2 - 256 + pivot[0], pad // 2 - 256 + pivot[1]))
    return rot.crop((pad // 2 - 256, pad // 2 - 256, pad // 2 - 256 + 512, pad // 2 - 256 + 512))


def keyboard(d: ImageDraw.ImageDraw):
    deck = (60, KB_TOP, CANVAS_W - 60, KB_TOP + KB_HEIGHT - 6)
    d.rounded_rectangle(deck, radius=8, fill=(210, 206, 198, 255), outline=(150, 146, 138, 255))
    rows, cols, pad = 4, 14, 6
    for r in range(rows):
        for c in range(cols):
            x0 = deck[0] + pad + c * (deck[2] - deck[0] - 2 * pad) / cols
            y0 = deck[1] + pad + r * (deck[3] - deck[1] - 2 * pad) / rows
            d.rounded_rectangle((x0, y0, x0 + (deck[2] - deck[0] - 2 * pad) / cols - 3,
                                 y0 + (deck[3] - deck[1] - 2 * pad) / rows - 3),
                                radius=3, fill=(247, 245, 240, 255), outline=(172, 168, 160, 255))


def frame(base, arms, degs, dys):
    import math

    tile = Image.new("RGBA", (CANVAS_W, CANVAS_H), (250, 248, 243, 255))
    keyboard(ImageDraw.Draw(tile))

    body = Image.new("RGBA", (CANVAS_W, CANVAS_H), (0, 0, 0, 0))
    b = base.resize((int(round(BOX)), int(round(BOX))), Image.LANCZOS)
    body.alpha_composite(b, (int(round(CAT_CX - BOX / 2)), int(round(CY - BOX / 2))))

    # contact shadows, same offsets the renderer uses
    shadow = Image.new("RGBA", (CANVAS_W, CANVAS_H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    off_x = -0.0234 * BOX
    off_y = 0.245 * BOX
    r = BOX * 0.078
    for i, (arm, piv, deg, dy) in enumerate(arms):
        sign = -1 if i == 0 else 1
        rad = math.radians(deg)
        hx = sign * off_x
        rx = hx * math.cos(rad) - off_y * math.sin(rad)
        ry = hx * math.sin(rad) + off_y * math.cos(rad)
        cx = CAT_CX + rx
        cy = CY + dy + ry
        sd.ellipse((cx - r, cy - r * 0.55, cx + r, cy + r * 0.55), fill=(58, 34, 12, 78))
    from PIL import ImageFilter
    shadow = shadow.filter(ImageFilter.GaussianBlur(4))
    tile.alpha_composite(shadow)

    arms_img = Image.new("RGBA", (CANVAS_W, CANVAS_H), (0, 0, 0, 0))
    for arm, piv, deg, dy in arms:
        scaled = arm.resize((int(round(BOX)), int(round(BOX))), Image.LANCZOS)
        p = (piv[0] * BOX / 512.0, piv[1] * BOX / 512.0)
        if deg:
            scaled = rotate_about(scaled, p, deg)
        arms_img.alpha_composite(scaled, (int(round(CAT_CX - BOX / 2 + 0)), int(round(CY - BOX / 2 + dy))))

    tile.alpha_composite(body)
    tile.alpha_composite(arms_img)
    return tile


def main():
    import json
    meta = json.loads((L / "layers.json").read_text(encoding="utf-8"))
    piv = meta["pivots"]
    base = Image.open(L / "base.png").convert("RGBA")
    left = Image.open(L / "leftPaw.png").convert("RGBA")
    right = Image.open(L / "rightPaw.png").convert("RGBA")
    pl = (piv["leftPaw"]["pivotX"] * 512, piv["leftPaw"]["pivotY"] * 512)
    pr = (piv["rightPaw"]["pivotX"] * 512, piv["rightPaw"]["pivotY"] * 512)

    variants = [
        ("rest", 0, 0, 0, 0),
        ("tap -9", -9, 9, 4, 4),
        ("press", 0, 0, 14, 0),
        ("boop", -7, 7, -9, -9),
        ("pet", 2, -2, 1.6, 1.6),
    ]
    tiles = [frame(base, [(left, pl, dl, yl), (right, pr, dr, yr)], 0, 0)
             for _, dl, dr, yl, yr in variants]
    sheet = Image.new("RGBA", (CANVAS_W * len(tiles), CANVAS_H), (255, 255, 255, 255))
    d = ImageDraw.Draw(sheet)
    for i, (name, dl, dr, yl, yr) in enumerate(variants):
        t = frame(base, [(left, pl, dl, yl), (right, pr, dr, yr)], 0, 0)
        sheet.paste(t, (i * CANVAS_W, 0))
        d.text((i * CANVAS_W + 8, 6), name, fill=(20, 20, 20, 255))
    out = ROOT.parent / "_arm-rig.png"
    sheet.convert("RGB").save(out)
    print("wrote", out, sheet.size)


main()