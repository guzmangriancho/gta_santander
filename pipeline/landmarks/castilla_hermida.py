"""Representative blocks linking Calle Castilla, Marqués de la Hermida and La Marga.

Full exterior parcels, not facade overlays. Source: Catastro INSPIRE footprints
and facade photos for each parcel; PNOA roof and courtyard trace; 2026 photos
from local publications for the commercial podium and its elevated passage.
"""
from __future__ import annotations
import json, math, struct
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
from shapely import intersects_xy, prepare, union_all
from shapely.affinity import translate
from shapely.geometry import Point,Polygon
from shapely.geometry.polygon import orient
from biblioteca_central import Mesh,glb

ROOT=Path(__file__).resolve().parents[2]; W=ROOT/'data/processed/world/chunks'
ID='castilla_hermida'; ANCHOR=np.array([-1876.,1002.])
SPECS={
 '3416101VP3131E':('c_25_09','mortero',2.9,False),
 '3517009VP3131F':('c_25_09','verde',2.62,True),
 '3517008VP3131F':('c_25_09','enlucido',2.83,False),
 '3517010VP3131F':('c_25_09','pardo',2.87,True),
 '3517006VP3131F':('c_25_09','pardo',3.17,False),
 '3517003VP3131F':('c_25_10','rojo',3.05,True),
 '3517004VP3131F':('c_25_09','verde',2.92,False),
 '3517005VP3131F':('c_25_09','pardo',3.13,False),
 '3517007VP3131F':('c_25_09','pardo',2.75,True),
 '3517011VP3131F':('c_25_09','pardo',2.77,False),
 '3517012VP3131F':('c_25_09','rojo',3.07,True),
 '3517013VP3131F':('c_25_09','ladrillo',2.91,True),
}
M={
 'mortero':'a59580','verde':'677263','enlucido':'c6c5bc','pardo':'8c786a','rojo':'b96d51',
 'ladrillo':'9a5b3f','hormigon':'898481','linteo':'919189','blanco':'d8d6c8','aluminio':'bbc3bf',
 'chapa':'6c6a64','baranda':'475953','vidrio':'4f6067','vidrio_luz':'879294','vidrio_sombra':'303e43',
 'persiana':'aaa397','teja':'a37560','azotea':'937b68','zocalo':'50504c','dintel':'554d46',
 'cristal_comercial':'34484c','cristal_reflejo':'506668','rotulo_neutro':'736f65','physics':'ffffff',
 'pav_claro':'b4a799','rojo_cubierta':'917371','gris_cubierta':'797b7b', 'cerrado':'9b9b89','canto_podio':'837b6e','parapeto':'3f574c','escaparate_lona':'436656','pilastra_podio':'9e917c','hormigon_bajo':'a09886','cubierta_aux':'656970',
}
TEXTURE={'rojo':'pintura','mortero':'pintura','pardo':'pintura','verde':'pintura','enlucido':'pintura','ladrillo':'hiladas','persiana':'lamas','azotea':'pavimento','teja':'tejas','zocalo':'hiladas','pav_claro':'pavimento','rojo_cubierta':'tejas'}
MATS={k:(v,.46 if k.startswith(('vidrio','cristal')) else .91,.07 if k.startswith(('vidrio','cristal','aluminio')) else 0.,TEXTURE.get(k)) for k,v in M.items()}

for mode in ('vent','tienda'):
 for k in range(7):MATS[f'{mode}{k}']=('ffffff',.52,.025,f'{mode}{k}')


