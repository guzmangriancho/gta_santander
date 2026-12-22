"""Santander City Hall, revised plaza elevation. Procedural geometry from visual references.
Run from a checkout on workstation with numpy, shapely >= 2.1 and Pillow.
Does not modify the repository, collision, Catastro data, zones or catalog.
"""
from pathlib import Path
import argparse, importlib.util, json, math
import numpy as np
from shapely import constrained_delaunay_triangles, union_all
from shapely.geometry import Polygon, box
from shapely.geometry.polygon import orient
from PIL import Image, ImageDraw, ImageFont

_spec = importlib.util.spec_from_file_location('ayuntamiento_base', Path(__file__).with_name('ayuntamiento-base.py'))
b = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(b)

M = {
 'ashlar': ('e2d4b5',.90,0,'ashlar'), 'granite': ('bbb8ad',.88,0,'granite'),
 'moulding': ('e9dfc5',.83,0,None), 'shaft': ('d6cbb7',.87,0,None),
 'recess': ('ada391',.91,0,None), 'shadow': ('383738',.85,0,None),
 'glass': ('5f7884',.32,.14,None), 'glass_low': ('334953',.40,.11,None),
 'timber': ('ddd9c9',.69,0,None), 'iron': ('252728',.68,.18,None),
 'roof': ('565c61',.88,0,None), 'dial': ('e7dbc3',.83,0,None),
 'flagred':('ac3029',.76,0,None),'flagyellow':('e3b02d',.75,0,None),
 'inscription':('ffffff',.95,0,'letters'),
}
b.MATS.update(M)

def texture_maps():
 rng=np.random.default_rng(1910); out={}
 for key,s in [('ashlar',1.2),('granite',2.35)]:
  im=Image.new('RGB',(512,512)); d=ImageDraw.Draw(im)
  for j in range(8):
   for i in range(-1,6):
    q=230+int(rng.integers(-3,4))*s; q=int(q)
    x=i*128+(j%2)*64; y=j*64
    d.rectangle((x,y,x+127,y+63),fill=(q,q,q)); d.line((x,y,x+127,y),fill=(q-12,q-12,q-12),width=2)
    d.line((x,y+2,x+127,y+2),fill=(q+7,q+7,q+7),width=1); d.line((x,y,x,y+63),fill=(q-9,q-9,q-9),width=1)
  ar=np.asarray(im).astype(np.int16)+rng.normal(0,1.1,(512,512,1)).astype(np.int16)
  out[key]=Image.fromarray(np.uint8(np.clip(ar,0,255)))
 im=Image.new('RGB',(640,116),(224,212,182)); d=ImageDraw.Draw(im)
 pf=Path('/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf')
 font=ImageFont.truetype(str(pf),41) if pf.exists() else ImageFont.load_default()
 d.text((320,58),'C A S A   C O N S I S T O R I A L',font=font,anchor='mm',fill=(52,48,42));out['letters']=im
 return out

