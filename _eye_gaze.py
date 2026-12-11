from PIL import Image
base = Image.open("skin-pack/layers/base.png").convert("RGBA")
eyes = Image.open("skin-pack/layers/eyes.png").convert("RGBA")
box = 266.68
gx = 0.02*box   # canvas px at gaze 1.0
gy = 0.011*box  # layer px shift is in box space too
cases = [(-gx,0,"gazeL"),(gx,0,"gazeR"),(0,-gy,"gazeU"),(-gx,-gy,"LU"),(gx,-gy,"RU")]
tiles=[]
for dx,dy,name in cases:
    e = Image.new("RGBA", eyes.size, (0,0,0,0))
    e.alpha_composite(eyes, (int(round(dx)), int(round(dy))))
    c = base.copy(); c.alpha_composite(e)
    t = c.crop((150,150,352,215))
    t = t.convert("RGBa").resize((t.width*4,t.height*4), Image.LANCZOS).convert("RGBA")
    tiles.append((name,t))
W = tiles[0][1].width; H = tiles[0][1].height
out = Image.new("RGB",(W*len(tiles), H),(255,255,255))
for i,(n,t) in enumerate(tiles):
    out.paste(t,(i*W,0))
out.save("../_eye-gaze-test.png")
print("dx",round(gx,2),"dy",round(gy,2),"wrote",out.size)
