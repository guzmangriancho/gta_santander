"""Exterior of the planned Hotel París reconstruction. See docs/HOTEL_PARIS.md."""
from __future__ import annotations
import json, math, struct
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from shapely import constrained_delaunay_triangles, intersects_xy, union_all
from shapely.geometry import Polygon, Point, LineString, box
from shapely.geometry.polygon import orient
from hernan_cortes import ground
from los_reginas import save
from mortera_iglesia import MATS, Mesh, glb
from naves_gamazo import ROOT, raw_group

NAME='hotel_paris'; REF='6737004VP3163F'; ZONE='sardinero/'+NAME
CH=ROOT/'data/processed/world/chunks/c_32_14'
D=json.loads((CH/'buildings_and_pois.json').read_text())
B=next(b for b in D['buildings'] if b['ref_catastro']==REF)
CENTER=np.array(B['centroid_local_xz']); ORIGIN=CENTER+np.array(D['chunk_center_world_xz'])
NATIVE=np.array(B['parts'][0]['outer_ring_local']); U=NATIVE[1]-NATIVE[0]; U/=np.linalg.norm(U)
R=np.array([U,[-U[1],U[0]]]); ANGLE=math.degrees(math.atan2(-U[1],U[0]))
OUT=orient(Polygon((NATIVE-CENTER)@R.T),1)
EAVE=25.76; BASE=9.6
MATS.update({'hp_'+k:(c,r,t,s) for k,c,r,t,s in (
 ('wall','f2f0e7',.96,0,None),('trim','f7f4e9',.86,0,None),('trimshade','dfdbce',.95,0,None),
 ('stone','afa797',.95,0,None),('stone_light','c6beb0',.94,0,None),('bed','71685c',.96,0,None),('path','686863',.93,0,None),
 ('glass','6b7879',.31,.17,None),('glassdark','536166',.43,.16,None),
 ('door','9d9b8c',.89,0,None),('iron','333a3c',.73,.16,None),('zinc','66635d',.85,.12,None),
 ('roof','ffffff',.96,0,'hp_tile'),('roof2','ffffff',.95,0,'hp_tile_light'),('sign','ffffff',.9,0,'hp_sign'),
 )})

def ab(x,z):return np.array([x,z])@R+ORIGIN
def grd(x,z):return ground(*ab(x,z))
def xyz(p,y):return (p[0],y,p[1])
def mp(s):return 'hp_'+s
def polys(p):
 if p.is_empty:return
 if p.geom_type=='Polygon':yield p
 elif hasattr(p,'geoms'):
  for q in p.geoms:yield from polys(q)
def tri(p):
 for q in polys(p):
  if q.area>.0000001:
   for t in constrained_delaunay_triangles(q).geoms:
    if t.area>1e-8:yield list(t.exterior.coords)[:3]
def planar(m,shape,y,mat,n=(0,1,0)):
 for t in tri(shape):m.face(mat,[xyz(p,float(y(*p) if callable(y) else y)) for p in t],normal=n)
def arch(x,y,w,h,r=.20):
 a=w/2
 return Polygon([(x-a,y),(x+a,y)]+[(x+a*math.cos(t),y+h-r+r*math.sin(t)) for t in np.linspace(0,math.pi,13)])

def half(p,a,b,c):
 """Clip polygon to a*x+b*z+c>=0."""
 if abs(a)+abs(b)<1e-10:return p if c>=-1e-9 else Polygon()
 norm=np.array([a,b],float); ll=np.linalg.norm(norm); v=norm/ll; t=np.array([-v[1],v[0]])
 o=-c/ll*v; s=500.+np.linalg.norm(o)
 return p.intersection(Polygon([o-t*s,o+t*s,o+t*s+v*s,o-t*s+v*s]))

def hip(x0,x1,z0,z1,sx,sz):
 p=box(x0,z0,x1,z1); planes=[(sx,0.,-sx*x0),(-sx,0.,sx*x1),(0.,sz,-sz*z0),(0.,-sz,sz*z1)]
 out=[]
 for i,a in enumerate(planes):
  u=p
  for j,b in enumerate(planes):
   if i!=j:u=half(u,*(np.array(b)-a))
  out.append((u,a))
 return out

