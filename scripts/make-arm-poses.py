"""Lengthen the paw layers and give them a shoulder that merges into the torso.

The split layers cut the arms off with a straight edge right at the body contour,
so in-game the paw looked like a stub floating beside the belly and could never
reach the keys. This script:

  1. stretches each arm down along its own axis (the hand keeps its rounded end),
  2. grows a soft "shoulder" above the cut edge, painted with the body's own
     colours so the seam disappears and rotation cannot expose a hole,
  3. cuts the shoulder where the cream cheek is, so the arm reads as emerging
     from behind the cheek instead of being pasted on top of it,
  4. reports the new pivot (inside the shoulder) back into layers.json.

Run after split-wanzai-layers.py / make-interaction-layers.py and before
build-wanzai-pack.py.
"""

import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
L = ROOT / "skin-pack" / "layers"

K_DOWN = 1.75      # how much longer the arm gets (hand end keeps its shape)
WIDEN = 1.10       # slight thickening so the arm does not read as a noodle
CAP_REACH = 16     # how far the shoulder grows past the cut edge
PIVOT_INSET = 9    # pivot sits this far past the cut edge, i.e. inside the torso
SEAM_SOFTNESS = 1.4

# --- the 104-key desk layout the renderer draws (src/plazaSprite2dRenderer.ts) --
CANVAS_CAT_CX = 196.0
CANVAS_CAT_TOP = 82.0
CANVAS_CAT_BASE = 308.0
CANVAS_KB_TOP = 316.0
DESK_MOUSE = (54.0, 334.0)
BODY_SHIFT_RATIO = 0.72  # must match the renderer default (no custom mouse layer)


def layer_mouse_target():
    """Where the paw must land, expressed in the 512px layer's coordinates.

    The pose is drawn after the body has already leaned toward the mouse, so the
    hand has to aim at where the prop will be relative to the *unshifted* sprite.
    """
    box = max(216.0, min(268.0, (CANVAS_CAT_BASE - CANVAS_CAT_TOP) * 1.18))
    cy = CANVAS_KB_TOP - box * 0.26
    rest_paw_x = CANVAS_CAT_CX - box * 0.30
    dx_total = max(-box * 0.34, min(box * 0.14, DESK_MOUSE[0] - rest_paw_x))
    body_shift = dx_total * BODY_SHIFT_RATIO
    left = CANVAS_CAT_CX - box / 2
    top = cy - box / 2
    return (
        (DESK_MOUSE[0] - body_shift - left) * 512.0 / box,
        (DESK_MOUSE[1] - top) * 512.0 / box,
    )


def load(path: Path) -> np.ndarray:
    return np.array(Image.open(path).convert("RGBA"))


def bbox_of(alpha: np.ndarray, thr: int = 8):
    ys, xs = np.where(alpha > thr)
    return int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1


def hand_centre(arm: np.ndarray, depth: int = 26):
    """Centroid of the bottom `depth` rows - i.e. where the paw itself sits."""
    a = arm[:, :, 3]
    ys, xs = np.where(a > 40)
    y_bottom = int(ys.max())
    sel = ys > y_bottom - depth
    return float(xs[sel].mean()), float(ys[sel].mean()), y_bottom


