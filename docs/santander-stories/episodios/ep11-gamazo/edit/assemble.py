#!/usr/bin/env python3
from pathlib import Path
import argparse, os, json, shutil, subprocess
arg=argparse.ArgumentParser();arg.add_argument('output',type=Path);arg.add_argument('--clean-only',action='store_true');arg.add_argument('--clean',nargs='*');arg.add_argument('--scratch',default='scratch',type=Path);a=arg.parse_args()
R=Path(__file__).resolve().parent.parent
os.chdir(R)
C=json.loads(Path('edit/timeline.json').read_text()); fps=C['fps']; W=C['width']; H=C['height']
base=['ffmpeg','-nostdin','-hide_banner','-loglevel','error','-y','-filter_threads','2','-threads','2']; write=['-c:v','libx264','-threads','2','-preset','fast','-pix_fmt','yuv420p','-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709']
src=Path('tomas-limpias');src.mkdir(exist_ok=True)
q=a.scratch;q.mkdir(exist_ok=True);fonts=Path('fuentes-tipograficas'); fonts.mkdir(exist_ok=True)
fontmap=[('/usr/share/fonts/opentype/urw-base35/P052-Bold.otf','P052-Bold.otf'),('/usr/share/fonts/truetype/noto/NotoSansDisplay-Bold.ttf','NotoSansDisplay-Bold.ttf'),('/usr/share/fonts/truetype/noto/NotoSansDisplay-Regular.ttf','NotoSansDisplay-Regular.ttf')]
for f,n in fontmap:
 if not (fonts/n).exists(): shutil.copy(f,fonts/n)
def run(args):subprocess.run([*base,*args],check=True)
modern='eq=contrast=1.06:brightness=-.018:saturation=.90:gamma=.955,colorbalance=bs=.016:rh=.012:bh=-.013'
period='eq=contrast=1.10:brightness=-.028:saturation=.58:gamma=.99,colorbalance=rs=.027:gs=-.009:bs=-.026:rh=.032:gh=.011:bh=-.041,noise=alls=3:allf=t+u:all_seed=421'
transition="eq=contrast='1.06+.038*min(1,t/3.4)':saturation='.90-.29*min(1,t/3.4)':brightness=-.018:gamma=.962:eval=frame,colorbalance=rs=.015:bh=-.022"
return_look="eq=contrast='1.10-.04*min(1,t/3.8)':saturation='.61+.29*min(1,t/3.8)':brightness=-.018:gamma=.955:eval=frame,colorbalance=bs=.013:rh=.014:bh=-.014"
period_names={'entry','gate_set','seat','pump','drain','keel'}
for label,begin,end in C['shots']:
 if a.clean is not None and label not in a.clean:continue
 clean=src/f'{label}.mp4'; count=round(end*fps)-round(begin*fps)
 if not clean.exists():
  shots=Path('tomas',label)
  absent=[s for s in range(count) if not (shots/f'{s:06d}.jpg').is_file()]; assert not absent,(label,absent[:10]);print('Limpiar',label,flush=True)
  run(['-framerate',str(fps),'-start_number','0','-i',str(shots/'%06d.jpg'),'-frames:v',str(count),'-vf',f'scale={W}:{H}:flags=lanczos:in_range=full:out_range=tv:out_color_matrix=bt709,setsar=1,format=yuv420p',*write,'-crf','17',str(clean)])
 if a.clean_only: continue
 mid=q/f'{label}.mp4'; print('Montar',label,flush=True)
 filt=period if label in period_names else modern
 if label=='dock_now':filt=transition
 if label=='ret':filt=return_look
 if label=='pump':filt='eq=contrast=1.11:brightness=-.007:saturation=.72:gamma=1.10,colorbalance=rs=.02:bs=-.019:rh=.035:bh=-.027,noise=alls=3:allf=t+u:all_seed=421'
 if label in {'lift_near','rise','sky','arrive'}:
  spans={'lift_near':[0.], 'rise':[0.,.45,1.05,1.65,2.15], 'sky':[0.], 'arrive':[0.,.45,.95,1.45,2.05]}
  def timing(offset,duration):return '+'.join(f'between(t,{s+offset:.3f},{s+offset+duration:.3f})' for s in spans[label])
  filt+=f",gblur=sigma=5.6:steps=2:enable='{timing(0,.100)}',gblur=sigma=2.3:steps=2:enable='{timing(.101,.073)}'"
 if label=='ancla':filt='null'
 run(['-i',str(clean),'-vf',filt+',setsar=1,format=yuv420p','-an',*write,'-crf','17',str(mid)])
if not a.clean_only:
 length=round(C['shots'][-1][2]*fps); list_file=q/'concat.txt'; list_file.write_text(''.join(f"file '{g}.mp4'\n" for g,*_ in C['shots']))
 run(['-f','concat','-safe','1','-i',str(list_file),'-i','edit/mezcla.wav','-map','0:v:0','-map','1:a:0','-filter_complex_threads','2','-vf',"ass=subs/Gamazo.ass:fontsdir=fuentes-tipograficas,setsar=1",'-r',str(fps),'-frames:v',str(length),*write,'-crf','25','-c:a','aac','-b:a','144k','-metadata','title=Santander Stories 11 | El barco que hacía de puerta [borrador privado]','-map_metadata','-1','-movflags','+faststart',str(a.output.resolve())])
 print('Exportados',length,'cuadros')