RIDGES=[(-14.98,-10.69,-4.7), (14.88,-10.68,-4.7),(0.,-.72,4.48)]
GABLE_HALF=2.91; GABLE_RISE=2.17

def main_roof(m,c):
 shell=orient(OUT.buffer(.36,join_style=2),1)
 pieces=hip(-23.27,-5.4,-10.67,5.68,.63,.63)+hip(5.4,23.10,-10.66,5.68,.63,.63)+hip(-17.8,17.8,-.66,10.80,.48,.63)
 for xc,z0,z1 in RIDGES:
  q=GABLE_RISE/GABLE_HALF
  pieces.extend([(box(xc-GABLE_HALF,z0,xc,z1),(q,0,GABLE_RISE-q*xc)),(box(xc,z0,xc+GABLE_HALF,z1),(-q,0,GABLE_RISE+q*xc))])
 for i,(p,f) in enumerate(pieces):
  p=p.intersection(shell)
  for j,(other,g) in enumerate(pieces):
   if i!=j:
    a,b,d=np.array(g)-f
    if abs(a)+abs(b)<1e-9 and abs(d)<1e-9:
     if j<i:p=p.difference(other)
    else:p=p.difference(half(other,a,b,d-1e-6))
  if not p.is_empty:
   y=lambda x,z: EAVE+f[0]*x+f[1]*z+f[2]
   planar(m,p,y,mp('roof2' if f[0]<0. else 'roof'),(-f[0],1,-f[1]))
   planar(c,p,y,'physics',(-f[0],1,-f[1]))
 # Close every exposed eave to its actual roof elevation, including pitched gable
 # edges. Subdivide the fascia at height transitions of the roof envelope.
 apron=shell.difference(OUT)
 gable_band=union_all([box(x-GABLE_HALF,z-.065,x+GABLE_HALF,z+.56) for x,z,_ in RIDGES])
 planar(m,apron.difference(gable_band),EAVE-.14,mp('trimshade'),(0,-1,0))
 for q,f in pieces[-6:]:
  planar(m,apron.intersection(q).intersection(gable_band),lambda x,z:EAVE+f[0]*x+f[1]*z+f[2]-.14,mp('trimshade'),(f[0],-1,f[1]))
 def height(p):
  return EAVE+max([0.]+[f[0]*p[0]+f[1]*p[1]+f[2] for q,f in pieces if q.buffer(.0002).covers(Point(p))])
 for a,b in zip(list(shell.exterior.coords),list(shell.exterior.coords)[1:]):
  a,b=np.array(a),np.array(b); v=b-a
  if np.linalg.norm(v)<.001:continue
  n=(v[1],0,-v[0]); steps=max(1,math.ceil(np.linalg.norm(v)/.24))
  for i in range(steps):
   u,w=a+v*i/steps,a+v*(i+1)/steps; A,B=height(u),height(w)
   def underside(p,h):
    return h-.14 if any(abs(p[1]-z)<.15 and abs(p[0]-x)<GABLE_HALF+.08 for x,z,_ in RIDGES) else EAVE-.14
   m.face(mp('trimshade'),[xyz(u,underside(u,A)),xyz(w,underside(w,B)),xyz(w,B),xyz(u,A)],normal=n)
   if i==0 or steps>1:m.beam(mp('zinc'),xyz(u,A-.025),xyz(w,B-.025),.061,.079)

 # Two conservative chimney volumes seen on the pre-demolition ortho.
 for x,z in [(-15.9,.1),(15.3,.2)]:
  m.box_outward(mp('trimshade'),(x,30.0,z),(.91,1.31,1.15))
  m.box_outward(mp('zinc'),(x,30.69,z),(1.03,.13,1.27))

