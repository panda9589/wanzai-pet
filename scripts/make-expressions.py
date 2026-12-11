"""Turn full-face expression variants into canvas-aligned overlay layers.

Each variant is a white-background render of the same character. The script
measures the variant's silhouette, scales and shifts it onto the base layer's
silhouette box, then keeps only the pixels that actually changed, so the overlay
lands pixel-perfect on top of the base layer.

Usage: python scripts/make-expressions.py <base.png> <outdir> <name>=<variant.png> ...
"""

import os
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage

base_path, out_dir = sys.argv[1], Path(sys.argv[2])
pairs = [a.split("=", 1) for a in sys.argv[3:]]
out_dir.mkdir(parents=True, exist_ok=True)

SIZE = 512


def art_bbox(mask: np.ndarray):
    ys, xs = np.where(mask)
    return xs.min(), ys.min(), xs.max() + 1, ys.max() + 1


base_img = Image.open(base_path).convert("RGBA").resize((SIZE, SIZE), Image.LANCZOS)
base = np.array(base_img, dtype=np.int16)
base_a = base[:, :, 3]
bx0, by0, bx1, by1 = art_bbox(base_a > 8)
bw, bh = bx1 - bx0, by1 - by0

for name, path in pairs:
    var = Image.open(path).convert("RGBA").resize((SIZE, SIZE), Image.LANCZOS)
    va = np.array(var, dtype=np.int16)
    subject = (va[:, :, :3].min(axis=2) < 240)
    # ignore stray specks: keep the largest blob only
    lab, n = ndimage.label(subject)
    if n > 1:
        sizes = ndimage.sum(subject, lab, range(1, n + 1))
        subject = lab == (int(np.argmax(sizes)) + 1)
    vx0, vy0, vx1, vy1 = art_bbox(subject)
    scale = bw / float(vx1 - vx0)
    target = (max(1, bw), max(1, int(round((vy1 - vy0) * scale))))
    piece = var.crop((int(vx0), int(vy0), int(vx1), int(vy1))).resize(target, Image.LANCZOS)
    aligned = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    aligned.paste(piece, (int(bx0), int(by0)))
    vrgb = np.array(aligned, dtype=np.int16)[:, :, :3]

    comp = np.where(base_a[:, :, None] > 200, base[:, :, :3], 255)
    diff = np.abs(vrgb - comp).max(axis=2)
    # never paint outside the silhouette the variant actually covers, otherwise
    # the transparent fringe below the feet turns into a black blob
    covered = np.array(aligned)[:, :, 3] > 10
    mask = (diff > 16) & (base_a > 200) & covered
    # Variants painted from a fresh generation differ over the whole body (shading,
    # contour). When FACE_CLAMP is set, keep only the head band so the overlay
    # never repaints the torso.
    clamp = float(os.environ.get("FACE_CLAMP", "0"))
    if clamp > 0:
        band = np.zeros_like(mask)
        band[max(0, by0 - 6) : int(round(by0 + bh * clamp)), :] = True
        mask &= band
    mask = ndimage.binary_dilation(mask, iterations=3)
    lab2, n2 = ndimage.label(mask)
    if n2:
        sizes2 = ndimage.sum(mask, lab2, range(1, n2 + 1))
        mask = np.isin(lab2, [i + 1 for i, s in enumerate(sizes2) if s > 40])
    cov = mask.sum() / (base_a > 200).sum()

    out = np.zeros((SIZE, SIZE, 4), np.uint8)
    out[:, :, :3] = np.clip(vrgb, 0, 255).astype(np.uint8)
    out[:, :, 3] = np.where(mask, 255, 0)
    out[:, :, 3] = np.array(Image.fromarray(out[:, :, 3]).filter(ImageFilter.GaussianBlur(1.0)))
    Image.fromarray(out, "RGBA").save(out_dir / f"{name}.png")
    print(f"{name}: bbox shift ({vx0 - bx0:+d},{vy0 - by0:+d}) scale {((vx1 - vx0) / bw):.3f}, "
          f"changed area {cov * 100:.1f}%")