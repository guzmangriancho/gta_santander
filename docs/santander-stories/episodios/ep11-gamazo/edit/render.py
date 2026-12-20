#!/usr/bin/env python3
from pathlib import Path
import argparse, json, os, shutil, subprocess
p=argparse.ArgumentParser(); p.add_argument('map',type=Path);p.add_argument('engine',type=Path);p.add_argument('shot',nargs='+');p.add_argument('--take',type=int);p.add_argument('--renderer',default='gl_compatibility');p.add_argument('--width',default=432,type=int);p.add_argument('--shadows',default=1,type=int);p.add_argument('--threads',default=2,type=int);p.add_argument('--from-frame',default=0,type=int);p.add_argument('--max-new',default=150,type=int);args=p.parse_args()
root=Path(__file__).resolve().parent.parent
conf=json.loads((root/'edit/timeline.json').read_text());fps=conf['fps']
for g in ['GamazoSet','GamazoCapture','GamazoCuts','GamazoShore']:
 target=args.map/'game/scripts/tests'/(g+'.gd')
 source=root/(g+'.gd')
 if source.is_file(): shutil.copyfile(source,target)
 else: assert target.is_file(),f'Falta {target}'
logs=root/'actas';logs.mkdir(exist_ok=True)
budget=args.max_new
for name, start, end in conf['shots']:
 if name not in args.shot and 'all' not in args.shot: continue
 d=root/'tomas'/name;d.mkdir(exist_ok=True,parents=True)
 length=round(end*fps)-round(start*fps); offset=round(start*fps)/fps
 numbers=[i for i in range(args.from_frame,length) if not (d/f'{i:06d}.jpg').exists()]
 if not numbers: continue
 beg=numbers[0]; missing=next((n for n in range(beg,length) if (d/f'{n:06d}.jpg').exists()),length)-beg
 count=min(missing,budget,args.take if args.take is not None else budget)
 if count<=0: break
 log=logs/f'{name}-{beg:04d}-{count:04d}.log'
 e=os.environ.copy();e.update(OUT=str(d),W=str(args.width),LP_NUM_THREADS=str(args.threads),SHADOWS=str(args.shadows),TEX='0',MESA_SHADER_CACHE_DIR=str(root/'mesa'))
 cmd=['xvfb-run','-a',str(args.engine),'--path',str(args.map/'game'),'--resolution','96x160','--audio-driver','Dummy','--rendering-method',args.renderer,'--script','res://scripts/tests/GamazoCapture.gd','--',name,str(beg),str(count),str(offset),str(fps)]
 print(name,beg,count,flush=True)
 try:
  with log.open('w') as f: subprocess.run(cmd,env=e,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=112)
 except Exception:
  print(log.read_text()[-4000:]); raise
 complete=sum((d/f'{i:06d}.jpg').is_file() for i in range(length));print(f'{name} {complete}/{length}',flush=True)
 budget-=count
 if budget==0: break
