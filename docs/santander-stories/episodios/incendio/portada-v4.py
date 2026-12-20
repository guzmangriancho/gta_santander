from PIL import Image,ImageDraw,ImageFont,ImageEnhance
from pathlib import Path
import sys
R=Path(__file__).resolve().parent
im=Image.open(sys.argv[1]).convert('RGB'); assert im.size==(1080,1920),im.size; W,H=im.size
im=ImageEnhance.Contrast(im).enhance(1.24); im=ImageEnhance.Color(im).enhance(.84).convert('RGBA')
a=Image.new('RGBA',im.size);d=ImageDraw.Draw(a)
for y in range(H):
 m=int(164*max(0,(y-1050)/870)**1.18+98*max(0,(540-y)/540)**2)
 d.line((0,y,W,y),fill=(15,13,12,m))
im=Image.alpha_composite(im,a); d=ImageDraw.Draw(im)
F=R/'fonts'; serif=ImageFont.truetype(str(F/'P052-Bold.otf'),136); sub=ImageFont.truetype(str(F/'NotoSansDisplay-Bold.ttf'),36); mini=ImageFont.truetype(str(F/'NotoSansDisplay-Regular.ttf'),31)
cream=(248,239,218,255); gold=(236,181,110,255)
# Same left grid and full-width gold rules as the published 03/04 covers.
LEFT,RIGHT=82,978
cream=(248,239,218,255); gold=(236,192,122,255)
edge=(25,20,18,225)
meta=ImageFont.truetype(str(F/'NotoSansDisplay-Bold.ttf'),30)
def tracked(s,font,y,sp,c):
 x=LEFT
 for z in s:
  d.text((round(x),y),z,font=font,fill=c,anchor='lm',stroke_width=1,stroke_fill=edge)
  x+=font.getlength(z)+sp
for y in (424,1520): d.line((LEFT,y,RIGHT,y),fill=gold,width=2)
tracked('SANTANDER STORIES',meta,460,4,cream)
tracked('AÑOS ATRÁS  /  10',meta,509,4,gold)
for text,y in [('El gran',1250),('incendio',1376)]:
 x=LEFT-serif.getbbox(text,anchor='ls',stroke_width=2)[0]
 d.text((x,y+66),text,font=serif,fill=cream,anchor='ls',stroke_width=2,stroke_fill=edge)
tracked('SANTANDER · 1941',meta,1562,4,gold)
im.convert('RGB').save(sys.argv[2],quality=94,subsampling=0,optimize=True)
