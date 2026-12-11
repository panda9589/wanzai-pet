"""Split a limb-separated WanZai render into sprite2d layers.

Usage: python scripts/split-wanzai-layers.py <rgba.png> <outdir> [size]
Outputs base.png / leftPaw.png / rightPaw.png / tail.png on an identical square
canvas (so every layer lines up pixel-perfect in the renderer) plus layers.json
with pivot coordinates in normalised 0..1 canvas space.
"""

import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage

src_path, out_dir = sys.argv[1], sys.argv[2]
size = int(sys.argv[3]) if len(sys.argv) > 3 else 512
fit = float(sys.argv[4]) if len(sys.argv) > 4 else 1.0
out_dir = Path(out_dir)
out_dir.mkdir(parents=True, exist_ok=True)

img = Image.open(src_path).convert("RGBA")
arr = np.array(img)

# ---- crop to alpha bbox, then pad to a square keeping the figure centred ----
alpha = arr[:, :, 3]
ys, xs = np.where(alpha > 8)
x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
crop = arr[y0:y1, x0:x1]
ch, cw = crop.shape[:2]
side = max(ch, cw)
square = np.zeros((side, side, 4), dtype=np.uint8)
ox = (side - cw) // 2
oy = side - ch  # feet on the bottom edge
square[oy:oy + ch, ox:ox + cw] = crop
img = Image.fromarray(square, "RGBA").resize((size, size), Image.LANCZOS)
if fit != 1.0:
    # bake the display scale into the art so every layer keeps scale=1 in the
    # manifest (the renderer's per-layer scale shifts the layer when a pivot is set)
    inner = max(1, int(round(size * fit)))
    fitted = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    fitted.paste(img.resize((inner, inner), Image.LANCZOS),
                 ((size - inner) // 2, size - inner))
    img = fitted
arr = np.array(img)


def map_point(px: float, py: float) -> tuple[float, float]:
    """Map a coordinate measured on the un-fitted canvas onto the fitted one."""
    return fit * (px - size / 2) + size / 2, size - fit * (size - py)

# ---- connected components on alpha ----
mask = arr[:, :, 3] > 40
labels, count = ndimage.label(mask, structure=np.ones((3, 3), bool))
sizes = ndimage.sum(mask, labels, range(1, count + 1))
order = np.argsort(sizes)[::-1] + 1

body_label = order[0]
body_mask = labels == body_label
by, bx = np.where(body_mask)
body_box = (bx.min(), bx.max(), by.min(), by.max())
body_cx, body_cy = bx.mean(), by.mean()
body_h = body_box[3] - body_box[1]

roles = {body_label: "base"}
report = []
for lab in order[1:]:
    area = int(sizes[lab - 1])
    if area < 0.0025 * sizes[body_label - 1]:
        roles[lab] = "base"  # speck: keep with the body
        continue
    yy, xx = np.where(labels == lab)
    cx, cy = xx.mean(), yy.mean()
    top, bottom = yy.min(), yy.max()
    left, right = xx.min(), xx.max()
    w, h = right - left + 1, bottom - top + 1
    info = dict(label=int(lab), area=area, cx=round(float(cx), 1), cy=round(float(cy), 1),
                box=[int(left), int(top), int(right), int(bottom)], wh=[int(w), int(h)])
    # feet sit at the very bottom of the body silhouette -> keep with the body
    if cy > body_box[3] - 0.10 * body_h:
        roles[lab] = "base"
        info["role"] = "foot->base"
    else:
        roles[lab] = "?"  # resolved below, needs the whole set to pair the arms
    report.append(info)

# --- pair the arms first, then whatever is left over is the tail ---
pending = [r for r in report if r.get("role") is None]
left_candidates = [r for r in pending if r["cx"] < body_cx]
if left_candidates:
    left = min(left_candidates, key=lambda r: r["cx"])
    roles[left["label"]] = "leftPaw"
    left["role"] = "leftPaw"
    rest = [r for r in pending if r is not left]
    right_candidates = [r for r in rest if r["cx"] > body_cx]
    if right_candidates:
        right = min(right_candidates, key=lambda r: abs(r["cy"] - left["cy"]) + abs(r["area"] - left["area"]) * 0.01)
        roles[right["label"]] = "rightPaw"
        right["role"] = "rightPaw"
for r in pending:
    if r.get("role") is None:
        roles[r["label"]] = "tail"
        r["role"] = "tail"

layer_masks = {}
for lab, role in roles.items():
    layer_masks.setdefault(role, np.zeros_like(mask))
    layer_masks[role] |= labels == lab

pivots = {}
for role, m in layer_masks.items():
    out = arr.copy()
    out[~m] = 0
    Image.fromarray(out, "RGBA").save(out_dir / f"{role}.png")

# ---------------------------------------------------------------------------
# The source art keeps a visible gap between each arm and the torso (that gap is
# what makes the arms separable in the first place). Slide each arm inward until
# it overlaps the body silhouette by a few pixels, so it reads as attached when
# the renderer swings it.
# ---------------------------------------------------------------------------
shift = {}
for role in ("leftPaw", "rightPaw"):
    m = layer_masks.get(role)
    if m is None:
        continue
    yy, xx = np.where(m)
    cy = int(round(yy.mean()))
    rows = slice(max(0, cy - 4), min(size, cy + 5))
    body_cols = np.where(body_mask[rows].any(axis=0))[0]
    if body_cols.size == 0:
        continue
    overlap = max(2, int(0.05 * (xx.max() - xx.min())))
    if role == "leftPaw":
        dx = int(body_cols.min() - xx.max() + overlap)
    else:
        dx = int(body_cols.max() - xx.min() - overlap)
    if abs(dx) > int(0.2 * size):
        continue
    p = out_dir / f"{role}.png"
    shifted = np.roll(np.array(Image.open(p), dtype=np.uint8), dx, axis=1)
    if dx > 0:
        shifted[:, :dx] = 0
    else:
        shifted[:, dx:] = 0
    Image.fromarray(shifted, "RGBA").save(p)
    moved = np.roll(m, dx, axis=1)
    if dx > 0:
        moved[:, :dx] = False
    else:
        moved[:, dx:] = False
    layer_masks[role] = moved
    shift[role] = dx

for role, m in layer_masks.items():
    if role == "base":
        continue
    yy, xx = np.where(m)
    if role == "tail":
        # hinge where the tail meets the body: the point closest to the torso
        dist = (xx - body_cx) ** 2 + (yy - body_cy) ** 2
        i = int(np.argmin(dist))
        px, py = float(xx[i]), float(yy[i])
    else:
        # shoulder: top of the arm, pulled slightly toward the torso
        top_y = yy.min()
        band = xx[yy <= top_y + 0.06 * size]
        px = float(band.mean())
        py = float(top_y)
    pivots[role] = dict(pivotX=round(px / size, 4), pivotY=round(py / size, 4),
                        px=round(px, 1), py=round(py, 1))

meta = dict(size=size, fit=fit, body_box=[int(v) for v in body_box], pivots=pivots,
            arm_shift_px=shift, components=report)
(out_dir / "layers.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
print(json.dumps(meta, indent=2))