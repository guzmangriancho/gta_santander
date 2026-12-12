"""Parque Atlantico de Las Llamas: lagoon + reedbeds + boardwalks + dressed paths.

Real data: OSM water/wetland/boardwalk/footway geometries (llamas_osm_data.json,
extracted from api.openstreetmap.org, ODbL) + the world terrain heightmaps for
levels. The lagoon/pond render as water planes just above the MDT surface (the
MDT already sits at the real water level, ~6.0-6.2 m). Trees (Atlantic species
rows, per the park design), mushroom park lamps and benches follow the real OSM
path network. Run: python pipeline/landmarks/llamas_parque.py
"""
from __future__ import annotations
import json, math
from collections import defaultdict
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from shapely import constrained_delaunay_triangles, prepare, contains_xy
from shapely.geometry import Polygon

ROOT = Path(__file__).resolve().parents[2]
DATA = json.loads((ROOT/'pipeline/landmarks/llamas_osm_data.json').read_text())
ANCHOR = np.array([-282.0, -1216.0])  # lagoon centroid, chunk c_28_14

MATS = {
 'agua':('1d4e5f',.22,.08,None), 'carrizal':('5a6137',.95,0,None),
 'tarima':('8a6b4a',.8,0,'madera'), 'poste':('4a4238',.8,.1,None),
 'physics':('ffffff',1.0,0,None),
}

def norm(v):
 a=np.asarray(v,float); return a/max(1e-12,np.linalg.norm(a))
def rgb(s):
 def lin(c): return c/12.92 if c<=.04045 else ((c+.055)/1.055)**2.4
 return [lin(int(s[i:i+2],16)/255) for i in (0,2,4)]+[1.]

class Mesh:
 def __init__(self): self.b=defaultdict(list)
 def face(self,m,pts,uv=None,normal=None):
  a,b,c=map(np.array,pts[:3]); n=norm(np.cross(b-a,c-a)) if normal is None else norm(normal)
  if abs(np.dot(np.cross(b-a,c-a),n))<1e-9:return
  if uv is None:
   axis=int(np.argmax(np.abs(n)))
   uv=[((p[0] if axis!=0 else p[2])/4,(p[2] if axis==1 else p[1])/4) for p in pts]
  ix=(0,1,2) if len(pts)==3 else (0,1,2,0,2,3)
  if np.dot(np.cross(b-a,c-a),n)<0: ix=tuple(i for k in range(0,len(ix),3) for i in (ix[k],ix[k+2],ix[k+1]))
  self.b[m].extend((*pts[i],*n,*uv[i]) for i in ix)
 def box(self,m,p,s,dy=0.):
  x,y,z=p; a,b,c=np.asarray(s)/2.; co,si=math.cos(dy),math.sin(dy)
  def pt(ix,iy,iz): return (x+co*ix*a+si*iz*c,y+iy*b,z-si*ix*a+co*iz*c)
  q=[pt(-1,-1,-1),pt(1,-1,-1),pt(1,-1,1),pt(-1,1,1),pt(-1,1,-1),pt(1,1,-1),pt(1,1,1),pt(-1,1,1)]
  for f in ((0,1,2,3),(4,7,6,5),(0,4,5,1),(1,5,6,2),(2,6,7,3),(3,7,4,0)):
   self.face(m,[q[i] for i in f])
 def polygon(self,m,poly,y,uvscale=.25):
  for t in constrained_delaunay_triangles(Polygon(poly)).geoms:
   pts=[(x,y,z) for x,z in list(t.exterior.coords)[:3]]
   uv=[(p[0]*uvscale,p[2]*uvscale) for p in pts]
   self.face(m,pts,uv,normal=(0,1,0))
 def strip(self,m,pts,w,y,th=0.14,posts=False):
  # deck strip along a polyline, constant level y
  for a,b in zip(pts,pts[1:]):
   a,b=np.array(a),np.array(b); d=b-a; L=np.linalg.norm(d)
   if L<.3: continue
   d/=L; u=np.array([d[1],-d[0]])*w/2
   A=np.array([a[0],y,a[1]]); B=np.array([b[0],y,b[1]])
   U=np.array([u[0],0,u[1]])
   self.face(m,[tuple(A-U),tuple(B-U),tuple(B+U),tuple(A+U)],normal=(0,1,0))
   self.face(m,[tuple(A-U),tuple(A+U),tuple(A+U-(0,th,0)),tuple(A-U-(0,th,0))])
   self.face(m,[tuple(B-U),tuple(B-U-(0,th,0)),tuple(B+U-(0,th,0)),tuple(B+U)])
   if posts:
    n=max(2,int(L/8)+1)
    for i in range(n):
     f=i/(n-1); c=A+(B-A)*f
     for sgn in (-1,1):
      p0=c+U*sgn*.8
      self.box('poste',(p0[0],y-th-.55,p0[2]),(.16,1.1,.16))

