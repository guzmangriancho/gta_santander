"""Galería Culturas, exterior of cadastral parcel 0706202VP3100F only.

Street View (2017 facade, 2019 openings and 2012 from the court) and IGN
PNOA (roof and overall shape). Roof/eaves are estimated from photographs;
procedural materials, no imagery copied into the model. No shop interior.
"""
import json, math, struct
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.spatial import Voronoi
from shapely import constrained_delaunay_triangles, intersects_xy, union_all
from shapely.geometry import Point, Polygon, box
from shapely.geometry.polygon import orient
from mortera_iglesia import MATS, Mesh, glb
from naves_gamazo import ROOT, raw_group, reference
from los_reginas import save

ASSET='edificio_galeria_culturas'; ZONE='penacastillo/'+ASSET
REF='0706202VP3100F'; BASE='5cf97097e50c624c18c5b69adca851f49a9f04b5'
CH=ROOT/'data/processed/world/chunks/c_20_07'
D=json.loads((CH/'buildings_and_pois.json').read_text()); MID=np.array(D['chunk_center_world_xz'])
B=next(b for b in D['buildings'] if b['ref_catastro']==REF)
parts=[Polygon(q['outer_ring_local']) for q in B['parts']]; FOOT=union_all(parts)
O=np.array(B['parts'][1]['outer_ring_local'][1]); U=np.array(B['parts'][1]['outer_ring_local'][2])-O; U/=np.linalg.norm(U); V=np.array([-U[1],U[0]])
AX=np.array([U,V]); P=orient(Polygon((np.array(FOOT.exterior.coords)-O)@AX.T),1)
RNG=np.random.default_rng(53102)
MATS.update({'gc_'+k:(rgb,.92,0.,'gc_'+k if tex else None) for k,rgb,tex in [
 ('stone','ffffff',1),('corner','aba293',0),('tile','ffffff',1),('ridge','a45c42',0),('wood','423e34',0),('door','303b35',0),('frame','434844',0),('glass','313934',0),('metal','7d7b70',0),('brick','ffffff',1),('mortar','aca191',0),('plate','ffffff',1),('awning','b9ad91',0),('ivy_a','465329',0),('ivy_b','676c38',0),('ivy_c','535731',0),('awning','c6b491',0),('table','c8c0ac',0),('chair','8d7659',0),('apron','b9b2a1',0),('physics','ffffff',0)]})

def geom(p):
 for q in constrained_delaunay_triangles(p).geoms:
  if q.area>1e-6: yield list(q.exterior.coords)[:3]

def texture_pack():
 im=Image.new('RGB',(512,512),'#958c7c'); d=ImageDraw.Draw(im); s=19.0
 q=[(x*s+RNG.uniform(-8,8),y*s+RNG.uniform(-7,7)) for y in range(-4,32) for x in range(-5,33)]
 vor=Voronoi(q)
 for reg in vor.regions:
  if not reg or -1 in reg:continue
  p=vor.vertices[reg]; mid=p.mean(0); p=mid+(p-mid)*RNG.uniform(.90,.99)
  col=RNG.normal(157,16)+RNG.uniform(-5,5); d.polygon([tuple(z) for z in p],fill=(int(col+9),int(col+6),int(col-5)))
 v=np.asarray(im)+RNG.normal(0,5,(512,512,1)); stone=Image.fromarray(np.uint8(np.clip(v,0,255)))
 im=Image.new('RGB',(384,384),'#683d31');d=ImageDraw.Draw(im)
 for row in range(16):
  for col in range(32):
   f=RNG.uniform(.84,1.14); y=row*24;x=col*12
   for i in range(12):
    k=(.71+.31*math.sin(math.pi*i/12))*f
    d.line((x+i,y+1,x+i,y+23),fill=tuple(round(v*k) for v in (188,108,74)))
   d.line((x,y+19,x+11,y+19),fill='#9a573c')
 tile=Image.fromarray(np.uint8(np.clip(np.asarray(im)+RNG.normal(0,4,(384,384,1)),0,255)))
 brick=Image.new('RGB',(384,384),'#ae9d83');d=ImageDraw.Draw(brick)
 for row in range(48):
  for col in range(-1,17):
   x=col*24+row%2*12;y=row*8;k=RNG.uniform(.87,1.1)
   d.rectangle((x+1,y,x+22,y+6),fill=tuple(round(v*k) for v in (164,121,99)))
 return {'gc_stone':stone,'gc_tile':tile,'gc_brick':brick}