def warp_reach(arm: np.ndarray, pivot, target, tail: int = 6):
    """Bend the arm toward `target` by shearing, never rotating.

    Rotating the layer about the shoulder swings the top edge out of the torso
    and rips a hole at the joint. A shear keeps the first rows exactly where the
    art put them (so the shoulder seam is untouched) and sweeps the lower rows
    sideways, with a matching vertical stretch so the paw also drops onto the
    desk mouse.
    """
    hx, hy, _ = hand_centre(arm)
    px, py = pivot
    dx = target[0] - hx
    ky = (target[1] - py) / max(1.0, hy - py)
    h, w = arm.shape[:2]

    src_x = np.tile(np.arange(w, dtype=np.float32), (h, 1))
    src_y = np.tile(np.arange(h, dtype=np.float32)[:, None], (1, w))

    t0 = py + tail
    t = np.clip((src_y - t0) / max(1.0, h - t0), 0.0, 1.0)
    t = t * t * (3.0 - 2.0 * t)  # smoothstep: zero slope where it meets the shoulder

    map_x = src_x - dx * t
    map_y = py + (src_y - py) / ky

    # Remap in premultiplied space with linear filtering: resampling straight
    # RGBA lets the transparent-black pixels bleed into the silhouette, which
    # shows up as a dashed light fringe along the arm once scaled on screen.
    src = arm.astype(np.float32)
    alpha = src[:, :, 3:4] / 255.0
    pre = np.concatenate([src[:, :, :3] * alpha, src[:, :, 3:4]], axis=2)
    out = cv2.remap(pre, map_x, map_y, cv2.INTER_LINEAR,
                    borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
    a = np.clip(out[:, :, 3:4], 0.0, 255.0)
    rgb = np.where(a > 1.0, out[:, :, :3] * 255.0 / np.maximum(a, 1.0), 0.0)
    out = np.clip(np.concatenate([rgb, a], axis=2), 0, 255).astype(np.uint8)
    print(f"    hand {hx:.1f},{hy:.1f} -> target {target[0]:.1f},{target[1]:.1f} "
          f"(shear {dx:+.1f}px, stretch x{ky:.3f})")
    return out, (px, py)


def feather(out: np.ndarray) -> np.ndarray:
    """Soften the alpha ramp by ~1px so the hard cut edge does not ring."""
    out = out.copy()
    out[:, :, 3] = cv2.GaussianBlur(out[:, :, 3], (3, 3), 0.8)
    return out


def taper(piece: np.ndarray, shoulder: float = 1.10, elbow: float = 0.92) -> np.ndarray:
    """Slim the arm through the middle so it reads as a limb, not a sausage.

    Rows are squeezed toward their own centre; the first rows (soon buried in the
    soft shoulder) stay wide and the last rows are left alone so the paw keeps
    its own shape.
    """
    h, w = piece.shape[:2]
    src_x = np.tile(np.arange(w, dtype=np.float32), (h, 1))
    src_y = np.tile(np.arange(h, dtype=np.float32)[:, None], (1, w))
    t = np.clip(src_y / max(1.0, h - 1), 0.0, 1.0)
    down = np.clip((t - 0.12) / 0.33, 0.0, 1.0)
    up = np.clip((t - 0.45) / 0.40, 0.0, 1.0)
    factor = np.where(t < 0.45, shoulder + (elbow - shoulder) * down,
                      elbow + (1.0 - elbow) * up)
    map_x = (src_x - w / 2.0) / factor + w / 2.0
    return cv2.remap(piece.astype(np.float32), map_x, src_y, cv2.INTER_LINEAR,
                     borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0)).astype(np.uint8)


