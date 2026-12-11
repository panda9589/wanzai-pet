"""Derive the interaction layers KuroCat's sprite_2d renderer asks for.

Usage: python scripts/make-interaction-layers.py <layers-dir>

Produces, next to base.png / leftPaw.png:

  eyes.png         just the pupils, lifted out of base.png so the renderer can
                   slide them toward the cursor. Eye whites and brows stay in
                   the body, so the inpaint only has to rebuild a few dozen
                   white pixels per eye.
  leftPawMouse.png the left paw nudged forward for the desk-mouse grip pose

Notes from the first attempt, kept so it is not repeated: masking the whole eye
band (sclera + brow + surrounding muzzle) and inpainting it produced smeared
patches and a stray streak outside the face. Pupils only is the cheap, clean cut.
"""

import json
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

layers_dir = Path(sys.argv[1])
PRISTINE = layers_dir / "base-eyes-intact.png"

# Pupil-only bands. They stop above the nose and below the brows.
PUPIL_BANDS = [(138, 166, 238, 222), (298, 166, 406, 222)]
DARK_SUM = 300  # r+g+b below this counts as pupil ink


def load_pristine() -> Image.Image:
    """Split from an untouched copy so the script can be re-run safely."""
    if PRISTINE.exists():
        return Image.open(PRISTINE).convert("RGBA")
    base = Image.open(layers_dir / "base.png").convert("RGBA")
    base.save(PRISTINE)
    return base


def pupil_mask(arr: np.ndarray) -> np.ndarray:
    rgb = arr[:, :, :3].astype(int)
    dark = rgb.sum(axis=2) < DARK_SUM
    keep = np.zeros(dark.shape, bool)
    for (x0, y0, x1, y1) in PUPIL_BANDS:
        keep[y0:y1, x0:x1] = True
    mask = (dark & keep).astype(np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    return cv2.dilate(mask, np.ones((3, 3), np.uint8), iterations=1)


def split_pupils(base: Image.Image):
    arr = np.array(base)
    mask = pupil_mask(arr)
    patched_rgb = cv2.inpaint(cv2.cvtColor(arr[:, :, :3], cv2.COLOR_RGB2BGR), mask, 4, cv2.INPAINT_TELEA)
    patched = arr.copy()
    patched[:, :, :3] = cv2.cvtColor(patched_rgb, cv2.COLOR_BGR2RGB)

    soft = cv2.GaussianBlur(mask.astype(np.float32), (0, 0), 0.9)
    soft = np.clip((soft - 0.2) / 0.6, 0, 1)
    eyes = arr.astype(np.float32)
    eyes[:, :, 3] = eyes[:, :, 3] * soft

    covered = int((mask > 0).sum())
    return Image.fromarray(patched), Image.fromarray(eyes.astype(np.uint8)), covered


def forward_paw(paw: Image.Image, dx=7, dy=9, squeeze=0.96) -> Image.Image:
    """Mouse-grip pose: the paw slides forward and inward without rotating, so it
    cannot swing away from the shoulder and leave a visible gap."""
    bbox = paw.getbbox()
    if not bbox:
        return paw
    crop = paw.crop(bbox)
    crop = crop.resize((int(crop.width * squeeze), int(crop.height * squeeze)), Image.LANCZOS)
    out = Image.new("RGBA", paw.size, (0, 0, 0, 0))
    out.paste(crop, (bbox[0] + dx, bbox[1] + dy), crop)
    return out


def main():
    base = load_pristine()
    patched, eyes, covered = split_pupils(base)
    patched.save(layers_dir / "base.png")
    eyes.save(layers_dir / "eyes.png")
    print(f"pupil mask: {covered} px")

    lp = Image.open(layers_dir / "leftPaw.png").convert("RGBA")
    forward_paw(lp).save(layers_dir / "leftPawMouse.png")

    for name in ("base", "eyes", "leftPawMouse"):
        p = layers_dir / f"{name}.png"
        print(f"{name}: {p.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()