def textures():
 rng=np.random.default_rng(1198); tex={}
 px=rng.integers(235,255,(128,128),dtype=np.uint8);tex['pintura']=Image.fromarray(px).convert('RGB')
 for k,v in [('hiladas',(237,232,228)),('lamas',(234,234,230)),('pavimento',(221,212,204)),('tejas',(228,218,210))]:
  im=Image.new('RGB',(128,128),v);d=ImageDraw.Draw(im)
  if k=='hiladas':
   for y in range(0,128,8):
    d.line((0,y,128,y),fill=(180,174,166))
    for x in range(-16,128,32):d.line((x+(y//8%2)*16,y,x+(y//8%2)*16,y+7),fill=(186,179,169))
  elif k=='lamas':
   for y in range(0,128,8):d.line((0,y,128,y),fill=(196,193,184))
  elif k=='pavimento':
   for a in range(0,128,32):d.line((0,a,128,a),fill='#bdb5a8');d.line((a,0,a,128),fill='#bab1a3')
  else:
   for a in range(0,128,32):d.line((0,a,128,a),fill='#af9885')
  tex[k]=im
 for mode in ('vent','tienda'):
  for i in range(7):
   bg=('71818a','655f58','7f9194','68767e','46545b','68757b','707973')[i] if mode=='vent' else ('35464a','3b5053','2e3c3e','52686a','998d77','45554f','353937')[i]
   im=Image.new('RGB',(256,192),'#a8a9a1' if mode=='vent' else '#454849'); d=ImageDraw.Draw(im)
   n=2 if i in (0,2,3,5) else 3
   for j in range(n):
    a=round(256*j/n);b=round(256*(j+1)/n)-1
    d.rectangle((a+5,5,b-3,186),fill='#525653');d.rectangle((a+9,9,b-6,182),fill='#'+bg)
    y=130 if mode=='vent' else 49
    d.line((a+7,y,b-5,y),fill='#969e98' if mode=='vent' else '#555b57',width=3)
    if mode=='vent' and i in (0,1,4):
     t=(48,93,152)[(i+j)%3]
     d.rectangle((a+9,9,b-6,t),fill='#b0a89a')
     for sy in range(11,t,5):d.line((a+9,sy,b-6,sy),fill='#9c958a')
    if mode=='tienda' and i in (4,6):
     d.rectangle((a+9,50,b-6,182),fill='#777b70')
     for sy in range(54,181,6):d.line((a+9,sy,b-6,sy),fill='#676a64')
   tex[f'{mode}{i}']=im
 return tex


def polys(g):return [x for x in getattr(g,'geoms',[g]) if x.geom_type=='Polygon' and x.area>.004]


def public_parts(ref,cid):
 d=json.loads((W/cid/'buildings_and_pois.json').read_text()); c=np.array(d['chunk_center_world_xz'])-ANCHOR
 b=next(b for b in d['buildings'] if b['ref_catastro']==ref)
 parts=[(p['height_m'],Polygon(np.array(p['outer_ring_local'])+c).buffer(0)) for p in b['parts']]
 return b,parts


def band_union(parts,h):
 # Cadastral boundaries can have millimetre seams. Keep courtyard holes and join
 # only over very small gaps; always intersect the larger measured footprint.
 return union_all([p for z,p in parts if z+1e-5>=h]).buffer(.045,join_style=2).buffer(-.045,join_style=2).simplify(.065,preserve_topology=True)


class Bay:
 def __init__(self,a,b,A,C):
  self.a=np.array(a,float); self.b=np.array(b,float); self.L=float(np.linalg.norm(self.b-self.a))
  self.t=(self.b-self.a)/self.L;self.n=np.array([self.t[1],-self.t[0]]);self.normal=(self.n[0],0,self.n[1]);self.A=A;self.C=C
 def v(self,w,h,d):
  a=self.a+w*self.t+d*self.n;return (a[0],h,a[1])
 def panel(self,mat,x0,x1,y0,y1,d=0,skin=None,texture=False):
  if x1-x0<.011 or y1-y0<.011:return
  uv=[(0,1),(1,1),(1,0),(0,0)] if texture else [(x0/.9,y0/1.9),(x1/.9,y0/1.9),(x1/.9,y1/1.9),(x0/.9,y1/1.9)]
  (skin or self.A).face(mat,[self.v(x0,y0,d),self.v(x1,y0,d),self.v(x1,y1,d),self.v(x0,y1,d)],uv,self.normal)
 def strip(self,mat,x0,x1,y0,y1,d0,d1):
  a,b,c,d=self.v(x0,y0,d0),self.v(x1,y0,d0),self.v(x1,y0,d1),self.v(x0,y0,d1)
  e,f,g,h=self.v(x0,y1,d0),self.v(x1,y1,d0),self.v(x1,y1,d1),self.v(x0,y1,d1)
  for q,n in [((d,c,g,h),self.normal),((a,b,f,e),tuple(-v for v in self.normal)),((e,f,g,h),(0,1,0)),((a,b,c,d),(0,-1,0)),((a,d,h,e),(-self.t[0],0,-self.t[1])),((b,c,g,f),(self.t[0],0,self.t[1]))]: self.A.face(mat,q,normal=n)
 def glass(self,x0,x1,y0,y1,depth,seed,store=False):
  # Painted, shuttered and glazed variants are baked facade textures; one
  # geometric inset per bay rather than coplanar decals dozens of triangles deep.
  name=f'{"tienda" if store else "vent"}{seed%7}'
  self.panel(name,x0,x1,y0,y1,depth,texture=True)
  n0=(-self.t[0],0,-self.t[1]);n1=(self.t[0],0,self.t[1])
  for x,n in ((x0,n1),(x1,n0)):
   self.A.face('chapa',[self.v(x,y0,0),self.v(x,y0,depth),self.v(x,y1,depth),self.v(x,y1,0)],normal=n)

 def storey(self,mat,y0,y1,width,lvl,balconies,podio=False):
  if self.L<1.04 or y1-y0<1.46:
   self.panel(mat,0,self.L,y0,y1);return
  n=max(1,round(self.L/width)); w=self.L/n; store=lvl<=1; near_ground=lvl==0
  for j in range(n):
   x0,x1=j*w,(j+1)*w; seed=int((self.a[0]*13+self.a[1]*27+7*j+41*lvl))%121
   am=x0+(min(.32,w*.19) if store else min(.42,w*.25));bm=x1-(min(.32,w*.19) if store else min(.42,w*.25))
   slab=balconies and not store and w>=1.86 and ((j+round(self.a[0]/8))%3==1 or n==1 and self.L>2.45)
   if slab:
    am=x0+.22;bm=x1-.22
   if podio and not store:
    am=x0+min(.43,w*.23);bm=x1-min(.45,w*.24)
    if self.L<2.35:
     self.panel(mat,0,self.L,y0,y1);return
   gy=y0+(.19 if near_ground else .55 if store or slab else .63 if podio else .82)
   gt=y1-(.62 if near_ground else .46 if store else .34 if podio else .56)
   if gt-gy<.61 or bm-am<.5:self.panel(mat,x0,x1,y0,y1);continue
   wall=('hormigon_bajo' if seed%7 in (0,1,4) else 'zocalo') if near_ground else 'hormigon' if store else mat
   self.panel(wall,x0,x1,y0,gy);self.panel(wall,x0,x1,gt,y1)
   self.panel(wall,x0,am,gy,gt);self.panel(wall,bm,x1,gy,gt)
   self.glass(am,bm,gy,gt,(-.135 if podio else -.10),seed,lvl==0)
   if podio and not store and n>=2:
    self.panel('pilastra_podio',x0+.045,x0+.16,y0+.04,y1-.04,.014)
   if not store:
    self.panel('linteo',am-.061,bm+.066,gy-.114,gy+.003,.035)
    if podio:
     self.panel('canto_podio',x0+.018,x1-.018,y1-.18,y1-.10,.018)
   if slab:
    self.strip(mat,x0+.16,x1-.16,y0+.32,y0+.51,-.055,.68)
    top=y0+1.37
    self.strip('baranda',x0+.18,x1-.18,top-.054,top,.626,.676)
    self.strip('baranda',x0+.18,x0+.223,top-.054,top,.022,.628)
    self.strip('baranda',x1-.223,x1-.18,top-.054,top,.022,.628)
    for k in range(max(3,round(w/.29))):
     u=x0+.183+k*(w-.41)/(max(3,round(w/.29))-1)
     self.panel('baranda',u,u+.048,y0+.495,top-.03,.654)
    for pos in (x0+.193,x1-.226):
     for u in (.19,.41):self.strip('baranda',pos,pos+.041,y0+.49,top-.03,u,u+.033)
   if near_ground and gt+.28<y1:
    self.strip('dintel',am-.07,bm+.07,gt+.055,gt+.29,-.01,.13)
    fascia=('escaparate_lona' if seed%9<=1 else 'rotulo_neutro')
    self.panel(fascia,am+.11,bm-.11,gt+.09,gt+.25,.136)


def bands(A,C,ref,b,parts,style,step,balc,whole):
 datum=round(float(np.median([q['base_elevation_m'] for q in b['parts']])),2)
 hts=sorted(set([0,4.5,7.6]+[h for h,_ in parts])); hts=[x for x in hts if x<=max(h for h,_ in parts)]
 f0=band_union(parts,hts[1]);
 for r in polys(f0):
  r=orient(r,1.0)
  for ring in (r.exterior,*r.interiors):
   for a,e in zip(ring.coords,list(ring.coords)[1:]):
    if math.dist(a,e)<.014:continue
    q=Bay(a,e,A,C);q.panel('zocalo',0,q.L,datum-2.3,datum);q.panel('physics',0,q.L,datum-2.3,datum,skin=C)
 for i,(low,high) in enumerate(zip(hts,hts[1:])):
  f=band_union(parts,high)
  upper=band_union(parts,hts[i+2]) if i+2<len(hts) else Polygon()
  for r in polys(f):
   r=orient(r,1.0)
   for ri,ring in enumerate((r.exterior,*r.interiors)):
    for a,e in zip(ring.coords,list(ring.coords)[1:]):
     if math.dist(a,e)<.014:continue
     q=Bay(a,e,A,C)
     q.panel('physics',0,q.L,datum+low,datum+high,skin=C)
     qq=style
     if ref=='3416101VP3131E' and low<=4.5:qq='hormigon'
     if ref=='3517009VP3131F' and q.L<4.5 and q.n[1]>.35:qq='ladrillo'
     if ref=='3517003VP3131F' and q.L>7 and q.n[0]<-.35:qq='verde'
     # Catastro levels above the podium are mostly 3.1 m. Preserve fenestration
     # through taller continuous wall intervals by stepping through real levels.
     podio=ref=='3416101VP3131E'
     mid=(q.a+q.b)*.5
     nx,nz=mid+q.n*.80
     outside=not whole.covers(Point(nx,nz))
     # Read the projecting gallery and recessed concrete bays on the street, not
     # through another body of the block at a setback or a shared party wall.
     if podio and outside and q.L>3.0 and low==0:
      for level,depth in ((datum+4.34,.71),(datum+7.43,.52)):
       if level>datum+5 and not (r.intersects(Point(*(mid-q.n*.45))) and upper.buffer(.38).covers(Point(*(mid-q.n*.62)))):continue
       q.strip('canto_podio',.07,q.L-.07,level-.17,level+.08,-.09,depth)
      if q.L>6.2 and not upper.buffer(.17).covers(Point(*(mid-q.n*.25))):
       q.strip('parapeto',.16,q.L-.16,datum+4.43,datum+5.28,-.07,.047)
     n=max(1,round((high-low)/3.1))
     if low==0:n=1
     for j in range(n):
      bot=datum+low+(high-low)*j/n; top=datum+low+(high-low)*(j+1)/n; lvl=max(0,round((bot-datum-1.4)/3.1))
      if high>=35.0 and r.area<22 or not outside and not podio and lvl>0: q.panel(qq,0,q.L,bot,top)
      else:q.storey(qq,bot,top,step,lvl,balc and r.area>26 and ri==0 and outside,podio)
   for roof in polys(r.difference(upper)):
    hp=datum+high
    rm=('pav_claro' if ref=='3416101VP3131E' else 'azotea') if high<=10.7 else ('rojo_cubierta' if ref=='3416101VP3131E' else 'gris_cubierta' if ref in {'3517003VP3131F','3517004VP3131F'} else 'teja')
    if high>24 and roof.area<30:rm='cubierta_aux'
    A.polygon(rm,roof,hp,.43);C.polygon('physics',roof,hp,.29)
    # An inset curb for the podium parapet. Restrict to reachable big terraces.
    if ref=='3416101VP3131E' and roof.area>36 and high==4.5:
     for outer in polys(roof.buffer(-.15,join_style=2)):
      for a,e in zip(outer.exterior.coords,list(outer.exterior.coords)[1:]):
       if math.dist(a,e)<.35:continue
       q=Bay(a,e,A,C);q.strip('baranda',.04,q.L-.04,hp-.018,hp+.88,-.038,.039)
 return f0


def cut_buildings(cid,zone):
 p=W/cid/'buildings_and_pois.json'; c=np.array(json.loads(p.read_text())['chunk_center_world_xz']); off=ANCHOR-c
 cut=translate(zone,float(off[0]),float(off[1])).buffer(.085);prepare(cut)
 p=W/cid/'buildings_mesh.bin'; raw=p.read_bytes(); magic,v,n=struct.unpack_from('<4sII',raw);assert (magic,v)==(b'GTAB',2)
 pos=12; out=bytearray(raw[:12]); k=0
 for _ in range(n):
  nv,ni=struct.unpack_from('<II',raw,pos);pos+=8
  a=np.frombuffer(raw,'<f4',nv*3,pos).reshape((nv,3)); vd=raw[pos:pos+24*nv];pos+=24*nv
  j=np.frombuffer(raw,'<i4',ni,pos).reshape((-1,3));pos+=4*ni
  keep=~intersects_xy(cut,a[:,0],a[:,2])[j].all(axis=1); k+=int((~keep).sum()); t=j[keep]
  out.extend(struct.pack('<II',nv,t.size)+vd+t.tobytes())
 assert pos==len(raw) and k<16000
 if k:p.write_bytes(out)
 print(cid,'trim GTAB',k)


def config():
 def write(p,v,i=2):p.write_text(json.dumps(v,ensure_ascii=False,indent=i)+'\n')
 p=ROOT/'assets/biblioteca/catalogo/indice.json'; j=json.loads(p.read_text());
 for name in [ID,ID+'_colision']:j['recursos']['modelos'][name]=f'assets/biblioteca/local/centro/{ID}/modelos/{name}.glb'
 write(p,j,1)
 p=ROOT/'assets/mapa/indice_zonas.json';j=json.loads(p.read_text());key=f'centro/{ID}'
 if key not in j['zonas']:j['zonas'].append(key)
 write(p,j)
 d=ROOT/'assets/mapa/zonas'/key; d.mkdir(exist_ok=True,parents=True)
 write(d/'zona.json',{'id':key,'nombre':'Eje comercial Castilla–Marqués de la Hermida','activa':True,'version':1})
 write(d/'objetos.json',{'items':[{'id':ID,'asset_id':ID,'pos_xz':ANCHOR.tolist(),'y_offset':0.0,'rot_deg':0.0,'scale':1,'snap_to_ground':False,'is_building':True,'collision_asset_id':ID+'_colision','collision_layer':4}]})


def main():
 A,C=Mesh(),Mesh()
 sourced={ref:public_parts(ref,cid) for ref,(cid,*_) in SPECS.items()}
 bounds=union_all([g for _,parts in sourced.values() for _,g in parts])
 for ref,(_,style,step,balcony) in SPECS.items():
  b,parts=sourced[ref]; own=union_all([g for _,g in parts]); bands(A,C,ref,b,parts,style,step,balcony,bounds.difference(own.buffer(.08)))
 path=ROOT/f'assets/biblioteca/local/centro/{ID}/modelos';path.mkdir(parents=True,exist_ok=True)
 glb(path/(ID+'.glb'),A,textures(),'gta_santander: Castilla–Marqués de la Hermida',materials=MATS,filter_collapsed=True)
 glb(path/(ID+'_colision.glb'),C,{},'gta_santander: Castilla–Marqués de la Hermida (colisión)',materials=MATS,filter_collapsed=True)
 for cid in ('c_25_09','c_25_10'):cut_buildings(cid,bounds)
 config()

if __name__=='__main__':main()
