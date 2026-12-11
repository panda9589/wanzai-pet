from PIL import Image
import os
base = Image.open("skin-pack/layers/base.png").convert("RGBA")
eyes = Image.open("skin-pack/layers/eyes.png").convert("RGBA")
print("size", base.size, eyes.size)
# eye band on 1536 art scaled to 512? find alpha bbox of eyes
print("eyes bbox", eyes.getchannel("A").getbbox())
# compose
comp = base.copy()
comp.alpha_composite(eyes)
# crop right eye region: use eyes bbox halves
bb = eyes.getchannel("A").getbbox()
cx = (bb[0]+bb[2])//2
right = comp.crop((cx-10, bb[1]-30, bb[2]+40, bb[3]+30))
right = right.resize((right.width*4, right.height*4), Image.LANCZOS)
right.save("../_eye-right-zoom.png")
only = eyes.crop((cx-10, bb[1]-30, bb[2]+40, bb[3]+30))
only = only.resize((only.width*4, only.height*4), Image.LANCZOS)
bg = Image.new("RGBA", only.size, (255,255,255,255))
bg.alpha_composite(only)
bg.save("../_eye-right-layer.png")
print("wrote")
