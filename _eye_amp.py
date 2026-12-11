from PIL import Image
base = Image.open("skin-pack/layers/base.png").convert("RGBA")
eyes = Image.open("skin-pack/layers/eyes.png").convert("RGBA")
box=266.68
def tile(dx,dy,crop):
    e=Image.new("RGBA",eyes.size,(0,0,0,0)); e.alpha_composite(eyes,(int(round(dx)),int(round(dy))))
    c=base.copy(); c.alpha_composite(e)
    t=c.crop(crop); return t.convert("RGBa").resize((t.width*9,t.height*9),Image.LANCZOS).convert("RGBA")
rows=[]
for f,label in [(0.020,"0.020"),(0.014,"0.014"),(0.010,"0.010")]:
    gx=f*box
    a=tile(-gx,0,(175,160,255,215)); b=tile(gx,0,(270,160,350,215))
    W,H=a.size
    row=Image.new("RGB",(W*2,H),(255,255,255)); row.paste(a,(0,0)); row.paste(b,(W,0)); rows.append((label,row))
W,H=rows[0][1].size
out=Image.new("RGB",(W,H*len(rows)),(255,255,255))
for i,(l,r) in enumerate(rows): out.paste(r,(0,i*H))
out.save("../_eye-amp-test.png"); print(out.size)
