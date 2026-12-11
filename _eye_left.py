from PIL import Image
base = Image.open("skin-pack/layers/base.png").convert("RGBA")
eyes = Image.open("skin-pack/layers/eyes.png").convert("RGBA")
pris = Image.open("skin-pack/layers/base-eyes-intact.png").convert("RGBA")
box=266.68; gx=0.02*box
def comp(dx,dy,src):
    e=Image.new("RGBA",src.size,(0,0,0,0)); e.alpha_composite(src,(int(round(dx)),int(round(dy))))
    c=base.copy(); c.alpha_composite(e); return c
tiles=[]
for dx,dy,lbl in [(0,0,"rest"),(-gx,0,"gazeL"),(gx,0,"gazeR")]:
    c=comp(dx,dy,eyes)
    t=c.crop((175,160,255,215)); t=t.convert("RGBa").resize((t.width*9,t.height*9),Image.LANCZOS).convert("RGBA")
    tiles.append((lbl,t))
p=pris.crop((175,160,255,215)); p=p.convert("RGBa").resize((p.width*9,p.height*9),Image.LANCZOS).convert("RGBA")
tiles.append(("original",p))
W,H=tiles[0][1].size
out=Image.new("RGB",(W*len(tiles),H),(255,255,255))
for i,(l,t) in enumerate(tiles): out.paste(t,(i*W,0))
out.save("../_eye-left-zoom9.png"); print(out.size)
