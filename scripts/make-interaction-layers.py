"""Lift the pupils out of the body so the gaze can follow the cursor.

The first version guessed two rectangles and cut everything dark inside them,
which dragged brow fragments into the eyes layer and left the right eye's pupil
half inside the body - on screen that looked like one pupil moving while the
other stayed put. This version finds the pupils by shape instead:

  * near-black connected components,
  * round enough to be a pupil (brows are long and thin, so they fail),
  * holes filled, because the specular highlight punches a hole in each disc.

The body is then repaired row by row from the sclera either side of the disc,
which keeps the eye's vertical shading instead of smearing it.

Usage: python scripts/make-interaction-layers.py <layers-dir>
"""

import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

DARK_SUM = 260          # r + g + b below this is pupil ink
MIN_AREA, MAX_AREA = 350, 6000
MIN_SIDE, MAX_SIDE = 18, 90
ASPECT = (0.55, 1.85)   # w/h window that a brow cannot pass
RING = 6                # how far outside the disc to sample the sclera
PUPIL_REGION = (150, 110, 360, 250)  # the eye band; keeps the belly mark out
# The brow doubles as the upper eyelid: it is dark, it sits ~2px above the pupil
# and overlaps it in x, so no proximity test can separate them. The eyelid line
# is the one place where a hard cut is correct - everything above it is anatomy
# that must stay in the body.
PUPIL_TOP = 169
TAB_HEIGHT = 11          # ink painted under the brow so a moving pupil never opens a gap


def load_pristine(layers_dir: Path) -> Image.Image:
    """base.png with its pupils still in place; saved once on first run."""
    pristine = layers_dir / "base-eyes-intact.png"
    if pristine.exists():
        return Image.open(pristine).convert("RGBA")
    base = Image.open(layers_dir / "base.png").convert("RGBA")
    base.save(pristine)
    return base