def facade(m,c,a,b,kind):
 a,b=np.asarray(a),np.asarray(b); L=float(np.linalg.norm(b-a)); u=(b-a)/L; n=np.array([u[1],-u[0]])
 front=kind in ('wing','court'); side=kind=='side'
 # Shared horizontal elevations from the measured drawings. The sloping ground is not flattened.
 def point(x,y,d=0.):return xyz(a+x*u+d*n,y)
 def face(g,mat,d=0.,mesh=m):
  for t in tri(g):mesh.face(mat,[point(x,y,d) for x,y in t],normal=(n[0],0,n[1]))
 def beam(mat,x,y,X,Y,d,w,deep=None):m.beam(mp(mat),point(x,y,d),point(X,Y,d),w,deep)
 def beam3(mat,p,q,w,d=None):m.beam(mp(mat),point(*p),point(*q),w,d)
 def rail(cx,y,w,d,h=.82):
  for h0 in (.07,h):beam('iron',cx-w/2,y+h0,cx+w/2,y+h0,d,.029,.038)
  for j in range(int(w/.119)+1):
   t=cx-w/2+w*j/max(1,int(w/.119));beam('iron',t,y+.07,t,y+h,d,.024)
  for xx in (cx-w/2,cx+w/2):beam3('iron',(xx,y+h,.04),(xx,y+h,d),.036)
 def balcony(cx,y,w,d=.62):
  m.face(mp('trimshade'),[point(cx-w/2,y-.02,.01),point(cx+w/2,y-.02,.01),point(cx+w/2,y-.02,d),point(cx-w/2,y-.02,d)],normal=(0,1,0))
  m.face(mp('trimshade'),[point(cx-w/2,y-.02,.01),point(cx+w/2,y-.02,.01),point(cx+w/2,y-.02,d),point(cx-w/2,y-.02,d)],normal=(0,-1,0))
  beam('trimshade',cx-w/2,y-.055,cx+w/2,y-.055,d,.105);rail(cx,y,w,d)
 cut=[]
 def window(x,y,w,h,*,r=.20,rows=2,cols=2,door=False,balk=False):
  if x-w/2<.08 or x+w/2>L-.08:return
  opening=arch(x,y,w,h,r); frame=arch(x,y-.105,w+.21,h+.22,r+.022)
  cut.append(opening);face(frame.difference(opening),mp('trim'),.033)
  face(opening,mp('glass' if door else 'glassdark'),-.065)
  if door:
   face(box(x-w/2+.075,y+.02,x+w/2-.075,y+.43),mp('door'),-.058)
  for aa,bb in zip(list(opening.exterior.coords),list(opening.exterior.coords)[1:]):
   m.face(mp('trimshade'),[point(*aa,-.064),point(*bb,-.064),point(*bb,.012),point(*aa,.012)])
  for i in range(1,cols):
   k=x-w/2+w*i/cols;beam('trim',k,y+.026,k,y+h-.09,.010,.050,.045)
  for i in range(1,rows):
   k=y+h*i/rows;beam('trim',x-w/2+.024,k,x+w/2-.024,k,.009,.048,.038)
  if not door:beam('trimshade',x-w/2-.09,y-.03,x+w/2+.09,y-.03,.073,.075,.20)
  if balk:balcony(x,y-.046,w+.65)
 def bay(x,w=2.63):
  # Cantilevered two-storey glazed mirador with faceted ends and diamond spandrels.
  z=.76; y=17.01; top=24.25
  xs=[x-w/2,x-w/2+.39,x+w/2-.39,x+w/2]; ds=[.12,z,z,.12]
  low=[point(x0,y,d) for x0,d in zip(xs,ds)]; low.extend([point(xs[-1],y,.005),point(xs[0],y,.005)])
  for t in range(1,len(low)-1):m.face(mp('trimshade'),[low[0],low[t],low[t+1]],normal=(0,-1,0))
  p0=point(x,y-.67,.10)
  for i in range(3):
   x0,x1=xs[i:i+2];d0,d1=ds[i:i+2];
   def at(t,h,k=0):return point(x0+(x1-x0)*t,h,d0+(d1-d0)*t+k)
   v=np.asarray(at(1,y))-np.asarray(at(0,y)); bn=np.array([v[2],0,-v[0]])
   m.face(mp('trimshade'),[p0,at(0,y),at(1,y)],normal=(bn[0],-1,bn[2]))
   m.face(mp('zinc'),[at(0,top),at(1,top),point(x,top+.47,.01)],normal=(bn[0],1,bn[2]))
   for Y,H,arg in [(y,y+.91,'trimshade'),(y+.91,y+3.08,'glass'),(y+3.08,y+3.80,'trimshade'),(y+3.80,top,'glass')]:
    m.face(mp(arg),[at(0,Y),at(1,Y),at(1,H),at(0,H)],normal=bn)
    m.beam(mp('trim'),at(0,Y,.027),at(1,Y,.027),.071,.063)
    if arg=='glass':
     m.beam(mp('trim'),at(0,H-.60,.03),at(1,H-.60,.03),.062,.054)
    for j in range(1,3 if i==1 else 1):
     t=j/3
     m.beam(mp('trim'),at(t,Y,.028),at(t,H,.028),.055,.057)
    if arg=='trimshade':
     for j in range(2 if i==1 else 1):
      lo=j/(2 if i==1 else 1); hi=(j+1)/(2 if i==1 else 1); mid=(lo+hi)/2
      verts=[at(lo+.10,Y+.5*(H-Y),.035),at(mid,Y+.11,.035),at(hi-.10,Y+.5*(H-Y),.035),at(mid,H-.10,.035)]
      for v0,v1 in zip(verts,verts[1:]+verts[:1]):m.beam(mp('trim'),v0,v1,.036,.039)
   m.beam(mp('trim'),at(0,y,.036),at(0,top,.036),.095,.083)
   m.beam(mp('trim'),at(1,y,.036),at(1,top,.036),.095,.083)
 if front:
  cx=L/2
  for f in (-.25,0,.25):
   x=cx+L*f
   window(x,13.76 if kind=='wing' else 13.54,2.1 if f else 2.72,2.08 if f else 2.42,cols=3,door=kind=='court')
  for xx in (L*.218,L*.782):
   window(xx,16.96,1.23,2.18,rows=3,r=.12);window(xx,20.15,1.28,2.23,rows=3)
   window(xx,23.93,1.27,1.36,r=.17)
  window(cx,16.98,2.95,2.26,rows=3,cols=4,r=.067)
  window(cx,19.30,2.96,2.89,rows=2,cols=4,r=.29)
  window(cx,24.70,1.43,1.77,rows=2,r=.17,balk=True)
  if kind=='wing':
   bay(1.13,2.10);bay(L-1.13,2.10)
  else:balcony(cx,16.85,L-.35,1.13)
 else:
  if L>2.0:
   count=max(1,round(L/3.45)); xs=[(i+.5)*L/count for i in range(count)]
   for i,x in enumerate(xs):
    for j,(Y,H,W) in enumerate(((14.15,1.92,1.53),(17.04,2.11,1.24),(20.30,2.05,1.23),(24.02,1.19,1.17))):
     window(x,Y,W,H,r=.15,rows=3 if j in (1,2) else 2,door=(j==0 and kind=='rear' and i==2),balk=(j==1 and side and i==count-2))
 shell=box(0,BASE,L,EAVE)
 if front:
  xc=L/2
  cap=Polygon([(xc-GABLE_HALF,EAVE-.011),(xc,EAVE+GABLE_RISE),(xc+GABLE_HALF,EAVE-.011)]); shell=shell.union(cap)
  for x,X in [(xc-GABLE_HALF,xc),(xc,xc+GABLE_HALF)]:
   beam('trim',x,EAVE+GABLE_RISE*(1-abs(x-xc)/GABLE_HALF),X,EAVE+GABLE_RISE*(1-abs(X-xc)/GABLE_HALF),.075,.125,.21)
  for v in (-1,1):
   xx=xc+v*(GABLE_HALF-.055);beam('trimshade',xx,13.56,xx,EAVE-.17,.025,.12,.105)
 face(shell.difference(union_all(cut)),mp('wall'));face(shell,'physics',mesh=c)
 # Deep, pale continuous eaves and low sill line; no horizontal bands across window openings.
 for h,w,d in [(EAVE-.183,.11,.10),(EAVE-.067,.12,.19),(13.45,.11,.068)]:
  if not front or h<22.5:beam('trim',0,h,L,h,d,w,.16)
  else:
   beam('trim',0,h,L/2-GABLE_HALF,h,d,w,.16);beam('trim',L/2+GABLE_HALF,h,L,h,d,w,.16)
 # A low base follows the local slope without covering the measured openings.
 for j in range(max(1,math.ceil(L/.32))):
  x=L*j/max(1,math.ceil(L/.32)); X=min(L,x+L/max(1,math.ceil(L/.32)))
  pa,pb=a+x*u,a+X*u; ya=grd(*pa); yb=grd(*pb)
  top_a=min(13.63 if front else 14.04,ya+.46); top_b=min(13.63 if front else 14.04,yb+.46)
  if min(top_a,top_b)>BASE+.02:
   m.face(mp('stone_light'),[point(x,BASE,.017),point(X,BASE,.017),point(X,top_b,.017),point(x,top_a,.017)],normal=(n[0],0,n[1]))
 if front and kind=='wing':
  x=L/2
  m.face(mp('sign'),[point(x-2.12,22.66,.045),point(x+2.12,22.66,.045),point(x+2.12,23.25,.045),point(x-2.12,23.25,.045)],[(1,1),(0,1),(0,0),(1,0)],normal=(n[0],0,n[1]))
 if kind=='court':
  for x in (L*.08,L*.95):m.beam(mp('iron'),point(x,13.53,1.05),point(x,16.82,1.05),.075,.079)

