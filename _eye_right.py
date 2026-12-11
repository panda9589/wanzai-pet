from PIL import Image
base = Image.open("skin-pack/layers/base.png").convert("RGBA")
eyes = Image.open("skin-pack/layers/eyes.png").convert("RGBA")
pris = Image.open("skin-pack/layers/base-eyes-intact.png").convert("RGBA")
comp=base.copy(); comp.alpha_composite(eyes)
crop=(262,158,340,212)
tiles=[]
for img,lbl in [(pris,"original"),(base,"body only"),(comp,"body+eyes")]:
    t=img.crop(crop); tiles.append(t.convert("RGBa").resize((t.width*10,t.height*10),Image.LANCZOS).convert("RGB"))
W,H=tiles[0].size
out=Image.new("RGB",(W*3,H),(255,255,255))
for i,t in enumerate(tiles): out.paste(t,(i*W,0))
out.save("../_eye-right-inspect.png"); print(out.size)