def find_pupils(arr: np.ndarray):
    """Pupils as convex hulls of their dark lobes.

    A diagonal specular highlight cuts each pupil into two lobes, so the lobes
    are glued with a small close and then hulled - hulling fills the highlight
    without ever reaching the brow, which sits ~7px above the disc.
    """
    rgb = arr[:, :, :3].astype(np.int32)
    dark = (rgb.sum(axis=2) < DARK_SUM) & (arr[:, :, 3] > 128)
    dark_full = dark.copy()      # kept whole: the brow above the pupil is ink too
    dark[:PUPIL_TOP] = False
    dark = cv2.morphologyEx(dark.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    n, labels, stats, cents = cv2.connectedComponentsWithStats(dark, 8)

    lobes = []
    for i in range(1, n):
        x, y, w, h, area = stats[i]
        if area < 250:      # brow fragments are ~150px, pupils are >1000
            continue
        lobes.append([int(x), int(y), int(x + w), int(y + h), [i]])

    merged = True
    while merged:
        merged = False
        for a in range(len(lobes)):
            for b in range(a + 1, len(lobes)):
                ax0, ay0, ax1, ay1, ids = lobes[a]
                bx0, by0, bx1, by1, ids_b = lobes[b]
                # lobes of one pupil are stacked top/bottom but share almost all
                # of their x range; a brow sits beside the disc, not above it
                overlap = min(ax1, bx1) - max(ax0, bx0)
                narrow = min(ax1 - ax0, bx1 - bx0)
                if overlap < 0.6 * narrow:
                    continue
                vgap = max(ay0, by0) - min(ay1, by1)
                if vgap > 12:
                    continue
                lobes[a] = [min(ax0, bx0), min(ay0, by0), max(ax1, bx1), max(ay1, by1),
                            ids + ids_b]
                lobes.pop(b)
                merged = True
                break
            if merged:
                break

    found = []
    for x0, y0, x1, y1, ids in lobes:
        m = np.zeros(arr.shape[:2], np.uint8)
        for i in ids:
            m[labels == i] = 1
        cnts, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        pts = np.vstack([c.reshape(-1, 2) for c in cnts])
        hull = cv2.convexHull(pts)
        hull_filled = np.zeros_like(m)
        cv2.drawContours(hull_filled, [hull], -1, 1, -1)

        # keep the ink and the enclosed highlight, drop the skin the hull swept
        # in along its straight top edge
        holes = np.zeros((m.shape[0] + 2, m.shape[1] + 2), np.uint8)
        ff = m.copy()
        cv2.floodFill(ff, holes, (0, 0), 1)
        enclosed = ((ff == 0) | (m > 0)).astype(np.uint8)
        disc = (enclosed & hull_filled).astype(np.uint8)
        # the pupil's outer corner escapes into the eyelid crease and leaves a
        # bite; closing it keeps the disc whole without touching the brow
        disc = cv2.morphologyEx(disc, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
        disc &= hull_filled

        hx, hy, hw, hh = cv2.boundingRect(hull)

        # The ink itself is a lumpy shape with a flattened top where the brow
        # caps it, and every straight edge is one that shows the moment the pupil
        # slides. Fitting a clean ellipse to it (and growing it by a pixel so the
        # ink edge never stays behind in the body) removes the cut altogether -
        # the eye is a soft-focus oval anyway, so the fit is invisible at rest.
        ellipse = cv2.fitEllipse(pts.astype(np.float32))
        (ecx, ecy), (eax, ebay), eang = ellipse
        ss = 4
        canvas = np.zeros((m.shape[0] * ss, m.shape[1] * ss), np.uint8)
        cv2.ellipse(canvas, (int(ecx * ss), int(ecy * ss)),
                    (int((eax / 2 + 1.6) * ss), int((ebay / 2 + 1.6) * ss)),
                    eang, 0, 360, 255, -1)
        disc = (cv2.resize(canvas, (m.shape[1], m.shape[0]), interpolation=cv2.INTER_AREA) > 127).astype(np.uint8)
        # never let the gaze layer carry fur: the eye is sclera and ink only
        eye_ok = ((rgb[:, :, 2] > 120) | dark_full).astype(np.uint8)
        disc &= eye_ok
        # and never carry brow: the brow is the lid, and the layer only travels
        # upward through it (the engine clamps downward gaze), so ink on ink
        disc[:PUPIL_TOP] = 0

        area = int(disc.sum())
        print(f"  candidate {hw}x{hh} area {area} at ({hx},{hy})")
        found.append({"mask": disc, "x": hx, "y": hy, "w": hw, "h": hh,
                      "area": area, "cx": hx + hw / 2, "cy": hy + hh / 2})

    found = [f for f in found if f["area"] >= 500]
    rx0, ry0, rx1, ry1 = PUPIL_REGION
    found = [f for f in found if rx0 <= f["cx"] <= rx1 and ry0 <= f["cy"] <= ry1]
    found.sort(key=lambda d: -d["area"])
    found = found[:2]
    found.sort(key=lambda d: d["cx"])
    return found


def disc_mask(shape, pupils, grow: int) -> np.ndarray:
    """Union of the pupil hulls, grown a touch so the soft rim comes along."""
    mask = np.zeros(shape, np.uint8)
    for p in pupils:
        mask |= p["mask"]
    if grow:
        mask = cv2.dilate(mask, np.ones((3, 3), np.uint8), iterations=grow)
    return mask


def repair_body(arr: np.ndarray, mask: np.ndarray, pupils) -> np.ndarray:
    """Refill the pupil hole: ink near the brow, sclera everywhere below.

    The neighbours of a pupil are sclera on one side and cream muzzle or orange
    fur on the other, so plain interpolation would smear skin across the white.
    Each side is sampled from the nearest *bright* pixel instead, which is what
    the sclera is. Right under the brow the fill is a band of pupil ink: the
    flattened top of the gaze layer slides against it during vertical gaze, and
    ink on ink hides the cut.
    """
    out = arr.astype(np.float32).copy()
    rgb = arr[:, :, :3].astype(np.int32)
    bright = (rgb.min(axis=2) > 150) & (arr[:, :, 3] > 128)
    dark_px = (rgb.sum(axis=2) < DARK_SUM) & (arr[:, :, 3] > 128)
    fallback = np.median(rgb[bright & (mask == 0)][:2000], axis=0)
    ink_ink = None
    lid_rows = mask[PUPIL_TOP - TAB_HEIGHT:PUPIL_TOP] > 0
    if lid_rows.any():
        ink_ink = rgb[PUPIL_TOP - TAB_HEIGHT:PUPIL_TOP][lid_rows]

    def sample(x_start: int, step: int, mode: str) -> np.ndarray | None:
        x = x_start
        for _ in range(40):
            if not (0 <= x < arr.shape[1]):
                return None
            if mask[yy, x] == 0:
                if mode == "bright" and bright[yy, x]:
                    return out[yy, x, :3]
                if mode == "dark" and dark_px[yy, x]:
                    return out[yy, x, :3]
                if mode == "any":
                    return out[yy, x, :3]
            x += step
        return None

    ys = np.where(mask.any(axis=1))[0]
    for yy in range(ys.min(), ys.max() + 1):
        xs = np.where(mask[yy] > 0)[0]
        if not len(xs):
            continue
        mode = "bright"
        left = sample(xs[0] - 1, -1, mode)
        right = sample(xs[-1] + 1, +1, mode)
        left = fallback if left is None else left
        right = fallback if right is None else right
        span = max(xs[-1] - xs[0], 1)
        t = (xs - xs[0]) / span
        out[yy, xs, :3] = left[None, :] * (1 - t)[:, None] + right[None, :] * t[:, None]

    blurred = cv2.GaussianBlur(out[:, :, :3], (0, 0), 1.4)
    m3 = (mask > 0)[:, :, None]
    out[:, :, :3] = np.where(m3, blurred, out[:, :, :3])

    # The row fill above only knows two colours per row - the sclera on each side
    # of the disc. Along the disc's top-right corner the hole actually borders
    # orange fur, so the fill leaves a whitish crust that shows as a speckled
    # scar the moment the pupil slides away. Repaint just the rim band from its
    # real neighbours: inpaint reads orange where the fur is, white inside the
    # eye, and the interior keeps the flat sclera the rows produced.
    #
    # Inpaint must not reach *inside* the eye, though: the disc's top edge sits
    # right against the lid crease, and a fur-coloured patch painted there juts
    # into the sclera as an orange notch. So the eye's own footprint - the hull
    # of sclera plus disc - is held back from the repaint and stays sclera white.
    eye_region = np.zeros(mask.shape, np.uint8)
    eye_pts = np.argwhere(((bright | (mask > 0)) & (arr[:, :, 3] > 128))[PUPIL_REGION[1]:PUPIL_REGION[3],
                                                                        PUPIL_REGION[0]:PUPIL_REGION[2]])
    if len(eye_pts) > 8:
        eye_pts = eye_pts + np.array([PUPIL_REGION[1], PUPIL_REGION[0]])
        hull = cv2.convexHull(eye_pts.astype(np.int32).reshape(-1, 1, 2))
        cv2.drawContours(eye_region, [hull], -1, 1, -1)
        eye_region = cv2.erode(eye_region, np.ones((3, 3), np.uint8), iterations=1)

    hole = (mask > 0).astype(np.uint8)
    inner = cv2.erode(hole, np.ones((5, 5), np.uint8), iterations=1)
    rim = cv2.dilate(hole, np.ones((5, 5), np.uint8), iterations=1) - inner
    rim = (rim > 0) & (eye_region == 0)
    if rim.any():
        painted = cv2.inpaint(out[:, :, :3].astype(np.uint8), rim.astype(np.uint8), 3, cv2.INPAINT_TELEA)
        out[:, :, :3] = np.where(rim[:, :, None], painted, out[:, :, :3])

    return np.clip(out, 0, 255).astype(np.uint8)


def main(layers_dir: Path):
    pristine = load_pristine(layers_dir)
    arr = np.array(pristine)

    pupils = find_pupils(arr)
    if len(pupils) != 2:
        raise SystemExit(f"expected 2 pupils, found {len(pupils)}: "
                         f"{[(p['w'], p['h'], p['area']) for p in pupils]}")
    for p in pupils:
        print(f"pupil at ({p['x']},{p['y']}) {p['w']}x{p['h']} area {p['area']}")

    mask = disc_mask(arr.shape[:2], pupils, grow=2)
    body = repair_body(arr, mask, pupils)

    # eyes layer: exactly the disc, copied from the untouched body, so that
    # body + eyes reproduces the original art pixel for pixel
    soft = cv2.GaussianBlur((mask > 0).astype(np.float32), (0, 0), 0.7)
    # trim the outermost ring: a feathered edge picks up the orange fur that
    # touches the pupil and reads as a halo once the layer moves
    soft = np.clip((soft - 0.22) / 0.55, 0, 1)
    eyes = arr.copy()
    eyes[:, :, 3] = (eyes[:, :, 3].astype(np.float32) * soft).astype(np.uint8)
    eyes[soft <= 0.02] = 0

    Image.fromarray(body).save(layers_dir / "base.png")
    Image.fromarray(eyes).save(layers_dir / "eyes.png")

    recombined = body.astype(np.float32)
    a = eyes[:, :, 3:4].astype(np.float32) / 255.0
    recombined[:, :, :3] = recombined[:, :, :3] * (1 - a) + eyes[:, :, :3] * a
    diff = np.abs(recombined - arr.astype(np.float32))[:, :, :3].mean()
    print(f"recombine mean abs diff {diff:.2f} (0 == perfect)")
    print(f"mask px {int((mask > 0).sum())}")

    for name in ("base", "eyes"):
        p = layers_dir / f"{name}.png"
        print(f"{name}: {p.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
