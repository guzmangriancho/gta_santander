"""Build the Centro Civico Tabacalera (antiguo Deposito de Tabacos Elaborados,
calle Antonio Lopez 36, fachada a Marques de la Hermida) from Catastro 4419013VP3141G.

Rationalist block (1958, Juan Jose Resines del Castillo; DOCOMOMO): four-floor
warehouse slab plus tower, rebuilt after the 2021 rehab (FDA Arquitectos):
ribbon windows with sun-break lamas, ground-floor glass salon, walkable roof
mirador and the interior atrium with the 17x32 m vertical garden (green wall
crossed by white beams), open to the sky.
References: Ayuntamiento de Santander (2021 opening + Ortega-Alloza mention),
El Diario Montanes (2016), Cantabria Economica (2021), PNOA orthophoto.
"""
from __future__ import annotations
import json, math, os, struct
from collections import defaultdict
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from shapely import union_all, constrained_delaunay_triangles, intersects_xy, prepare
from shapely.geometry import Polygon, box as rect
from shapely.geometry.polygon import orient

ROOT = Path(__file__).resolve().parents[2]
CH = ROOT/'data/processed/world/chunks/c_27_10'
CHUNKS_TRIM = ['c_27_10']
REF = '4419013VP3141G'
ANCHOR = np.array([-875.0, 709.0])          # world XZ anchor = parcel centre
MATS = {
 'render':('e9e3d5',.9,0,None),           # white rationalist render
 'glass':('26333a',.45,.35,None),
 'lama':('c9c2b2',.85,0,None),            # concrete sun-break slats
 'jardin':('4a6a3a',.95,0,'jardin'),      # vertical garden with white beams
 'hierro':('2a2d33',.6,.5,None),
 'door':('1e2429',.6,.3,None),
 'stone':('cfc5ae',.92,0,None),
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
 def beam(self,m,a,b,w,d=None):
  a,b=np.array(a),np.array(b); d=d or w; v=norm(b-a)
  if np.linalg.norm(b-a)<1e-5:return
  u=norm(np.cross(v,(0,1,0) if abs(v[1])<.94 else (1,0,0)))*w*.5
  k=norm(np.cross(v,u))*d*.5
  q=[ap+off for ap in (a,b) for off in (-u-k,u-k,u+k,-u+k)]
  for f in ((0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)):
   self.face(m,[q[i] for i in f])
 def polygon(self,m,poly,y,uvscale=.25):
  for t in constrained_delaunay_triangles(poly).geoms:
   pts=[(x,y,z) for x,z in list(t.exterior.coords)[:3]]
   uv=[(p[0]*uvscale,p[2]*uvscale) for p in pts]
   self.face(m,pts,uv,normal=(0,1,0))
 def sloped(self,m,poly,yfn,uvscale=.35):
  """Triangulated polygon with per-vertex y from yfn(x,z)."""
  for t in constrained_delaunay_triangles(poly).geoms:
   pts=[(x,yfn(x,z),z) for x,z in list(t.exterior.coords)[:3]]
   uv=[(p[0]*uvscale,p[2]*uvscale) for p in pts]
   self.face(m,pts,uv)

def glb(path,mesh,images,label):
 import io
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
 for name in sorted(mesh.b):
  entries=mesh.b[name]
  if not entries:continue
  c,r,m,tex=MATS[name]; attrs={'baseColorFactor':rgb(c),'metallicFactor':m,'roughnessFactor':r}
  if tex:
   if tex not in imap:
    f=io.BytesIO();images[tex].save(f,format='PNG',optimize=True)
    g.setdefault('images',[]).append({'bufferView':view(f.getvalue()),'mimeType':'image/png','name':tex})
    g.setdefault('textures',[]).append({'source':len(g['images'])-1});imap[tex]=len(g['textures'])-1
   attrs['baseColorTexture']={'index':imap[tex]}
  mat={'name':name,'pbrMetallicRoughness':attrs,'doubleSided':False}
  g['materials'].append(mat)
  vs,idx=np.unique(np.round(np.asarray(entries,dtype=np.float32),5),axis=0,return_inverse=True)
  p=attr(np.ascontiguousarray(vs[:,:3]),5126,'VEC3',34962,True)
  n=attr(np.ascontiguousarray(vs[:,3:6]),5126,'VEC3',34962)
  t=attr(np.ascontiguousarray(vs[:,6:]),5126,'VEC2',34962)
  idx=idx.astype('<u2' if len(vs)<65536 else '<u4'); ix=attr(idx,5123 if idx.itemsize==2 else 5125,'SCALAR',34963)
  g['meshes'][0]['primitives'].append({'attributes':{'POSITION':p,'NORMAL':n,'TEXCOORD_0':t},'indices':ix,'material':len(g['materials'])-1})
  print(f'{path.stem}: {name:9} {len(vs):6} verts {len(idx)//3:6} tris')
 blob.extend(b'\0'*((-len(blob))%4));g['buffers']=[{'byteLength':len(blob)}]
 text=json.dumps(g,separators=(',',':')).encode();text+=b' '*((-len(text))%4)
 path.write_bytes(struct.pack('<4sII',b'glTF',2,28+len(text)+len(blob))+struct.pack('<I4s',len(text),b'JSON')+text+struct.pack('<I4s',len(blob),b'BIN\0')+blob)

def largest(geom):
 if geom.is_empty: return geom
 if geom.geom_type=='Polygon': return geom
 polys=[g for g in getattr(geom,'geoms',[]) if g.geom_type=='Polygon']
 return max(polys,key=lambda g:g.area) if polys else geom

def cad_parts():
 d=json.loads((CH/'buildings_and_pois.json').read_text()); cxz=d['chunk_center_world_xz']
 b=next(b for b in d['buildings'] if b['ref_catastro']==REF)
 parts=[]
 for p in b['parts']:
  pid=p['part_id'].split('_')[-1]
  poly=Polygon([(x+cxz[0]-ANCHOR[0],z+cxz[1]-ANCHOR[1]) for x,z in p['outer_ring_local']]).buffer(0)
  parts.append((pid,float(p['base_elevation_m']),float(p['height_m']),poly))
 return parts,d

def trim_merged_buildings(shell_local):
 from shapely import affinity
 cc=json.loads((CH/'buildings_and_pois.json').read_text())['chunk_center_world_xz']
 shell_chunk=affinity.translate(shell_local,xoff=float(ANCHOR[0]-cc[0]),yoff=float(ANCHOR[1]-cc[1]))
 zone=shell_chunk.buffer(.055);prepare(zone); removed=0
 for cid in CHUNKS_TRIM:
  path=ROOT/'data/processed/world/chunks'/cid/'buildings_mesh.bin'
  if not path.exists(): continue
  src=path.read_bytes(); magic,ver,count=struct.unpack_from('<4sII',src);at=12
  assert (magic,ver)==(b'GTAB',2) and count in (3,4,12)
  out=bytearray(src[:12])
  for _ in range(count):
   nv,ni=struct.unpack_from('<II',src,at);at+=8
   vs=np.frombuffer(src,dtype='<f4',offset=at,count=nv*3).reshape(-1,3)
   xyz=src[at:at+24*nv];at+=24*nv
   ind=np.frombuffer(src,dtype='<i4',offset=at,count=ni).reshape(-1,3);at+=ni*4
   flag=intersects_xy(zone,vs[:,0],vs[:,2]); filt=flag[ind].all(axis=1); removed+=int(filt.sum()); clean=ind[~filt]
   out+=struct.pack('<II',nv,clean.size)+xyz+clean.astype('<i4').tobytes()
  assert at==len(src)
  path.write_bytes(out)
 assert removed==0 or 100<removed<30000,removed
 print('Removed tabacalera extrusion faces:',removed)

def pngs():
 out={}
 # Vertical garden: mixed tropical greens (the 17x32 m living wall; white
 # original beams cross it, added as geometry in build()).
 im=Image.new('RGB',(256,256),(74,106,58)); d=ImageDraw.Draw(im)
 import random; random.seed(5)
 greens=[(58,92,46),(74,106,58),(92,124,66),(66,98,70),(110,132,72),(48,80,40),(86,116,80),(124,140,88)]
 for _ in range(2600):
  x=random.randint(0,255); y=random.randint(0,255); c=random.choice(greens)
  r=random.randint(1,4)
  d.ellipse((x-r,y-r,x+r,y+r),fill=c)
 out['jardin']=im
 return out

def ribbon_floor(A,C,ring,y0,h,floors,glass_from=.9):
 """Rationalist facade: per floor a recessed ribbon window band with a thin
 concrete lama above it, over white render."""
 for a,b in zip(ring,ring[1:]):
  a,b=np.array(a),np.array(b); L=np.linalg.norm(b-a)
  if L<.5: continue
  n=norm(np.array([b[1]-a[1],0,-(b[0]-a[0])]))
  u=b-a
  pts=[(a[0],y0,a[1]),(b[0],y0,b[1]),(b[0],y0+h,b[1]),(a[0],y0+h,a[1])]
  A.face('render',pts,normal=n); C.face('physics',pts,normal=n)
  if L<2.6: continue
  fl=h/floors
  for f in range(1 if floors>2 else 0,floors):
   yb=y0+f*fl+glass_from; yt=yb+fl-1.35
   if yt<=yb: continue
   o=a+u*.06; p=a+u*.94
   inset=n*.14
   A.face('glass',[(o[0]+inset[0],yb,o[1]+inset[2]),(p[0]+inset[0],yb,p[1]+inset[2]),
                   (p[0]+inset[0],yt,p[1]+inset[2]),(o[0]+inset[0],yt,o[1]+inset[2])],normal=n)
   A.beam('lama',(o[0]+n[0]*.30,yt+.12,o[1]+n[2]*.30),(p[0]+n[0]*.30,yt+.12,p[1]+n[2]*.30),.16,.20)

def build():
 A=Mesh(); C=Mesh()
 parts,_=cad_parts()
 base=min(y0 for _,y0,_,_ in parts)
 shell=union_all([p for _,_,_,p in parts]).buffer(0)
 minx,miny,maxx,maxy=shell.bounds
 slab_ring=None
 for pid,y0,h,poly in parts:
  if h<1: continue
  y1=y0+h
  atrium=None
  if 14<h<18 and poly.area>500:
   cx0,cy0,cx1,cy1=poly.bounds
   atrium=rect(cx0+8,cy0+9,cx0+22,cy0+24)
   poly=largest(poly.difference(atrium))
  ring=list(orient(poly,sign=1.).exterior.coords)
  floors=max(1,round(h/3.4))
  ribbon_floor(A,C,ring,y0,h,floors)
  A.polygon('render',poly,y1-.02)
  C.polygon('physics',poly,y1-.02)
  for a,b in zip(ring,ring[1:]):
   if math.hypot(b[0]-a[0],b[1]-a[1])<.05: continue
   A.beam('lama',(a[0],y1+.15,a[1]),(b[0],y1+.15,b[1]),.24,.35)
  if atrium is not None:
   slab_ring=(poly,y0,h)
   ar=list(orient(atrium,sign=-1.).exterior.coords)
   zx0,zy0,zx1,zy1=atrium.bounds
   for a,b in zip(ar,ar[1:]):
    a,b=np.array(a),np.array(b)
    if np.linalg.norm(b-a)<.05: continue
    n=norm(np.array([b[1]-a[1],0,-(b[0]-a[0])]))
    pts=[(a[0],y0,a[1]),(b[0],y0,b[1]),(b[0],y1-.02,b[1]),(a[0],y1-.02,a[1])]
    if abs(a[1]-zy0)<.01 and abs(b[1]-zy0)<.01:
     A.face('jardin',pts,normal=n)
     for tt in (.25,.5,.75):
      q=a+(b-a)*tt
      A.beam('render',(q[0],y0,q[1]),(q[0],y1-.02,q[1]),.3,.24)
     for yy in (y0+h*.33,y0+h*.66):
      A.beam('render',(a[0],yy,a[1]),(b[0],yy,b[1]),.3,.24)
    else:
     A.face('glass',pts,normal=n)
 # Ground-floor glass salon along the south (Hermida) facade + entrance canopy.
 slab=max(((y0,h,poly) for _,y0,h,poly in parts if 14<h<18),key=lambda t:t[2].area)
 sy0,sh,spoly=slab
 b0,b1,b2,b3=spoly.bounds
 zs=b3
 A.box('glass',((b0+b2)/2,base+1.7,zs-.15),(b2-b0-6,3.4,.3))
 A.box('render',((b0+b2)/2,base+3.85,zs-1.3),(10.0,.4,2.6))
 A.face('door',[((b0+b2)/2-1.3,base,zs-.3),((b0+b2)/2+1.3,base,zs-.3),((b0+b2)/2+1.3,base+2.7,zs-.3),((b0+b2)/2-1.3,base+2.7,zs-.3)],normal=(0,0,1))
 # Roof mirador: glass railing around the slab roof + small pavilion.
 yrail=sy0+sh
 rr=list(orient(spoly,sign=1.).exterior.coords)
 for a,b in zip(rr,rr[1:]):
  a,b=np.array(a),np.array(b)
  if np.linalg.norm(b-a)<.5: continue
  n=norm(np.array([b[1]-a[1],0,-(b[0]-a[0])]))
  A.face('glass',[(a[0],yrail,a[1]),(b[0],yrail,b[1]),(b[0],yrail+1.1,b[1]),(a[0],yrail+1.1,a[1])],normal=n)
 A.box('render',((b0+b2)/2-8,yrail+1.7,b1+4),(9.0,3.4,7.0))
 A.box('glass',((b0+b2)/2-8,yrail+1.3,b1+7.6),(8.2,2.2,.25))
 return A,C,shell

def zone_files(shell):
 zdir=ROOT/'assets/mapa/zonas/centro/tabacalera'; zdir.mkdir(parents=True,exist_ok=True)
 (zdir/'zona.json').write_text(json.dumps({"id":"centro/tabacalera","nombre":"Centro Cívico Tabacalera (antiguo Depósito de Tabacos Elaborados)","activa":True,"version":1},ensure_ascii=False,indent=2)+"\n")
 items=[{"id":"tabacalera","asset_id":"tabacalera","pos_xz":[float(ANCHOR[0]),float(ANCHOR[1])],"y_offset":0.0,"rot_deg":0.0,"scale":1,"snap_to_ground":False,"is_building":True,"collision_asset_id":"tabacalera_colision","collision_layer":4}]
 (zdir/'objetos.json').write_text(json.dumps({"items":items},ensure_ascii=False,indent=1)+"\n")
 ipath=ROOT/'assets/biblioteca/catalogo/indice.json'; idx=json.loads(ipath.read_text())
 m=idx['recursos']['modelos']
 m['tabacalera']='assets/biblioteca/local/centro/tabacalera/modelos/tabacalera.glb'
 m['tabacalera_colision']='assets/biblioteca/local/centro/tabacalera/modelos/tabacalera_colision.glb'
 ipath.write_text(json.dumps(idx,ensure_ascii=False,indent=1)+"\n")
 zpath=ROOT/'assets/mapa/indice_zonas.json'; zi=json.loads(zpath.read_text())
 if 'centro/tabacalera' not in zi['zonas']: zi['zonas'].append('centro/tabacalera')
 zpath.write_text(json.dumps(zi,ensure_ascii=False,indent=2)+"\n")
 print('tabacalera zone items:',len(items))

def main():
 outdir=ROOT/'assets/biblioteca/local/centro/tabacalera/modelos'; outdir.mkdir(parents=True,exist_ok=True)
 if not os.environ.get('NO_RESTORE'):
  for cid in CHUNKS_TRIM:
   pr=Path(f'/tmp/piq0/data/processed/world/chunks/{cid}/buildings_mesh.bin')
   if pr.exists(): (ROOT/'data/processed/world/chunks'/cid/'buildings_mesh.bin').write_bytes(pr.read_bytes())
 A,C,shell=build()
 trim_merged_buildings(shell)
 imgs=pngs()
 glb(outdir/'tabacalera.glb',A,imgs,'gta_santander: Centro Civico Tabacalera (antiguo Deposito de Tabacos Elaborados)')
 glb(outdir/'tabacalera_colision.glb',C,imgs,'gta_santander: Centro Civico Tabacalera (colision)')
 zone_files(shell)
 (ROOT/'game/landmarks/tabacalera').mkdir(parents=True,exist_ok=True)
 (ROOT/'game/landmarks/tabacalera/origen.json').write_text(json.dumps({'origen_local_xz':[float(ANCHOR[0]),float(ANCHOR[1])],'giro_y_grados':0.0,'ref':'Catastro 4419013VP3141G (Centro Civico Tabacalera / antiguo Deposito de Tabacos Elaborados, calle Antonio Lopez 36)'},ensure_ascii=False,indent=1)+"\n")

if __name__=='__main__':main()