def road_clearance(shape):
 raw=(CH/'roads_mesh.bin').read_bytes(); assert raw[:4]==b'GTAR'
 shift=np.array(D['chunk_center_world_xz']); off=12; near=[]
 for j in range(struct.unpack_from('<I',raw,8)[0]):
  v,ix,off=raw_group(raw,off,(3,3,4)); q=(v[0][:,[0,2]]+shift-ORIGIN)@R.T
  if j==2:continue  # Native sidewalk preserved, including the forecourt.
  for t in q[ix]:
   if t[:,0].max()<-25 or t[:,0].min()>25 or t[:,1].max()<-25 or t[:,1].min()>16:continue
   a=Polygon(t)
   if a.is_valid and a.area>0:near.append(a)
 assert off==len(raw),(off,len(raw))
 road=union_all(near); overlap=shape.intersection(road).area
 print('GTAR clearance:',round(shape.distance(road),3),'m, overlap:',round(overlap,5),'m²')
 if overlap>.001:raise ValueError('New exterior over native carriageway')
 return road

def grounds(m,c):
 # Front closure documented in the street and survey photographs. Gate stays open;
 # no changes to the adjacent hotel, park, road or underlying walkway.
 gap=1.52
 def line(x):return -15.45-.070*x
 edges=[]
 for lo,hi in [(-22.20,-gap),(gap,22.05)]:
  xs=list(np.linspace(lo,hi,math.ceil((hi-lo)/.153)+1))
  for x in np.linspace(lo,hi,4):
   z=line(x);y=grd(x,z)
   m.box_outward(mp('stone'),(x,y+.38,z),(.32,1.22,.38));m.box_outward(mp('trim'),(x,y+1.01,z),(.40,.12,.44))
  for xa,xb in zip(xs,xs[1:]):
   za,zb=line(xa),line(xb);a,b=grd(xa,za),grd(xb,zb)
   m.beam(mp('stone'),(xa,a+.025,za),(xb,b+.025,zb),.20,.32)
   m.beam(mp('iron'),(xa,a+.43,za),(xa,a+1.035,za),.024)
   for h in (.46,.94):m.beam(mp('iron'),(xa,a+h,za),(xb,b+h,zb),.034)
   wall=[(xa,a-.14,za),(xb,b-.14,zb),(xb,b+1.045,zb),(xa,a+1.045,za)]
   c.face('physics',wall,normal=(0,0,-1));c.face('physics',wall,normal=(0,0,1))
  edges.append(LineString([(lo,line(lo)),(hi,line(hi))]).buffer(.23))
 # Keep the native forecourt and its GTAR pedestrian surface; no stacked pavement.
 return union_all([OUT.buffer(.96),*edges])

