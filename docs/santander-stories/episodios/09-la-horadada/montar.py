import math,subprocess,json,numpy as np
from pathlib import Path
from PIL import Image,ImageFont,ImageEnhance,ImageFilter,ImageDraw
EP=Path(__file__).resolve().parent; ROOT=EP/'salida'; work=EP; raw=ROOT/'tomas'; plates=ROOT/'placas'; save=ROOT/'EP09-La-Horadada-FHD.mp4'; plan=json.loads((work/'plan.json').read_text()); W,H=1080,1920; fps=18
if not (work/'native/EP08-ultimo-nativo.png').is_file():
    raise SystemExit('Falta native/EP08-ultimo-nativo.png. Añade el cuadro inicial del paquete privado; consulta README.md.')
if not (ROOT/'mezcla.wav').is_file():
    raise SystemExit('Falta mezcla.wav. Ejecuta mezclar.py con las locuciones del paquete privado; consulta README.md.')
anchor=Image.open(work/'native/EP08-ultimo-nativo.png').resize((W,H),Image.Resampling.LANCZOS).convert('RGB')
p052='/usr/share/fonts/opentype/urw-base35/P052-Bold.otf'; sans='/usr/share/fonts/truetype/noto/NotoSansDisplay-Bold.ttf'; thin='/usr/share/fonts/truetype/noto/NotoSansDisplay-Regular.ttf'; font=ImageFont.truetype(p052,207); small=ImageFont.truetype(thin,21)
letter=lambda x: (x[0].upper()+x[1:]) if x else x
ass_head='''[Script Info]
ScriptType: v4.00+
PlayResX: 360
PlayResY: 640
WrapStyle: 2
ScaledBorderAndShadow: yes
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Base,Noto Sans Display,15,&H00E5F0F5,&H00E5F0F5,&H001D2225,&H00000000,-1,0,0,0,100,100,0,0,1,1.2,0,2,18,18,104,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
'''
fix={'baía.':'bahía.','hebro':'Ebro','Torre,':'Torre','torre,':'Torre','torre':'Torre','bikinis,':'Bikinis,','magdalena,':'Magdalena,','Bahía.':'bahía.'}
timelines=json.loads((ROOT/'placement.json').read_text()); lines=[]
def ts(s):
 q=int(round(max(s,0)*100));h,q=divmod(q,360000);m,q=divmod(q,6000);s,q=divmod(q,100);return f'{h}:{m:02}:{s:02}.{q:02}'
def ass(s,e,t):
 if e-s>=.018: lines.append(f'Dialogue: 0,{ts(s)},{ts(e)},Base,,0,0,0,,{t}')
font_sub=ImageFont.truetype(sans,15)
for off,j,dur in timelines:
 words=[w for w in json.loads((work/'alineacion'/f'{j:02}.json').read_text()) if w['start']<dur-.07 and w['end']<dur-.06 and w['end']>w['start']]
 words=[{**w,'text':fix.get(w['text'].strip(),w['text'].strip())} for w in words]
 if j==7:
  for w in words:
   if w['text']=='y': w.update(start=3.59,text='Y')
   if w['text']=='peña': w.update(text='peña.')
   if w['text']=='el': w.update(start=4.96,text='el')
 group=[]; allgroups=[]
 for w in words:
  candidate=' '.join([x['text'] for x in group]+[w['text']]); past=(group and (font_sub.getlength(candidate)>310 or w['start']-group[-1]['end']>.58 or group[-1]['text'].endswith('.')))
  if past: allgroups.append(group); group=[]
  group.append(w)
 if group:allgroups.append(group)
 for g in allgroups:
  prev=g[0]['start']
  for i,w in enumerate(g):
   neutral=' '.join(y['text'] for y in g)
   if w['start']>prev+.03: ass(off+prev,off+w['start'],neutral)
   tt=' '.join(('{\\c&H005ACDEF&}'+y['text']+'{\\c&H00E5F0F5&}') if i==k else y['text'] for k,y in enumerate(g))
   end=min(w['end'],g[i+1]['start'] if i+1<len(g) else w['end'])
   ass(off+w['start'],off+end,tt);prev=end
  ass(off+prev,off+min(dur,prev+.095),' '.join(w['text'] for w in g))