def make_plate():
 im=Image.new('RGB',(1024,512),'#827466'); d=ImageDraw.Draw(im)
 d.rectangle((9,9,490,486),fill='#d6d0be',outline='#383630',width=12)
 d.polygon(((65,54),(431,54),(255,221)),fill='#803d34',outline='#d3bd91',width=7)
 f=lambda n:ImageFont.truetype('DejaVuSansCondensed-Bold.ttf',n)
 for i,t in enumerate(('SPORTS','CAFÉ','BAR')): d.text((250,246+i*70),t,anchor='mt',font=f(57),fill='#4d5547')
 d.rectangle((525,9,1012,486),fill='#343936',outline='#a48262',width=12)
 d.text((768,115),'PAN PIZZA',anchor='mt',font=f(65),fill='#d89b65')
 d.ellipse((657,214,879,386),fill='#c28b51',outline='#ead1a5',width=8)
 for x,y in [(710,285),(729,333),(767,263),(777,321),(817,292),(839,334)]:d.ellipse((x-11,y-8,x+11,y+8),fill='#874734')
 return im

def roof_y(x,z):return 20.20-.28*abs(z-4.15)

def model(img):
 m,c=Mesh(),Mesh()
 def h(x,z):return roof_y(x,z)
 half=[P.intersection(box(-1,-2,25,4.15)),P.intersection(box(-1,4.15,25,10))]
 for j,g in enumerate(half):
  for q in geom(g):
   for obj,k in ((m,'tile'),(c,'physics')):obj.face('gc_'+k,[(x,h(x,z),z) for x,z in q],[(x/5.1,z/4.5) for x,z in q],normal=(0,1,.28*(-1 if j==0 else 1)))
 a,b=P.intersection(box(-1,4.149,25,4.151)).bounds[::2]
 m.beam('gc_ridge',(a,h(a,4.15)+.05,4.15),(b,h(b,4.15)+.05,4.15),.155,.16)
 for x in (5.7,6.7):
  z=2.45
  m.face('gc_metal',[(s,h(s,t)+.06,t) for s,t in ((x-.30,z-.46),(x+.30,z-.46),(x+.30,z+.46),(x-.30,z+.46))],normal=(0,1,-.28))
 ring=list(P.exterior.coords)
 for p,q in zip(ring,ring[1:]):
  aa,bb=np.array(p),np.array(q); dif=bb-aa;L=np.linalg.norm(dif); along=dif/L; n=np.array([along[1],-along[0]])
  midpoint=(aa+bb)/2
  # The long northern stone elevation spans both cadastral parts. Its separate
  # edges meet at x=14.117. The west gable is the ivy end; the diagonal east
  # edge is the shared wall. Apply no decorative geometry to the party wall.
  front=abs(midpoint[1])<.04; west=midpoint[0]<.15;rear=midpoint[1]>8.35
  shared=n[0]>.75 and n[1]>.30
  def xyz(x,y,t=0):
   p=aa+x*along+n*t
   return (float(p[0]),float(y),float(p[1]))
  lo=8.93; fa=lambda t: roof_y(*((1-t)*aa+t*bb))
  coords=[(0,lo),(L,lo),(L,fa(1))]
  if (aa[1]-4.15)*(bb[1]-4.15)<0:
   t=(4.15-aa[1])/(bb[1]-aa[1]);coords.append((t*L,fa(t)))
  coords.append((0,fa(0)));outline=Polygon(coords)
  def poly(obj,k,shp,dep=0,uv=None):
   for tri in geom(shp):
    obj.face('gc_'+k,[xyz(x,y,dep) for x,y in tri],[(x/3.4,-y/3.4) if uv is None else uv(x,y) for x,y in tri],normal=(n[0],0,n[1]))
  poly(c,'physics',outline)
  holes=[]
  def features(s,y,w,hh,k):
   if s-w*.5<.07 or s+w*.5>L-.07:return
   p=box(s-w/2,y,s+w/2,y+hh); holes.append(p)
   poly(m,'frame',p.buffer(.128,join_style=2).difference(p),.032)
   poly(m,k,p,-.060)
   m.beam('gc_frame',xyz(s-w/2,y,.018),xyz(s+w/2,y,.018),.034)
   if k=='glass':
    for f in np.linspace(-.41,.41,6): m.beam('gc_frame',xyz(s+f*w,y,.006),xyz(s+f*w,y+hh,.006),.029)
    for yy in (y+.22,y+hh*.62):m.beam('gc_frame',xyz(s-w/2,yy,.014),xyz(s+w/2,yy,.014),.029)
  if front:
   for X,Y,w,hh,k in ((6.8,14.29,1.06,2.13,'door'),(11.4,15.05,.85,1.02,'glass'),(19.30,14.93,2.24,2.27,'door')):
    features((X-aa[0])/along[0],Y,w,hh,k)
  if west: features((5.1-aa[1])/along[1],14.06,.80,2.05,'door')
  if rear and L>10:
   for x in (L*.19,L*.39,L*.67,L*.87): features(x,16.95,.98,1.40,'glass')
  wall=outline.difference(union_all(holes));poly(m,'stone',wall)
  if rear and L>7:
   poly(m,'brick',wall.intersection(box(.18,16.25,L-.16,19.01)),.003)
   m.beam('gc_mortar',xyz(.12,16.22,.010),xyz(L-.12,16.22,.010),.065)
  if not shared:
   for start,end in ((.04,L-.04),):
    for t0,t1 in ((start,min(end,(4.15-aa[1])/along[1])),(max(start,(4.15-aa[1])/along[1]),end)) if abs(along[1])>.02 and min(aa[1],bb[1])<4.15<max(aa[1],bb[1]) else ((start,end),):
     if t1>t0: m.beam('gc_wood',xyz(t0,roof_y(*(aa+t0*along))-.105,.045),xyz(t1,roof_y(*(aa+t1*along))-.105,.045),.145,.172)
  def sign(txt,s,y,w,hh,paint=True):
   if s-w/2<.03 or s+w/2>L-.03:return
   label='text_'+str(len(img)); mat='gc_'+label
   tex=Image.new('RGB',(512,256),'#a7a08c'); pa=ImageDraw.Draw(tex)
   if paint:
    # Compose painted letters over the same procedural stone at the same scale.
    uv0=(s+w/2)/3.4; vv0=-(y+hh)/3.4
    tex=Image.fromarray(np.asarray(img['gc_stone'])[np.int32((vv0+np.arange(256)*hh/256/3.4)%1*512)[:,None],np.int32((uv0-np.arange(512)*w/512/3.4)%1*512)[None,:]]);pa=ImageDraw.Draw(tex)
   f=ImageFont.truetype('GentiumAlt-R.ttf',102 if len(txt)>1 else 67)
   for j,l in enumerate(txt):pa.text((256,58+j*110 if len(txt)>1 else 128),l,font=f,anchor='mm',fill='#45392d')
   img[mat]=tex; MATS[mat]=('ffffff',.95,0,mat)
   poly(m,label,box(s-w*.5,y,s+w*.5,y+hh),.013,lambda x,j:(.5-(x-s)/w,1-(j-y)/hh))
  if front:
   for X,Y,w,hh,t in ((5.65,16.70,3.95,1.83,['Galería','Culturas']),(18.65,17.26,4.46,.94,['Galería Culturas'])):
    sign(t,(X-aa[0])/along[0],Y,w,hh)
   for X,Y,w,hh,i in ((2.2,16.8,1.13,1.75,0),(10.14,17.21,1.28,.90,1)):
    x=(X-aa[0])/along[0]
    if .1<x-w/2<x+w/2<L-.1:poly(m,'plate',box(x-w/2,Y,x+w/2,Y+hh),.044,lambda u,v:(.5*i+(.5-(u-x)/w)*.5,1-(v-Y)/hh))
   for X in (12.0,17.2):
    x=(X-aa[0])/along[0]
    if .5<x<L-.5:
     poly(m,'metal',box(x-.32,18.0,x+.32,18.49),.21)
     m.beam('gc_metal',xyz(x-.29,18.02,0),xyz(x-.29,18.02,.31),.034)
     m.beam('gc_metal',xyz(x+.29,18.02,0),xyz(x+.29,18.02,.31),.034)
  if west:
   sign(['Galería','Culturas'],L*.76,16.77,2.56,1.54)
   # User-verified: on the park side there is a door and a small terrace.
   features(L*.18,14.0,.88,2.12,'door')
   cx=L*.18
   # Level paved apron for the terrace, kept within the parcel edge.
   apron=box(cx-1.75,1.3,cx+1.9,4.35).intersection(P)
   for obj,k in ((m,'apron'),(c,'physics')):
    for q in geom(apron):
     t=list(q)
     obj.face('gc_'+k,[xyz(x[0],14.05,x[1]) for x in t],normal=(0,1,0))
   for q in geom(apron.difference(box(cx-1.75,3.8,cx+1.9,4.35))):
    pass
   # Short flat canopy over the doorway, sloping down to the court.
   aw=[(cx-1.35,16.42),(cx+1.35,16.42),(cx+1.35,15.92),(cx-1.35,15.92)]
   for obj,k in ((m,'awning'),(c,'physics')):
    obj.face('gc_'+k,[xyz(x,y) for x,y in aw]+[xyz(x,y) for x,y in []],normal=(0,1,0)) if False else None
   # Awning spans out from the wall: back edge at 16.42 m, front edge at 15.92 m,
   # one metre out from the facade.
   aw_back=xyz(cx-1.35,16.42);aw_back2=xyz(cx+1.35,16.42)
   aw_front=xyz(cx-1.35,15.92,1.0);aw_front2=xyz(cx+1.35,15.92,1.0)
   m.face('gc_awning',[aw_back,aw_back2,aw_front2,aw_front],normal=(0,1,.12))
   c.face('physics',[aw_back,aw_back2,aw_front2,aw_front],normal=(0,1,.12))
   m.face('gc_awning',[aw_front,aw_front2,(aw_front2[0],aw_front2[1]-.12,aw_front2[2]),(aw_front[0],aw_front[1]-.12,aw_front[2])],normal=(0,1,0))
   for dx in (-1.25,1.25):
    m.beam('gc_metal',xyz(cx+dx,14.03,1.0),xyz(cx+dx,15.92,1.0),.032)
    c.face('physics',[xyz(cx+dx,14.03,1.0),xyz(cx+dx+.03,14.03,1.0),xyz(cx+dx+.03,15.9,1.0),xyz(cx+dx,15.9,1.0)])
   # Two small tables and chairs, kept inside the parcel/court margin.
   for tx,tz in ((cx-.72,2.55),(cx+.92,3.12)):
    m.disc('gc_table',xyz(tx,14.82,tz),.27,(0,1,0),14)
    m.cylinder('gc_metal',xyz(tx,14.05,tz),.035,.76,10)
    c.face('physics',[xyz(tx-.25,14.05,tz-.25),xyz(tx+.25,14.05,tz-.25),xyz(tx+.25,14.82,tz-.25),xyz(tx-.25,14.82,tz-.25)])
    c.face('physics',[xyz(tx-.25,14.05,tz+.25),xyz(tx+.25,14.05,tz+.25),xyz(tx+.25,14.82,tz+.25),xyz(tx-.25,14.82,tz+.25)])
    c.face('physics',[xyz(tx-.25,14.05,tz-.25),xyz(tx-.25,14.05,tz+.25),xyz(tx-.25,14.82,tz+.25),xyz(tx-.25,14.82,tz-.25)])
    c.face('physics',[xyz(tx+.25,14.05,tz-.25),xyz(tx+.25,14.05,tz+.25),xyz(tx+.25,14.82,tz+.25),xyz(tx+.25,14.82,tz-.25)])
    for az in (0,math.pi):
     bx=tx+.48*math.sin(az); bz=tz+.48*math.cos(az)
     m.face('gc_chair',[xyz(bx-.16,14.48,bz-.16),xyz(bx+.16,14.48,bz-.16),xyz(bx+.16,14.48,bz+.16),xyz(bx-.16,14.48,bz+.16)],normal=(0,1,0))
     for dx,dz in ((-.13,-.13),(.13,-.13),(-.13,.13),(.13,.13)):m.beam('gc_metal',xyz(bx+dx,14.05,bz+dz),xyz(bx+dx,14.48,bz+dz),.024)
     # Backrest on the far side from the table.
     back=bz+.16
     m.beam('gc_chair',xyz(bx-.16,14.48,back),xyz(bx-.16,15.20,back),.035)
     m.beam('gc_chair',xyz(bx+.16,14.48,back),xyz(bx+.16,15.20,back),.035)
     m.beam('gc_chair',xyz(bx-.16,15.08,back),xyz(bx+.16,15.08,back),.035)
   for i in range(2100):
    s=RNG.uniform(.13,L*.56);y=RNG.uniform(13.65,h(*(aa+along*s))-.11)
    if s>L*(.37+.08*math.sin(y*1.83)) and RNG.random()<.92:continue
    if any(hole.buffer(.075).contains(Point(s,y)) for hole in holes):continue
    k=RNG.choice(['ivy_a','ivy_b','ivy_c']);r=RNG.uniform(.04,.121);t=RNG.uniform(.045,.15)
    m.face('gc_'+k,[xyz(s-r,y-r*.45,t),xyz(s+r*.24,y-r*.88,t+.03),xyz(s+r,y+r*.28,t+.035),xyz(s-r*.19,y+r,t)],normal=(n[0],.20,n[1]))
 return m,c