def model():
 m,c=Mesh(),Mesh()
 for a,b in zip(list(OUT.exterior.coords),list(OUT.exterior.coords)[1:]):
  mid=(np.array(a)+b)/2
  x,z=mid
  width=math.dist(a,b)
  k=('wing' if z<-9.9 and abs(x)>6 else 'court' if -.40<z<-.18 and width>12 else 'rear' if z>5.0 and abs(a[1]-b[1])<.2 else 'side')
  facade(m,c,a,b,k)
 main_roof(m,c)
 shape=grounds(m,c);road_clearance(shape)
 return m,c

def images():
 n=256;rng=np.random.default_rng(2106); out={}
 for name,col in [('hp_tile',(165,103,76)),('hp_tile_light',(175,113,82))]:
  a=np.uint8(np.clip(np.array(col)+rng.normal(0,3.2,(n,n,1)),0,255)); im=Image.fromarray(a); draw=ImageDraw.Draw(im)
  for y in range(0,n,16):
   draw.line((0,y,n,y),fill=tuple(max(0,v-23) for v in col));
   for x in range(-16,n,13):
    x+=6 if y%32 else 0
    draw.line((x,y+1,x,y+15),fill=tuple(max(0,v-15) for v in col));draw.line((x+1,y+2,x+1,y+14),fill=tuple(min(255,v+9) for v in col))
  out[name]=im
 s=Image.new('RGB',(640,96),'#efede3');d=ImageDraw.Draw(s);font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf',68);d.text((320,48),'HOTEL PARIS',font=font,anchor='mm',fill='#263d63',stroke_width=1)
 out['hp_sign']=s
 return out

