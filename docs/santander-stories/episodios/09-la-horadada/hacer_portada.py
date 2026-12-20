from PIL import Image, ImageDraw, ImageFont, ImageEnhance, ImageFilter
from pathlib import Path
import numpy as np
OUT=Path(__file__).resolve().parent/'salida'
p=OUT/'captura-portada/cede/0064.jpg';im=Image.open(p).convert('RGB').resize((1080,1920),Image.Resampling.LANCZOS)
im=ImageEnhance.Contrast(im).enhance(1.06);im=ImageEnhance.Color(im).enhance(.90)
a=np.array(im,dtype=np.float32); y=np.arange(1920)/1920
opacity=.40*np.exp(-((y-.116)/.178)**2)+.32*np.clip((y-.64)/.36,0,1);a=a*(1-opacity[:,None,None]);im=Image.fromarray(np.uint8(np.clip(a,0,255)))
d=ImageDraw.Draw(im); gold='#DCB675'; ivory='#F2E7D2'; m=77; right=1003
roman=ImageFont.truetype('/usr/share/fonts/opentype/urw-base35/P052-Bold.otf',143); sans=ImageFont.truetype('/usr/share/fonts/truetype/noto/NotoSansDisplay-SemiCondensedBold.ttf',36); line=4
def tracked(p,s,font,color,tracking):
 x,y=p
 for c in s:
  d.text((x,y),c,font=font,fill=color,anchor='la');x+=d.textlength(c,font=font)+tracking
tracked((m,277),'SANTANDER STORIES',sans,ivory,4)
d.rectangle((m,341,right,341+line),fill=gold)
tracked((m,364),'AÑOS ATRÁS / 09',sans,gold,3.3)
d.text((m,1288),'La',font=roman,fill=ivory,anchor='la'); d.text((m,1401),'Horadada',font=roman,fill=ivory,anchor='la')
d.rectangle((m,1581,right,1581+line),fill=gold)
deliv=OUT/'portada.jpg';im.save(deliv,quality=95,optimize=True,subsampling=0);im.crop((0,240,1080,1680)).resize((420,560),Image.Resampling.LANCZOS).save(OUT/'portada-recorte.jpg',quality=92)
print(deliv,deliv.stat().st_size)