assfile=ROOT/'subtitulo.ass'; assfile.write_text(ass_head+'\n'.join(lines),encoding='utf-8')
flow={x['id']:x for x in plan}; styles={ 'arco':.34,'proa':.83,'reliquias':.81,'llega':.73,'golpe':.69,'boca':.42,'entra_mar':.26,'rompe':.23,'cede':.23 }
yr=[]
for i in range(22):
 frac=i/21.; yr.append(round(49.01*fps+2.02*fps*(.35*frac+.65*(.5-.5*math.cos(math.pi*frac)))))
for i in range(1,len(yr)):yr[i]=max(yr[i],yr[i-1]+1)
def clip(v):return max(0,min(1,v))
def ss(v):v=clip(v);return v*v*(3-2*v)
def grade(im,k):
 if k<=0:return im
 gray=ImageEnhance.Color(im).enhance(1-.43*k)
 warm=Image.new('RGB',im.size,(126,104,67))
 return Image.blend(gray,warm,.11*k)
def stamped(im,text,opacity):
 a=Image.new('RGBA',im.size);d=ImageDraw.Draw(a);d.text((540,918),text,fill=(246,237,213,int(242*opacity)),font=font,anchor='mm',stroke_width=0);return Image.alpha_composite(im.convert('RGBA'),a).convert('RGB')
def credit(im):
 d=ImageDraw.Draw(im);d.text((21,1902),'Relieve: IGN · PNOA',font=small,fill=(252,253,250),anchor='ls');return im
def plate_motion(p,i,n):
 img=Image.open(plates/p['id']/'0000.jpg').convert('RGB');u=i/max(1,n-1)
 zoom=1.014+(0.27*max(0,1-i/5.) if p['id'].startswith('subida') else 0.12*max(0,1-i/5.))+.035*u
 dx=(W*(1-1/zoom))*.5;dy=(H*(1-1/zoom))*.5
 if p['id']=='bahia':dx*=.2+1.4*u;dy*=.52+.75*u
 img=img.transform((W,H),Image.Transform.EXTENT,(dx,dy,dx+W/zoom,dy+H/zoom),Image.Resampling.BICUBIC)
 blur=max(0,2.6*(1-i/3.));return img.filter(ImageFilter.GaussianBlur(blur*3)) if blur else img
cmd=['ffmpeg','-y','-hide_banner','-loglevel','error','-thread_queue_size','128','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(fps),'-i','-','-i',str(ROOT/'mezcla.wav'),'-vf',f'fps=24,ass={assfile},format=yuv420p','-c:v','libx264','-preset','veryfast','-b:v','1950k','-maxrate','2170k','-bufsize','3100k','-profile:v','high','-threads','2','-c:a','aac','-b:a','160k','-ar','48000','-movflags','+faststart','-shortest',str(save)]
idx=0; storm_ref=Image.open(raw/'cede'/'0098.jpg').convert('RGB')
with subprocess.Popen(cmd,stdin=subprocess.PIPE) as proc:
 for _ in range(10):proc.stdin.write(anchor.tobytes());idx+=1
 for p in plan:
  k=p['id']; count=round(p['secs']*fps)
  for i in range(count):
   if p['type']=='flight': im=credit(plate_motion(p,i,count))
   else:
    im=Image.open(raw/k/f'{i:04}.jpg').convert('RGB'); factor=styles.get(k,0)
    if k=='arco':factor*=ss(i/24.)
    im=grade(im,factor)
    if k=='baliza' and i<16:
     a=ss(i/15.); im=Image.blend(storm_ref,im,a)
   j=max([j for j,idx_start in enumerate(yr) if idx>=idx_start],default=-1)
   if j>=0 and idx<54.2*fps:
    power=min(1.,(idx-yr[0]+1)/3.)*(1-ss((idx/fps-53.57)/.63))
    im=stamped(im,str(2026-j),power)
   proc.stdin.write(im.tobytes());idx+=1
 proc.stdin.close(); code=proc.wait()
 if code: raise SystemExit(code)
print(save,idx,save.stat().st_size)
