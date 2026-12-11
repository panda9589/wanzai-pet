"""Offline preview of the desk-mouse reach, mirroring renderPaws() tier 2.

Same numbers as src/plazaSprite2dRenderer.ts: the body leans by bodyShiftRatio of
the total gap, the rest is covered by a shoulder swing plus a short slide. The
mouse is drawn where the engine puts it on the 104-key layout.
"""

import json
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
MOUSE_X, MOUSE_Y = 54, 334
BODY_SHIFT_RATIO = 0.72
Z = 3


def rotate_about(layer: Image.Image, pivot, deg: float) -> Image.Image:
    pad = 512 * 3
    big = Image.new("RGBA", (pad, pad), (0, 0, 0, 0))
    big.paste(layer, (pad // 2 - 256, pad // 2 - 256))
    rot = big.rotate(-deg, resample=Image.BICUBIC,
                     center=(pad // 2 - 256 + pivot[0], pad // 2 - 256 + pivot[1]))
    return rot.crop((pad // 2 - 256, pad // 2 - 256, pad // 2 - 256 + 512, pad // 2 - 256 + 512))


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def keyboard(d):
    deck = (60, KB_TOP, CANVAS_W - 60, KB_TOP + KB_HEIGHT - 6)
    d.rounded_rectangle(deck, radius=8, fill=(210, 206, 198, 255), outline=(150, 146, 138, 255))
    for r in range(4):
        for c in range(14):
            pad = 6
            x0 = deck[0] + pad + c * (deck[2] - deck[0] - 2 * pad) / 14
            y0 = deck[1] + pad + r * (deck[3] - deck[1] - 2 * pad) / 4
            d.rounded_rectangle((x0, y0, x0 + (deck[2] - deck[0] - 2 * pad) / 14 - 3,
                                 y0 + (deck[3] - deck[1] - 2 * pad) / 4 - 3),
                                radius=3, fill=(247, 245, 240, 255), outline=(172, 168, 160, 255))


def mouse(d, x, y):
    d.rounded_rectangle((x - 13, y - 20, x + 13, y + 20), radius=12,
                        fill=(238, 236, 232, 255), outline=(120, 118, 114, 255))
    d.line((x, y - 18, x, y - 2), fill=(150, 148, 144, 255), width=2)


def scale(img, size):
    """Resize RGBA without the dark/white halo plain LANCZOS leaves on alpha."""
    pre = img.convert("RGBa")
    pre = pre.resize((size, size), Image.LANCZOS)
    return pre.convert("RGBA")


def frame(base, left, right, pl, pr, mb, grip=None):
    tile = Image.new("RGBA", (CANVAS_W, CANVAS_H), (250, 248, 243, 255))
    d = ImageDraw.Draw(tile)
    keyboard(d)
    mouse(d, MOUSE_X, MOUSE_Y)

    rest_paw_x = CAT_CX - BOX * 0.30
    rest_paw_y = KB_TOP + 8
    dx_total = clamp(MOUSE_X - rest_paw_x, -BOX * 0.34, BOX * 0.14)
    dy_total = clamp(MOUSE_Y - rest_paw_y, -BOX * 0.14, BOX * 0.18)
    body_shift = dx_total * BODY_SHIFT_RATIO * mb
    cx = CAT_CX + body_shift

    raw_paw_x = dx_total * (1 - BODY_SHIFT_RATIO)
    raw_paw_y = dy_total * 0.38
    paw_x = clamp(raw_paw_x, -BOX * 0.22, BOX * 0.10)
    paw_y = clamp(raw_paw_y, -BOX * 0.05, BOX * 0.10)

    use_grip = grip is not None and mb > 0.5
    arm = grip if use_grip else left
    arm_dx = 0.0 if use_grip else paw_x * mb
    arm_dy = paw_y * mb
    paw_canvas_x = cx + (105.5 / 512 - 0.5) * BOX + arm_dx
    print(f"  dx_total {dx_total:6.1f} body {body_shift:6.1f} paw slide {arm_dx:6.1f} "
          f"-> hand x {paw_canvas_x:6.1f} (mouse {MOUSE_X}) grip={use_grip}")

    body = Image.new("RGBA", (CANVAS_W, CANVAS_H), (0, 0, 0, 0))
    b = scale(base, int(round(BOX)))
    body.alpha_composite(b, (int(round(cx - BOX / 2)), int(round(CY - BOX / 2))))
    tile.alpha_composite(body)

    for layer, dx, dy in ((arm, arm_dx, arm_dy), (right, 0, 0)):
        scaled = scale(layer, int(round(BOX)))
        tile.alpha_composite(scaled, (int(round(cx - BOX / 2 + dx)), int(round(CY - BOX / 2 + dy))))
    return tile


def main():
    meta = json.loads((L / "layers.json").read_text(encoding="utf-8"))
    piv = meta["pivots"]
    pl = (piv["leftPaw"]["pivotX"] * 512, piv["leftPaw"]["pivotY"] * 512)
    pr = (piv["rightPaw"]["pivotX"] * 512, piv["rightPaw"]["pivotY"] * 512)
    base = Image.open(L / "base.png").convert("RGBA")
    left = Image.open(L / "leftPaw.png").convert("RGBA")
    right = Image.open(L / "rightPaw.png").convert("RGBA")
    grip_path = L / "leftPawMouse.png"
    grip = Image.open(grip_path).convert("RGBA") if grip_path.exists() else None

    tiles = []
    names = []
    for mb, label in ((0.0, "keys"), (1.0, "mouse")):
        print(label)
        tiles.append(frame(base, left, right, pl, pr, mb, grip))
        names.append(label)

    w = CANVAS_W * Z * len(tiles) + 10 * (len(tiles) - 1)
    h = CANVAS_H * Z + 24
    sheet = Image.new("RGB", (w, h), (255, 255, 255))
    d = ImageDraw.Draw(sheet)
    x = 0
    for t, n in zip(tiles, names):
        sheet.paste(t.convert("RGB").resize((CANVAS_W * Z, CANVAS_H * Z), Image.LANCZOS), (x, 24))
        d.text((x + 4, 6), n, fill=(0, 0, 0))
        x += CANVAS_W * Z + 10
    out = ROOT.parent / "_mouse-reach.png"
    sheet.save(out)
    print("wrote", out, sheet.size)


main()