def trim_native():
 p=CH/'buildings_mesh.bin'; s=p.read_bytes(); assert struct.unpack_from('<4sII',s)==(b'GTAB',2,12)
 silhouette=Polygon(NATIVE).buffer(.022); out=bytearray(s[:12]); off=12; removed={}
 for j in range(12):
  v,ix,end=raw_group(s,off,(3,3)); xy=v[0][:,[0,2]]; n=intersects_xy(silhouette,*xy.T)[ix].sum(1)
  if np.any((n>0)&(n<3)):raise ValueError(f'Triangles cross footprint, group {j}')
  if (n==3).any():
   keep=ix[n==0];removed[j]=int((n==3).sum());out+=struct.pack('<II',len(v[0]),keep.size)+b''.join(a.tobytes() for a in v)+keep.tobytes()
  else:out+=s[off:end]
  off=end
 assert off==len(s)
 if removed:p.write_bytes(out)
 print('Retired native meshes',removed)

def main():
 m,c=model();im=images(); catp=ROOT/'assets/biblioteca/catalogo/indice.json';cat=json.loads(catp.read_text())
 out=ROOT/'assets/biblioteca/local'/ZONE/'modelos';out.mkdir(parents=True,exist_ok=True)
 texdir=ROOT/'assets/biblioteca/local'/ZONE/'texturas'
 for name,image in im.items():
  leaf=texdir/('rotulos' if name=='hp_sign' else 'cubiertas')/name
  leaf.mkdir(parents=True,exist_ok=True)
  image.save(leaf/'albedo.png',optimize=True)
 for name,mesh,ims in ((NAME,m,im),(NAME+'_col',c,{})):
  p=out/(name+'.glb');glb(p,mesh,ims,name);cat['recursos']['modelos'][name]=str(p.relative_to(ROOT))
 save(catp,cat,1)
 p=ROOT/'assets/mapa/indice_zonas.json';idx=json.loads(p.read_text())
 if ZONE not in idx['zonas']:idx['zonas'].append(ZONE);save(p,idx)
 z=ROOT/'assets/mapa/zonas'/ZONE;z.mkdir(parents=True,exist_ok=True)
 save(z/'zona.json',dict(id=ZONE,nombre='Hotel París',activa=True,version=1))
 save(z/'objetos.json',dict(items=[dict(id=NAME,asset_id=NAME,pos_xz=ORIGIN.tolist(),rot_deg=ANGLE,snap_to_ground=False,is_building=True,collision_asset_id=NAME+'_col',collision_layer=4)]))
 trim_native()
if __name__=='__main__':main()
