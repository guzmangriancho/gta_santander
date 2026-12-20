from pathlib import Path
import collections, difflib, json, re, unicodedata, sys
R=Path(__file__).resolve().parent.parent
C=json.loads((R/'edit/timeline.json').read_text()); FPS=C['fps']
def norm(s): return re.sub(r'\W','',unicodedata.normalize('NFD',s.lower()).encode('ascii','ignore').decode())
def read(f,offset=0):
 return [(x['text'],x['start']+offset,x['end']+offset) for x in json.loads((R/'voz'/f'{f}.words.json').read_text())]
parts=[]
a=read('01'); a=a[:22]+read('pick01',6.4)+read('tail01',7.20);parts.append(a)
a=read('02');j=next(i for i in range(len(a)-1) if a[i][0]=='di' and a[i+1][0]=='que');a[j:j+2]=[('dique',a[j][1],a[j+1][2])];parts.append(a)
a=read('03');j=next(i for i,q in enumerate(a) if 'tenías' in q[0]); _,l,h=a[j];a[j:j+1]=[('lo',l,l+.105),('tenías',l+.105,h)];parts.append(a)
a=read('04');a=[q for q in a if q[1]<7.6]+read('tail04',7.1);j=next(i for i,q in enumerate(a) if q[0]=='tudas');_,l,h=a[j];a[j:j+1]=[('tú',l,l+.09),('das',l+.09,h)];parts.append(a)
chunks=(R/'edit/locutado-en-lineas.txt').read_text().strip().split('\n\n'); all_groups=[]
for pi,(ss,raw,off) in enumerate(zip(chunks,parts,C['voice'])):
 gs=[x.strip().split() for x in ss.splitlines() if x.strip()]; exp=[w for g in gs for w in g]; codes=difflib.SequenceMatcher(None,[norm(w) for w in exp],[norm(q[0]) for q in raw],autojunk=False).get_opcodes(); align=[None]*len(exp)
 for tag,i,j,k,l in codes:
  if tag=='equal' or (tag=='replace' and j-i==l-k):
   for ii,kk in zip(range(i,j),range(k,l)):align[ii]=raw[kk][1:]
  elif tag=='replace':
   start,stop=raw[k][1],raw[l-1][2]
   for ii in range(i,j):align[ii]=(start+(stop-start)*(ii-i)/(j-i),start+(stop-start)*(ii+1-i)/(j-i))
  elif tag=='delete':
   start=raw[k-1][2] if k>0 else .02;stop=raw[k][1] if k<len(raw) else start+.3
   for ii in range(i,j):align[ii]=(start+(stop-start)*(ii-i)/(j-i),start+(stop-start)*(ii+1-i)/(j-i))
 p=0
 for gs0 in gs:
  nn=[]
  for word in gs0:
   l,h=align[p]; nn.append((word,l+off,max(l+.08,h)+off));p+=1
  all_groups.append(nn)
(R/'subs/alineacion.json').write_text(json.dumps(all_groups,indent=2,ensure_ascii=False)+'\n')
ass='''[Script Info]
Title: Gamazo, el barco que hacía de puerta
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2
ScaledBorderAndShadow: yes
YCbCr Matrix: TV.709

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Voz,Noto Sans Display,47,&H00E1F4FA,&H006DC4F3,&H00121716,&H00000000,-1,0,0,0,100,100,0,0,1,4,0,2,70,70,237,1
Style: Contador,P052,198,&H00DDF3FC,&H00DDF3FC,&H00352622,&H00000000,-1,0,0,0,100,100,0,0,1,2,0,5,20,20,0,1
Style: Titulo,Noto Sans Display,48,&H00DDF3FC,&H00DDF3FC,&H00352622,&H00000000,-1,0,0,0,100,100,5,0,1,2,0,5,20,20,0,1
Style: Creditos,Noto Sans Display,25,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,1,0,1,0,0,2,40,40,42,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
'''
lines=[]
def stamp(sec):
 n=max(0,round(100*sec));return f'{n//360000}:{(n//6000)%60:02}:{(n//100)%60:02}.{n%100:02}'
def event(start,end,text,style='Voz',layer=0):
 if end-start<0.009:return
 lines.append(f'Dialogue: {layer},{stamp(start)},{stamp(end)},{style},,0,0,0,,{text}')
for gi,grp in enumerate(all_groups):
 gs=grp[0][1]; ge=min(grp[-1][2]+.18,all_groups[gi+1][0][1] if gi+1<len(all_groups) else grp[-1][2]+.18)
 pts=sorted({gs,ge}|{x for _,a,b in grp for x in (a,b) if gs<=x<=ge});
 for a,b in zip(pts,pts[1:]):
  m=(a+b)*.5; hits=[i for i,(_,x,y) in enumerate(grp) if x<=m<y]; hot=hits[-1] if hits else -1
  txt=' '.join(r'{\c&H6CC9F7&}'+w+r'{\c&HE1F4FA&}' if i==hot else w for i,(w,_,_) in enumerate(grp));event(a,b,txt)
# All integer years have genuine timeline frames. Add extra dwell only at the ends.
first=round(6.90*FPS); last=round(14.25*FPS); years=list(range(2026,1908,-1)); N=last-first
hold=[1]*len(years)
weights=[]
for j in range(len(years)):
 edge=min(j,len(years)-1-j); weights.append(max(0.,(19-edge)/19)**1.7)
for _ in range(N-len(years)):
 k=max(range(len(years)),key=lambda j:weights[j]/hold[j]); hold[k]+=1
n=first
for y,d in zip(years,hold):
 event(n/FPS,(n+d)/FPS,r'{\pos(540,876)}'+str(y),'Contador',1); n+=d
assert n==last
end_year=16.30
fx=r'{\pos(540,876)\fad(0,760)}'
event(n/FPS,end_year,fx+'1908','Contador',1)
event(n/FPS,end_year,r'{\pos(540,1065)\fad(160,760)}EL BARCO QUE HACÍA DE PUERTA','Titulo',1)
event(3.93,6.78,'IGN / SCNE · Catastro · colaboradores de OpenStreetMap','Creditos',0)
event(54.1,55.7,r'{\pos(540,876)\fs108\fad(340,450)}2026','Contador',1)
(R/'subs/Gamazo.ass').write_text(ass+'\n'.join(lines)+'\n')
print('ASS',len(lines),'intervals;',len(years),'distinct years before 1908')
