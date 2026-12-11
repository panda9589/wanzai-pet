"""Assemble the WanZai sprite2d skin pack from split layers.

Usage: python scripts/build-wanzai-pack.py <layers-dir> <out.json>
Reads base/leftPaw/rightPaw/tail (+ optional blink/happy/sleep/privacy) PNGs plus
layers.json pivots and writes a wanzai_skin_package with every layer inlined as
a data URL.
"""

import base64
import io
import json
import sys
from pathlib import Path

from PIL import Image

layers_dir = Path(sys.argv[1])
out_json = Path(sys.argv[2])
meta = json.loads((layers_dir / "layers.json").read_text(encoding="utf-8"))
pivots = meta.get("pivots", {})

SCALE = 1.0  # the display scale is baked into the PNGs by split-wanzai-layers.py
# restDeg / tapDeg tune how far each paw swings when a key is struck. The arms
# were lengthened in make-arm-poses.py and pivot at the shoulder, so a couple of
# degrees already moves the paw a visible distance - the press itself is mostly
# the downward strikeDrop in the renderer.
PAW_DEG = {"leftPaw": (0, -9), "rightPaw": (0, 9)}
# nudge each paw toward the torso so the intentional art gap closes up on screen
PAW_OFFSET_X = {"leftPaw": 0.0, "rightPaw": 0.0}


def data_url(path: Path) -> str:
    """Inline a layer as lossless WebP: the importer accepts png or webp data
    URLs, and WebP is roughly half the bytes for the same pixels."""
    img = Image.open(path).convert("RGBA")
    buf = io.BytesIO()
    img.save(buf, "WEBP", lossless=True, quality=100, method=6)
    return "data:image/webp;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


layers = {}
base_png = layers_dir / "base.png"
layers["base"] = {"assetId": "wanzai-base", "dataUrl": data_url(base_png), "scale": SCALE, "x": 0, "y": 0}

for key in ("tail", "leftPaw", "rightPaw"):
    png = layers_dir / f"{key}.png"
    if not png.exists():
        continue
    pv = pivots.get(key, {})
    entry = {
        "assetId": f"wanzai-{key}",
        "dataUrl": data_url(png),
        "scale": SCALE,
        "x": PAW_OFFSET_X.get(key, 0),
        "y": 0,
        "pivotX": pv.get("pivotX", 0.5),
        "pivotY": pv.get("pivotY", 0.5),
    }
    if key in PAW_DEG:
        entry["restDeg"], entry["tapDeg"] = PAW_DEG[key]
    layers[key] = entry

# optional expression overlays, drawn on the same canvas so they line up
for key in ("blink", "happy", "sleep", "pout", "startled", "privacy"):
    png = layers_dir / f"{key}.png"
    if png.exists():
        layers[key] = {"assetId": f"wanzai-{key}", "dataUrl": data_url(png), "scale": SCALE, "x": 0, "y": 0}

# gaze layer: the renderer slides it by lookX/lookY * boxSize * 0.02
if (layers_dir / "eyes.png").exists():
    layers["eyes"] = {
        "assetId": "wanzai-eyes",
        "dataUrl": data_url(layers_dir / "eyes.png"),
        "scale": SCALE,
        "x": 0,
        "y": 0,
        "pivotX": 0.5,
        "pivotY": 0.5,
    }

# Baked mouse-grip pose. The arm is pre-bent onto the desk mouse by
# make-arm-poses.py, so the shoulder never has to swing out of the torso.
if (layers_dir / "leftPawMouse.png").exists():
    pv = pivots.get("leftPaw", {})
    layers["leftPawMouse"] = {
        "assetId": "wanzai-leftPawMouse",
        "dataUrl": data_url(layers_dir / "leftPawMouse.png"),
        "scale": SCALE,
        "x": 0,
        "y": 0,
        "pivotX": pv.get("pivotX", 0.5),
        "pivotY": pv.get("pivotY", 0.5),
        "restDeg": 0,
        "tapDeg": 0,
    }

pkg = {
    "schemaVersion": 1,
    "kind": "wanzai_skin_package",
    "characterKind": "sprite_2d",
    "shortCode": "WZ2D-0001",
    "id": "wanzai",
    "title": "顽崽",
    "author": "panda9589 (unofficial fan project)",
    "description": "顽顽崽同人桌宠 · 非官方。螭吻后代，暖橘圆身、龙角大龅牙，人形弹幕机。",
    "dimensions": ["2d"],
    "preferredMode": "2d",
    "skin": {
        "id": "wanzai",
        "name": "顽崽",
        "emoji": "🍊",
        "builtin": False,
        "furColor": "#f0913a",
        "furSecondaryColor": "#e2603c",
        "outlineColor": "#6b4322",
        "pattern": "solid",
        "bellyBibColor": "#fdf6e8",
        "earOuterColor": "#e38c38",
        "earInnerColor": "#f3b9b5",
    },
    "accessories": {},
    "sprite2d": {
        "showKuroKeyboard": True,
        "breathAmp": 0.035,
        "layers": layers,
        # The baked grip pose assumes the body leans most of the way to the mouse
        # (that is the geometry make-arm-poses.py warps against), so pin the ratio
        # here instead of letting the engine pick its no-bake default.
        "mouse": {"bodyShiftRatio": 0.72, "tiltDeg": 0, "reachX": 0, "reachY": 0},
    },
    "activateOnImport": True,
}

out_json.write_text(json.dumps(pkg, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"wrote {out_json} ({out_json.stat().st_size // 1024} KB), layers: {', '.join(layers)}")