def native():
 p=CH/'buildings_mesh.bin'; raw=reference(p,BASE); current=p.read_bytes()
 assert struct.unpack_from('<4sII',raw)==(b'GTAB',2,12)
 # Exact source face blocks. Neighboring groups 0 and 9/10 common edges
 # belong to 0706203VP3100F (common wall outward normal points into Galería).
 spans={2:(308,326),9:(1396,1414),10:(324,329)}; off=12; out=bytearray(raw[:12]); audited=0
 for j in range(12):
  verts,ix,end=raw_group(raw,off,(3,3))
  if j in spans:
   l,r=spans[j]; target=verts[0][ix[l:r]]; cover=intersects_xy(FOOT.buffer(.004),*target[:,:,[0,2]].transpose(2,0,1))
   assert cover.all() and target[:,:,1].max()<22.21
   kept=np.concatenate([ix[:l],ix[r:]]);audited+=r-l
   out+=struct.pack('<II',len(verts[0]),kept.size)+b''.join(a.tobytes() for a in verts)+kept.tobytes()
  else:out+=raw[off:end]
  off=end
 assert audited==41 and off==len(raw)
 assert current==raw or current==out, 'The native chunk changed; re-audit before rewriting.'
 return p,out

def main():
 p,out=native();images=texture_pack();images['gc_plate']=make_plate();m,c=model(images)
 dp=ROOT/'assets/biblioteca/local'/ZONE/'modelos'; dp.mkdir(parents=True,exist_ok=True)
 cp=ROOT/'assets/biblioteca/catalogo/indice.json';cat=json.loads(cp.read_text())
 for k,g,im in ((ASSET,m,images),(ASSET+'_col',c,{})):
  f=dp/(k+'.glb');glb(f,g,im,k);cat['recursos']['modelos'][k]=str(f.relative_to(ROOT))
 save(cp,cat,1);ip=ROOT/'assets/mapa/indice_zonas.json';idx=json.loads(ip.read_text())
 if ZONE not in idx['zonas']:idx['zonas'].append(ZONE);save(ip,idx)
 zp=ROOT/'assets/mapa/zonas'/ZONE;zp.mkdir(parents=True,exist_ok=True)
 save(zp/'zona.json',dict(id=ZONE,nombre='Edificio de la Galería Culturas',activa=True,version=1))
 save(zp/'objetos.json',dict(items=[dict(id=ASSET,asset_id=ASSET,pos_xz=(O+MID).tolist(),rot_deg=-math.degrees(math.atan2(U[1],U[0])),snap_to_ground=False,is_building=True,collision_asset_id=ASSET+'_col',collision_layer=4)]))
 # Build worktrees can share the original inode. Replace it instead of modifying it.
 tmp=p.with_suffix('.new');tmp.write_bytes(out);tmp.replace(p)
if __name__=='__main__':main()