def build():
 a=b.Mesh(); parts,_=b.cad_parts()
 _,P,Q,N,_,roof=b.front_edge(parts)
 U=b.norm(Q-P); V=N[[0,2]]; base=min(y for _,y,_,_ in parts); roof=float(roof)
 w=40.12; X0=.35; X1=w-.3
 def loc(x,y,z):
  vv=P+U*x+V*z
  return (float(vv[0]),float(y+base),float(vv[1]))
 def poly(mat,shape,z,textured=True):
  if shape.is_empty:return
  for t in constrained_delaunay_triangles(shape).geoms:
   xy=list(t.exterior.coords)[:3]
   a.face(mat,[loc(x,y,z) for x,y in xy],[(x/4.8,-y/3.4) for x,y in xy] if textured else None,normal=N)
 def beam(mat,x1,y1,z1,x2,y2,z2,width,depth=None):
  a.beam(mat,loc(x1,y1,z1),loc(x2,y2,z2),width,depth)
 def solid(mat,x,y,z,wx,hy,dz):
  # z axis points out towards the plaza. Use tangential/inward corners to preserve local orientation.
  q=[loc(x+i*wx/2,y+j*hy/2,z+k*dz/2) for i,j,k in ((-1,-1,-1),(1,-1,-1),(1,-1,1),(-1,1,1),(-1,1,-1),(1,1,-1),(1,1,1),(-1,-1,1))]
  # Derive outward orientation from the solid center to keep all exterior faces culled correctly.
  ctr=np.array(loc(x,y,z))
  for f in ((0,1,2,7),(4,3,6,5),(0,4,5,1),(7,2,6,3),(1,5,6,2),(0,7,3,4)):
   pts=[q[i] for i in f]; normal=b.norm(np.mean(np.array(pts),axis=0)-ctr)
   a.face(mat,pts,normal=normal)
 def disc(mat,x,y,z,r,n=40): a.disc(mat,loc(x,y,z),r,N,n)
 def ring(mat,x,y,z,r,w0,first=0,last=math.tau):
  for i in range(24):
   s=first+(last-first)*i/24; e=first+(last-first)*(i+1)/24
   beam(mat,x+r*math.cos(s),y+r*math.sin(s),z,x+r*math.cos(e),y+r*math.sin(e),z,w0,w0*.62)
 def framed(x,y,w0,h,z,kind='rect',portal=False,rise=None):
  h0=h-(rise if rise is not None else w0*.5) if kind=='arch' else h
  rx=w0*.5; ry=h-h0
  if kind=='arch':
   xy=[(x-rx,y),(x+rx,y),(x+rx,y+h0)]+[(x+rx*math.cos(i*math.pi/20),y+h0+ry*math.sin(i*math.pi/20)) for i in range(1,21)]
  else:xy=[(x-rx,y),(x+rx,y),(x+rx,y+h),(x-rx,y+h)]
  opening=Polygon(xy)
  zb=z-.19 if not portal else z-.42
  poly('iron' if portal else 'glass_low',opening,zb)
  if not portal:
   glazing=opening.intersection(box(x-rx+.09,y+.09,x+.18*rx,y+h-.10))
   if not glazing.is_empty:poly('glass',glazing,zb+.018)
  for (lx,ly),(qx,qy) in zip(xy,xy[1:]+xy[:1]):
   # shadowed reveal from the cut face to glazing.
   a.face('recess',[loc(lx,ly,z),loc(qx,qy,z),loc(qx,qy,zb),loc(lx,ly,zb)])
   a.face('recess',[loc(lx,ly,zb),loc(qx,qy,zb),loc(qx,qy,z),loc(lx,ly,z)])
   if (lx,ly)==xy[0] and (qx,qy)==xy[1]:continue
   beam('moulding',lx,ly,z+.035,qx,qy,z+.035,.18 if portal else .115,.235 if portal else .14)
   if kind=='arch' and not portal and ly>=y+h0 and qy>=y+h0:
    beam('shaft',lx+(lx-x)*.14,ly+(ly-y-h0)*.19,z+.022,qx+(qx-x)*.14,qy+(qy-y-h0)*.19,z+.022,.10,.08)
   if portal and ly>=y+h0 and qy>=y+h0:
    beam('granite',lx+(lx-x)*.08,ly+(ly-y-h0)*.29,z+.002,qx+(qx-x)*.08,qy+(qy-y-h0)*.29,z+.002,.26,.14)
  if not portal:
   solid('moulding',x,y-.055,z+.08,w0+.33,.135,.30)
   if kind=='rect':
    solid('shaft',x,y+h+.09,z+.10,w0+.33,.18,.25)
    solid('moulding',x,y+h+.185,z+.13,w0+.61,.10,.27)
    for sx in (-1,1):
     solid('moulding',x+sx*(rx+.18),y+h-.12,z+.075,.24,.23,.15)
     for k in range(2):disc('shaft',x+sx*(rx+.15+k*.045),y+h-.22+k*.12,z+.16,.08)
   beam('timber',x,y+.07,zb+.044,x,y+h-.08,zb+.044,.045,.044)
   beam('timber',x-rx+.06,y+h*.50,zb+.044,x+rx-.06,y+h*.50,zb+.044,.045,.048)
  else:
   solid('granite',x,y+.045,zb-.01,w0,.09,.58)
   for i in range(15):
    px=x+rx*(i/7.-1.0)*.94
    beam('shadow',px,y+.12,zb+.027,px,y+h0+.65*ry*math.sqrt(max(0,1-((px-x)/rx)**2)),zb+.027,.075,.059)
   for mid in (y+.55,y+1.35,y+2.45):
    beam('shadow',x-rx+.1,mid,zb+.035,x+rx-.1,mid,zb+.035,.065,.044)
  return opening

 # Retain Catastro shell to the sides and rear. Its plaza sill and roof are replaced.
 for pid,y0,h,shape in parts:
  ring_pts=list(orient(shape,sign=1.).exterior.coords); y1=y0+h
  for A,B in zip(ring_pts,ring_pts[1:]):
   pa,pb=np.array(A),np.array(B); d=pb-pa
   if np.linalg.norm(d)<.06:continue
   local_x=[float((p-P)@U) for p in (pa,pb)]
   local_z=[float((p-P)@V) for p in (pa,pb)]
   n=b.norm(np.array([d[1],0,-d[0]]))
   if min(local_x)>-.25 and max(local_x)<40.25 and min(local_z)>-1.2 and np.dot(n,N)>.93:continue
   a.face('ashlar',[(pa[0],y0,pa[1]),(pb[0],y0,pb[1]),(pb[0],y1,pb[1]),(pa[0],y1,pa[1])],normal=n)
  a.polygon('roof',shape,y1-.04)

 # Five real bays: outer pavilions, three-window wings, and central triplet.
 wings=[7.7,10.45,13.2,26.7,29.45,32.2]; center=[17.35,20.05,22.75]; ends=[3.05,36.9]
 bounds=[(X0,5.62,1.36),(5.62,15.65,1.13),(15.65,24.85,1.45),(24.85,34.65,1.13),(34.65,X1,1.36)]
 for left,right,z in bounds:
  low=[]; high=[]
  if left==15.65:
   low.append(framed(20.05,.10,5.45,4.35,z+.14,'arch',True,rise=.76))
   for x in center:
    high.append(framed(x,6.2,1.72,3.32,z,'arch',rise=.86))
    high.append(framed(x,11.28,1.43,2.15,z))
  elif left<1 or left>34:
   x=ends[0] if left<1 else ends[1]
   low.append(framed(x,1.02,1.98,3.17,z,'arch',rise=.75))
   high.append(framed(x,6.2,1.55,3.42,z,'arch',rise=.82))
   high.append(framed(x,10.78,2.07,2.56,z))
  else:
   for x in [p for p in wings if left<p<right]:
    low.append(framed(x,1.02,1.86,3.65,z,'arch',rise=.9))
    high.append(framed(x,6.19,1.62,3.30,z))
    high.append(framed(x,11.15,1.46,2.18,z))
  poly('granite',box(left,0,right,5.27).difference(union_all(low)),z)
  poly('ashlar',box(left,5.27,right,15.5).difference(union_all(high)),z)
  # Shadowed rustication strips stop at real holes, instead of drawing fake windows on the wall.
  for iy in range(12):
   y=.33+iy*.41
   s=box(left,y,right,y+.043).difference(union_all([p.buffer(.14) for p in low]))
   poly('recess',s,z+.006)
  for y0,thick,dep,mt in ((.52,.17,.14,'shaft'),(4.95,.12,.22,'moulding'),(5.35,.29,.37,'shaft'),(5.57,.16,.48,'moulding'),(10.28,.13,.25,'shaft'),(10.44,.12,.32,'moulding'),(14.54,.13,.28,'shaft'),(14.72,.17,.48,'moulding'),(15.06,.23,.55,'moulding')):
   solid(mt,(left+right)/2,y0,z+.10,right-left,thick,dep)
  for xx in np.arange(left+.3,right-.14,.48):
   solid('moulding',xx,14.45,z+.20,.15,.20,.23)
  for xx in np.arange(left+.36,right-.15,.61):
   solid('moulding',xx,5.13,z+.26,.30,.19,.29)

 # Pilasters, ribbed shafts, caps and finials align all three stories.
 for x in [X0+.19,5.62,15.65,24.85,34.65,X1-.14]:
  z=1.48
  solid('shaft',x,7.73,z,.63,15.3,.60)
  for y,width,h in ((.45,.94,.70),(1.05,.79,.21),(5.42,.93,.42),(5.86,.80,.16),(10.35,.85,.23),(14.65,.84,.24),(15.18,1.06,.40)):
   solid('moulding',x,y,z+.14,width,h,.91)
  for yi in np.arange(1.18,5.12,.45):solid('granite',x,yi,z+.12,.82,.35,.73)
  for yr in (5.97,10.68):
   for off in (-.15,.15):solid('moulding',x+off,yr+1.68,z+.34,.071,3.17,.09)
  if x in (15.65,24.85):continue
  A0=np.array(loc(x,15.35,z+.18));a.lathe('moulding',tuple(A0),.56,1.83,[(0,1),(.24,1),(.28,.77),(.36,.67),(.42,.96),(.48,.64),(.64,.62),(.82,.24),(.87,.37),(1,.09)],18)

 # Continuous balustrade atop the two wings; overlaps the bay edges by design.
 for lo,hi in [(5.6,15.66),(24.83,34.84)]:
  solid('shaft',(lo+hi)/2,15.34,1.28,hi-lo,.20,.48)
  solid('moulding',(lo+hi)/2,16.07,1.30,hi-lo,.15,.48)
  for x in np.arange(lo+.27,hi-.06,.32):
   a.lathe('moulding',loc(x,15.43,1.31),.11,.58,[(0,.92),(.18,.9),(.35,.53),(.52,.85),(.68,.61),(.92,.84),(1,.88)],8)
  for x in np.arange(lo+.25,hi,3.14):solid('shaft',x,15.84,1.39,.43,.83,.57)

 # Three balconies use interiors and lips as in the photos. Center floor height = 10.94 m in map coordinates.
 balcony={}
 for x,wx,zz in ((3.04,4.93,1.60),(20.05,8.80,1.73),(36.90,4.96,1.60)):
  solid('shaft',x,5.71,zz+.60,wx,.34,1.76)
  solid('moulding',x,5.84,zz+.56,wx+.13,.19,1.88)
  zzf=zz+1.40
  for n in np.arange(x-wx/2+.24,x+wx/2-.12,.54):
   solid('shaft',n,6.17,zzf,.49,.61,.25)
   solid('moulding',n,6.18,zzf+.135,.35,.23,.042)
   solid('shaft',n,6.18,zzf+.172,.22,.12,.047)
  solid('moulding',x,6.50,zzf,wx,.14,.32)
  for n in (-1,1):
   solid('shaft',x+n*(wx/2-.1),6.15,zz+.75,.18,.65,1.43)
  if x==20.05:balcony={'centro_xyz':list(loc(x,5.94,zz+.61)),'punto_borde_xyz':list(loc(x,6.52,zzf)),'normal_xyz':[float(v) for v in N]}

 # Twin outer pediments with deep oculi; curved clock gable, separate escutcheon and carved surround.
 for x in ends:
  z=1.46; y=15.24
  shell=Polygon([(x-2.25,y),(x+2.25,y),(x+2.25,y+.77),(x+1.51,y+1.02),(x+1.19,y+1.72),(x+.77,y+2.05),(x-.77,y+2.05),(x-1.19,y+1.72),(x-1.51,y+1.02),(x-2.25,y+.77)])
  poly('ashlar',shell,z); solid('shaft',x,y+.45,z-.15,3.58,.94,.43)
  disc('shadow',x,y+.83,z+.19,.46); ring('moulding',x,y+.83,z+.16,.55,.15); ring('shaft',x,y+.86,z+.04,.79,.11,0,math.pi)
  for (px,py),(qx,qy) in zip(list(shell.exterior.coords)[1:-1],list(shell.exterior.coords)[2:]):
   beam('moulding',px,py,z+.04,qx,qy,z+.04,.13,.27)
 x=20.05; z=1.61
 outline=Polygon([(x-4.2,14.65),(x+4.2,14.65),(x+4.2,15.57),(x+3.16,15.57),(x+2.94,16.91),(x+2.47,17.07),(x+2.09,18.28),(x+1.56,18.43),(x+1.43,19.92),(x+1.09,20.14),(x+.75,20.60),(x-.75,20.60),(x-1.09,20.14),(x-1.43,19.92),(x-1.56,18.43),(x-2.09,18.28),(x-2.47,17.07),(x-2.94,16.91),(x-3.16,15.57),(x-4.2,15.57)])
 poly('ashlar',outline,z)
 for p,q in zip(outline.exterior.coords,list(outline.exterior.coords)[1:]):beam('shaft',p[0],p[1],z+.08,q[0],q[1],z+.08,.16,.40)
 y=16.07; disc('shadow',x,y,z+.13,1.35); disc('dial',x,y,z+.18,1.17);ring('moulding',x,y,z+.21,1.30,.15)
 for i in range(12):
  q=math.tau*i/12
  beam('iron',x+.94*math.cos(q),y+.94*math.sin(q),z+.20,x+1.075*math.cos(q),y+1.075*math.sin(q),z+.20,.050,.03)
 beam('iron',x,y,z+.235,x+.61,y+.37,z+.235,.050,.05)
 beam('iron',x,y,z+.239,x-.10,y+.52,z+.239,.065,.05)
 disc('iron',x,y,z+.27,.078,n=16)
 a.face('inscription',[loc(x-2.41,13.82,z+.055),loc(x+2.41,13.82,z+.055),loc(x+2.41,14.28,z+.055),loc(x-2.41,14.28,z+.055)],[(1,1),(0,1),(0,0),(1,0)],normal=N)
 shield=Polygon([(x-.88,19.34),(x-.76,18.65),(x,18.24),(x+.76,18.65),(x+.88,19.34),(x+.56,19.64),(x-.56,19.64)])
 poly('shaft',shield,z+.20)
 for p,q in zip(shield.exterior.coords,list(shield.exterior.coords)[1:]):beam('moulding',p[0],p[1],z+.27,q[0],q[1],z+.27,.09,.15)
 # Legible silhouette of the crest and sculpted scrollwork, not a literal recreation of its heraldry.
 for side in (-1,1):
  for k in range(6):
   disc('moulding',x+side*(.64+.34*math.sin(k/5*math.pi)),18.42+k*.244,z+.27,.14,n=14)
 for i in range(6):
  px=x-.50+i*.20;solid('moulding',px,19.71+(.053 if i%2 else 0),z+.25,.166,.19,.20)
 solid('moulding',x,19.61,z+.25,1.18,.11,.22)
 for y0,l1,l2 in ((18.60,.47,.21),(18.71,.61,.25),(18.85,.40,.38),(19.02,.45,.50)):
  beam('moulding',x-l1,y0,z+.235,x+l2,y0+.048,z+.235,.085,.06)
 # Flag pole as a building item. Festival-specific elements belong to the filmed scene.
 beam('iron',20.12,6.45,3.12,21.50,9.28,3.18,.057,.044)
 for k,mt in enumerate(('flagred','flagyellow','flagred')):
  y=8.81-k*.29; a.face(mt,[loc(21.33,y+.12,3.20),loc(23.24,y+.03,3.37),loc(23.24,y-.26,3.37),loc(21.33,y-.17,3.20)],normal=N)
  a.face(mt,[loc(21.33,y+.12,3.20),loc(23.24,y+.03,3.37),loc(23.24,y-.26,3.37),loc(21.33,y-.17,3.20)],normal=-N)
 return a,balcony

def main():
 ap=argparse.ArgumentParser();ap.add_argument('--out',type=Path,required=True);ns=ap.parse_args();ns.out.mkdir(parents=True,exist_ok=True)
 mesh,an=build();b.glb(ns.out/'ayuntamiento-v2.glb',mesh,texture_maps(),'Santander Stories: Casa Consistorial / fachada plaza v2')
 (ns.out/'ancla-balcon.json').write_text(json.dumps(an,indent=2)+'\n')
if __name__=='__main__':main()