def pngs():
 out={}
 im=Image.new('RGB',(256,256),(138,107,74)); d=ImageDraw.Draw(im)
 rng=np.random.default_rng(5)
 for xx in range(0,256,32):
  tone=int(rng.normal(0,6))
  d.rectangle((xx,0,xx+31,255),fill=(138+tone,107+tone,74+tone//2))
  d.line((xx,0,xx,255),fill=(96,74,52),width=2)
 for yy in range(0,256,85): d.line((0,yy,255,yy),fill=(105,82,58),width=1)
 out['madera']=im
 return out

def glb(path,mesh,images,label,materials=None):
 """Write a landmark mesh using the supplied palette or the Las Llamas defaults."""
 import io, struct
 blob=bytearray(); g={'asset':{'version':'2.0','generator':label},'scene':0,'scenes':[{'nodes':[0]}],
  'nodes':[{'mesh':0}], 'meshes':[{'primitives':[]}],'materials':[],'bufferViews':[],'accessors':[],'buffers':[]}
 def view(content,target=None):
  blob.extend(b'\0'*((-len(blob))%4)); v={'buffer':0,'byteOffset':len(blob),'byteLength':len(content)}
  if target:v['target']=target
  g['bufferViews'].append(v);blob.extend(content);return len(g['bufferViews'])-1
 def attr(arr,ctype,t,target,minmax=False):
  arr=np.ascontiguousarray(arr); ac={'bufferView':view(arr.tobytes(),target),'componentType':ctype,'count':len(arr),'type':t}
  if minmax:ac.update(min=arr.min(axis=0).tolist(),max=arr.max(axis=0).tolist())
  g['accessors'].append(ac);return len(g['accessors'])-1
 imap={}
 for name,im in images.items():
  buf=io.BytesIO(); im.save(buf,'PNG'); b=buf.getvalue()
  v=view(b); g['images']=[*g.get('images',[]),{'bufferView':v,'mimeType':'image/png'}]
  g['samplers']=[{'magFilter':9729,'minFilter':9987,'wrapS':10497,'wrapT':10497}]
  g['textures']=[*g.get('textures',[]),{'sampler':0,'source':len(g['images'])-1}]
  imap[name]=len(g['textures'])-1
 mid={}
 for m,(hexc,rough,metal,tex) in (MATS if materials is None else materials).items():
  mat={'pbrMetallicRoughness':{'baseColorFactor':rgb(hexc),'roughnessFactor':rough,'metallicFactor':metal},'doubleSided':True}
  if tex and tex in imap:
   mat['pbrMetallicRoughness']['baseColorTexture']={'index':imap[tex]}; mat['pbrMetallicRoughness']['baseColorFactor']=[1,1,1,1]
  g['materials'].append(mat); mid[m]=len(g['materials'])-1
 for m,items in mesh.b.items():
  arr=np.array(items,dtype=np.float32).reshape(-1,8)
  prim={'attributes':{'POSITION':attr(arr[:,0:3],5126,'VEC3',1,True),'NORMAL':attr(arr[:,3:6],5126,'VEC3',1),
        'TEXCOORD_0':attr(arr[:,6:8],5126,'VEC2',1)},'indices':attr(np.arange(len(arr),dtype=np.uint32),5125,'SCALAR',1),'material':mid[m]}
  g['meshes'][0]['primitives'].append(prim)
 g['buffers']=[{'byteLength':len(blob)}]
 jb=json.dumps(g,separators=(',',':')).encode(); jb+=b' '*((-len(jb))%4)
 out=struct.pack('<III',0x46546C67,2,12+8+len(jb)+8+len(blob))+struct.pack('<II',len(jb),0x4E4F534A)+jb+struct.pack('<II',len(blob),0x004E4942)+bytes(blob)
 Path(path).write_bytes(out)
 print(path.name, {m:len(v)//6 for m,v in mesh.b.items()})

def resample(pts,step,first=None):
 out=[];acc=0.0; first=step if first is None else first
 for a,b in zip(pts,pts[1:]):
  d=math.hypot(b[0]-a[0],b[1]-a[1])
  if d<1e-6: continue
  t=first-acc
  while t<d:
   f=t/d; out.append((a[0]+(b[0]-a[0])*f,a[1]+(b[1]-a[1])*f,math.atan2(-(b[1]-a[1]),b[0]-a[0])))
   t+=step
  acc=d
 return out

def main():
 park=Polygon(DATA['park']); prepare(park)
 waters=[Polygon(w['pts']) for w in DATA['water']]
 for w in waters: prepare(w)
 A=Mesh(); C=Mesh()
 # 1. water bodies: lagoon + pond slightly above the MDT surface (MDT ~ water level)
 for wd in DATA['water']:
  y=6.10 if wd['kind']=='lagoon' else 6.28
  A.polygon('agua',wd['pts'],y,uvscale=.12)
 # 2. reedbeds a touch above the water
 for wd in DATA['water']:
  if wd['kind']=='reedbed':
   A.polygon('carrizal',wd['pts'],6.32,uvscale=.3)
 # 3. wooden boardwalks / tarimas over the wetland
 for bw in DATA['boardwalks']:
  A.strip('tarima',bw['pts'],3.0,6.65,posts=True)
  C.strip('physics',bw['pts'],3.0,6.55)
 # 4. trees, lamps, benches along the real OSM path network (>=60% inside the park)
 items=[];nt=0;nl=0;nb=0
 for fw in DATA['footways']:
  pts=fw['pts']
  inside=sum(1 for p in pts if contains_xy(park,p[0],p[1]))
  if inside<math.ceil(len(pts)*.6): continue
  def free(x,z):
   if not contains_xy(park,x,z): return False
   for wp in waters:
    if contains_xy(wp,x,z): return False
   return True
  for ri,(x,z,ang) in enumerate(resample(pts,26.0,first=13.0)):
   side=1 if ri%2 else -1
   lx,lz=x+math.sin(ang)*side*5.0, z+math.cos(ang)*side*5.0
   if not free(lx,lz): continue
   big=nt%3==0
   sp='castano_copa_extensa' if big else 'arbol_pereda'
   items.append({"id":f"llamas_arbol_{nt:03d}","asset_id":sp,"pos_xz":[round(lx,2),round(lz,2)],"rot_deg":round(math.degrees(ang*3.7)%360.,1),"scale":0.62 if big else 0.75,"snap_to_ground":True}); nt+=1
  for x,z,ang in resample(pts,90.0,first=45.0):
   lx,lz=x-math.sin(ang)*4.2, z-math.cos(ang)*4.2
   if not free(lx,lz): continue
   items.append({"id":f"llamas_farola_{nl:03d}","asset_id":"farola_parque_seta","pos_xz":[round(lx,2),round(lz,2)],"rot_deg":0.0,"scale":1,"snap_to_ground":True}); nl+=1
  for x,z,ang in resample(pts,110.0,first=55.0):
   bx,bz=x+math.sin(ang)*4.4, z+math.cos(ang)*4.4
   if not free(bx,bz): continue
   items.append({"id":f"llamas_banco_{nb:03d}","asset_id":"banco_rural_tablon","pos_xz":[round(bx,2),round(bz,2)],"rot_deg":round(math.degrees(ang),1),"scale":1,"snap_to_ground":True}); nb+=1
 print('trees',nt,'lamps',nl,'benches',nb)
 # 5. the GLB itself as one zone item
 outdir=ROOT/'assets/biblioteca/local/llamas/parque/modelos'; outdir.mkdir(parents=True,exist_ok=True)
 imgs=pngs()
 for m in list(A.b.keys()):
  A.b[m]=[ (px-ANCHOR[0],py,pz-ANCHOR[1],*rest) for (px,py,pz,*rest) in A.b[m]]
 for m in list(C.b.keys()):
  C.b[m]=[ (px-ANCHOR[0],py,pz-ANCHOR[1],*rest) for (px,py,pz,*rest) in C.b[m]]
 glb(outdir/'llamas_parque.glb',A,imgs,'gta_santander: Parque de Las Llamas (lamina de agua, carrizal, pasarelas)')
 glb(outdir/'llamas_colision.glb',C,imgs,'gta_santander: Parque de Las Llamas (colision pasarelas)')
 items.insert(0,{"id":"llamas_parque","asset_id":"llamas_parque","pos_xz":[float(ANCHOR[0]),float(ANCHOR[1])],"y_offset":0.0,"rot_deg":0.0,"scale":1,"snap_to_ground":False,"collision_asset_id":"llamas_colision","collision_layer":4})
 zdir=ROOT/'assets/mapa/zonas/llamas/parque'; zdir.mkdir(parents=True,exist_ok=True)
 (zdir/'zona.json').write_text(json.dumps({"id":"llamas/parque","nombre":"Parque Atlantico de Las Llamas: laguna, carrizal, pasarelas y arbolado","activa":True,"version":1},ensure_ascii=False,indent=2)+"\n")
 (zdir/'objetos.json').write_text(json.dumps({"items":items},ensure_ascii=False,indent=1)+"\n")
 ipath=ROOT/'assets/biblioteca/catalogo/indice.json'; idx=json.loads(ipath.read_text())
 m=idx['recursos']['modelos']
 m['llamas_parque']='assets/biblioteca/local/llamas/parque/modelos/llamas_parque.glb'
 m['llamas_colision']='assets/biblioteca/local/llamas/parque/modelos/llamas_colision.glb'
 ipath.write_text(json.dumps(idx,ensure_ascii=False,indent=1)+"\n")
 zpath=ROOT/'assets/mapa/indice_zonas.json'; zi=json.loads(zpath.read_text())
 if 'llamas/parque' not in zi['zonas']: zi['zonas'].append('llamas/parque')
 zpath.write_text(json.dumps(zi,ensure_ascii=False,indent=2)+"\n")
 (ROOT/'game/landmarks/llamas_parque').mkdir(parents=True,exist_ok=True)
 (ROOT/'game/landmarks/llamas_parque/origen.json').write_text(json.dumps({'origen_local_xz':[float(ANCHOR[0]),float(ANCHOR[1])],'giro_y_grados':0.0,'ref':'Parque de Las Llamas: geometria OSM (agua/pasarelas/caminos), niveles del MDT (sin recorte de extrusion)'},ensure_ascii=False,indent=1)+"\n")
 print('llamas zone items:',len(items))

if __name__=='__main__':main()