def build_arm(base: np.ndarray, arm: np.ndarray):
    a = arm[:, :, 3]
    x0, y0, x1, y1 = bbox_of(a)
    w, h = x1 - x0, y1 - y0

    crop = Image.fromarray(arm[y0:y1, x0:x1])
    new_h = int(round(h * K_DOWN))
    new_w = int(round(w * WIDEN))
    crop = crop.resize((new_w, new_h), Image.LANCZOS)

    canvas = np.zeros_like(arm)
    # anchor: keep the cut edge exactly where the art put it, grow downwards and
    # sideways symmetrically, so the shoulder never drifts off the torso
    px = x0 - (new_w - w) // 2
    py = y0
    piece = taper(np.array(crop))
    canvas[py:py + new_h, px:px + new_w] = piece[:, :, :4]

    # ---- shoulder: soft extension above the cut edge -------------------------
    mask = (canvas[:, :, 3] > 8).astype(np.uint8)
    # only let the shoulder grow out of the top of the arm
    seed = np.zeros_like(mask)
    seed[py:py + 4, px:px + new_w] = mask[py:py + 4, px:px + new_w]
    seed = cv2.dilate(seed, np.ones((3, 3), np.uint8), iterations=1)

    dist = cv2.distanceTransform((1 - seed).astype(np.uint8), cv2.DIST_L2, 5)
    fade = np.clip(1.0 - dist / CAP_REACH, 0.0, 1.0) ** SEAM_SOFTNESS
    fade *= 1.0 - mask  # only outside the existing arm

    base_a = base[:, :, 3].astype(np.float32) / 255.0
    base_b = base[:, :, 2].astype(np.float32)
    cream = ((base_b > 160) & (base[:, :, 3] > 200)).astype(np.uint8)
    cream = cv2.dilate(cream, np.ones((5, 5), np.uint8), iterations=1)
    fade *= base_a

    # Where the arm crosses the pale chest, the cut edge used to stop dead and
    # leave a straight seam against the cream. Ramp the shoulder's alpha out
    # across the boundary instead, so the sleeve dissolves into the chest.
    cream_f = cv2.GaussianBlur(cream.astype(np.float32), (0, 0), 2.4)
    cream_f = np.clip((cream_f - 0.18) / 0.45, 0.0, 1.0)
    fade *= 1.0 - cream_f

    top = canvas[py:py + 3, px:px + new_w]
    edge = top[top[:, :, 3] > 200]
    arm_rgb = np.median(edge[:, :3], axis=0) if len(edge) else np.array([210, 120, 48])

    cap_a = (fade * 255.0).astype(np.uint8)
    cap_rgb = base[:, :, :3].astype(np.float32) * base_a[:, :, None] \
        + arm_rgb.astype(np.float32) * (1.0 - base_a[:, :, None])
    cap = np.dstack([cap_rgb, cap_a]).astype(np.uint8)

    out = canvas.copy()
    over = cap_a > 0
    # premultiplied-ish composite: shoulder on top of the arm (they barely overlap)
    out[over, :3] = cap[over, :3]
    out[over, 3] = np.maximum(out[over, 3], cap[over, 3])

    pivot = (px + new_w / 2.0, py - PIVOT_INSET)
    return out, pivot


def main():
    base_path = L / "base.png"
    base = load(base_path)

    meta_path = L / "layers.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    pivots = meta.setdefault("pivots", {})

    for key in ("leftPaw", "rightPaw"):
        # always stretch from the short original, so re-running does not stack
        # the stretch on top of an already stretched arm
        short = L / f"{key}-short.png"
        live = L / f"{key}.png"
        if short.exists():
            arm = load(short)
        else:
            arm = load(live)
            Image.fromarray(arm).save(short)
        out, (piv_x, piv_y) = build_arm(base, arm)
        ys, xs = np.where(out[:, :, 3] > 8)
        Image.fromarray(feather(out)).save(L / f"{key}.png")
        pivots[key] = {
            "pivotX": round(piv_x / 512.0, 5),
            "pivotY": round(piv_y / 512.0, 5),
        }
        print(f"{key}: bbox {(int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max()))} "
              f"pivot {(round(piv_x, 1), round(piv_y, 1))}")

        if key == "leftPaw":
            # Baked mouse-grip pose. The desk mouse is a fixed prop, so the reach
            # does not need to be solved every frame: lean the body (done by the
            # renderer's bodyShiftRatio) and pre-bend the arm to meet the prop.
            target = (piv_x, piv_y)
            reach, _ = warp_reach(out, target, layer_mouse_target())
            Image.fromarray(feather(reach)).save(L / "leftPawMouse.png")
            ys2, xs2 = np.where(reach[:, :, 3] > 8)
            print(f"leftPawMouse: bbox {(int(xs2.min()), int(ys2.min()), int(xs2.max()), int(ys2.max()))}")

    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print("updated", meta_path.name)


main()
