"""Place the sleep mask over WanZai's eyes as the `privacy` overlay layer.

Usage: python scripts/make-privacy-layer.py <mask.png> <layers-dir>

The renderer swaps this in while privacy mode is on (password fields, banking
sites), so the joke is "I'm not looking at your password" instead of a black
censor bar. The mask is a separate asset rather than a repainted pose, because
the sprite pipeline can only add pixels on top - it cannot erase the eyes that
are baked into the body.
"""

import sys
from pathlib import Path

from PIL import Image

mask_path = Path(sys.argv[1])
layers_dir = Path(sys.argv[2])

TARGET_W = 300          # on the 512 canvas
CENTER = (262, 186)     # eye band centre of the WanZai sprite
TILT_DEG = -4

mask = Image.open(mask_path).convert("RGBA")
mask = mask.crop(mask.getbbox())
scale = TARGET_W / mask.width
mask = mask.resize((TARGET_W, max(1, int(mask.height * scale))), Image.LANCZOS)
mask = mask.rotate(TILT_DEG, resample=Image.BICUBIC, expand=True)

canvas = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
canvas.paste(mask, (CENTER[0] - mask.width // 2, CENTER[1] - mask.height // 2), mask)

# give it a soft contact shadow so it reads as sitting on the face
shadow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
tint = Image.new("RGBA", mask.size, (90, 50, 20, 70))
shadow.paste(tint, (CENTER[0] - mask.width // 2, CENTER[1] - mask.height // 2 + 4), mask)
from PIL import ImageFilter  # noqa: E402

shadow = shadow.filter(ImageFilter.GaussianBlur(4))
out = Image.alpha_composite(shadow, canvas)

out.save(layers_dir / "privacy.png")
print(f"privacy.png {out.size} {(layers_dir / 'privacy.png').stat().st_size // 1024} KB")