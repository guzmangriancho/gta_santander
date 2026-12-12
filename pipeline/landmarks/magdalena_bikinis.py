"""Dress Playa de Bikinis (south shore of the Magdalena peninsula): reusable beach assets.

New catalogued library assets (reusable anywhere): sombrilla_playa, toalla_playa and
pasarela_madera under assets/biblioteca/comun/modelos/playa/. The zone places umbrellas
and towels on the real sand line and a wooden walkway to the water.
Run: python pipeline/landmarks/magdalena_bikinis.py
"""
from __future__ import annotations
import json, math, random, struct
from collections import defaultdict
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
MATS = {
 'tela_roja':('c94f3d',.9,0,None), 'tela_blanca':('f2eee2',.9,0,None),
 'mastil':('8a8178',.6,.5,None), 'toalla':('3f7f8f',.95,0,None),
 'madera':('a98963',.88,0,'madera'), 'physics':('ffffff',1.0,0,None),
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

def sombrilla():
 A=Mesh()
 A.beam('mastil',(0,0,0),(0,2.3,0),.06)
 A.beam('mastil',(0,2.3,0),(0,2.62,0),.035)
 n=10
 for i in range(n):
  a,b=2*math.pi*i/n,2*math.pi*(i+1)/n
  m='tela_roja' if i%2 else 'tela_blanca'
  A.face(m,[(0,2.55,0),(1.55*math.cos(a),1.9,1.55*math.sin(a)),(1.55*math.cos(b),1.9,1.55*math.sin(b))])
  A.face(m,[(0,2.55,0),(1.55*math.cos(b),1.9,1.55*math.sin(b)),(1.55*math.cos(a),1.9,1.55*math.sin(a))][::-1])
 return A

def toalla():
 A=Mesh()
 A.box('toalla',(0,.035,0),(1.9,.07,.95))
 A.box('toalla',(0,.1,-.28),(.6,.14,.3))
 return A

def pasarela():
 A=Mesh(); L=26.0
 for i in range(int(L/.55)):
  A.box('madera',(0,.12,-L/2+i*.55),(1.7,.09,.48))
 for sgn in (-1,1):
  A.beam('madera',(sgn*.75,.05,-L/2),(sgn*.75,.05,L/2),.12)
  for z in np.arange(-L/2,L/2,3.2):
   A.box('madera',(sgn*.75,-.25,z),(.14,.7,.14))
 return A

def pngs():
 rng=np.random.default_rng(5)
 g=np.uint8(np.clip(rng.normal(150,6,(256,256)),0,255))
 im=Image.fromarray(np.stack([g,g,g],2).astype('uint8')); dd=ImageDraw.Draw(im)
 for y in range(0,256,18): dd.line((0,y,255,y),fill=(112,112,112),width=2)
 return {'madera':im}

def glb(path,mesh,images,gen):
 import io
 blob=bytearray(); g={'asset':{'version':'2.0','generator':gen},'scene':0,'scenes':[{'nodes':[0]}],
  'nodes':[{'mesh':0}], 'meshes':[{'primitives':[]}],'materials':[],'bufferViews':[],'accessors':[],'buffers':[]}
 def view(content,target=None):
  blob.extend(b'\0'*((-len(blob))%4)); v={'buffer':0,'byteOffset':len(blob),'byteLength':len(content)}
  if target:v['target']=target
  g['bufferViews'].append(v);blob.extend(content);return len(g['bufferViews'])-1
 def attr(arr,ctype,t,target,minmax=False):
  ac={'bufferView':view(arr.tobytes(),target),'componentType':ctype,'count':len(arr),'type':t}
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
  g['materials'].append({'name':name,'pbrMetallicRoughness':attrs,'doubleSided':name.startswith('tela')})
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

# Sand line sampled from the terrain shoreline (southern land edge per x).
SAND=[(2450,-632),(2470,-633),(2490,-632),(2510,-630),(2530,-627),(2555,-614),(2580,-597),(2605,-584),(2630,-567),(2655,-557)]

def zone_files():
 zdir=ROOT/'assets/mapa/zonas/magdalena/bikinis'; zdir.mkdir(parents=True,exist_ok=True)
 (zdir/'zona.json').write_text(json.dumps({"id":"magdalena/bikinis","nombre":"Playa de Bikinis","activa":True,"version":1},ensure_ascii=False,indent=2)+"\n")
 rng=random.Random(31); items=[]
 for i,(x,z) in enumerate(SAND):
  jx,jz=x+rng.uniform(-2,2),z+rng.uniform(-2,2)
  items.append({"id":f"sombrilla_{i:02d}","asset_id":"sombrilla_playa","pos_xz":[round(jx,2),round(jz,2)],"rot_deg":round(rng.uniform(0,360),1),"scale":round(rng.uniform(.9,1.12),2),"snap_to_ground":True})
  items.append({"id":f"toalla_{i:02d}","asset_id":"toalla_playa","pos_xz":[round(jx+rng.uniform(-2.6,2.6),2),round(jz+rng.uniform(-2.2,2.2),2)],"rot_deg":round(rng.uniform(0,360),1),"scale":1,"snap_to_ground":True})
 items.append({"id":"pasarela_bikinis","asset_id":"pasarela_madera","pos_xz":[2520.0,-640.0],"rot_deg":2.0,"scale":1,"snap_to_ground":True})
 (zdir/'objetos.json').write_text(json.dumps({"items":items},ensure_ascii=False,indent=1)+"\n")
 ipath=ROOT/'assets/biblioteca/catalogo/indice.json'; idx=json.loads(ipath.read_text())
 m=idx['recursos']['modelos']
 m['sombrilla_playa']='assets/biblioteca/comun/modelos/playa/sombrilla_playa.glb'
 m['toalla_playa']='assets/biblioteca/comun/modelos/playa/toalla_playa.glb'
 m['pasarela_madera']='assets/biblioteca/comun/modelos/playa/pasarela_madera.glb'
 ipath.write_text(json.dumps(idx,ensure_ascii=False,indent=1)+"\n")
 zpath=ROOT/'assets/mapa/indice_zonas.json'; zi=json.loads(zpath.read_text())
 if 'magdalena/bikinis' not in zi['zonas']: zi['zonas'].append('magdalena/bikinis')
 zpath.write_text(json.dumps(zi,ensure_ascii=False,indent=2)+"\n")
 print('bikinis zone items:',len(items))

def main():
 outdir=ROOT/'assets/biblioteca/comun/modelos/playa'; outdir.mkdir(parents=True,exist_ok=True)
 imgs=pngs()
 glb(outdir/'sombrilla_playa.glb',sombrilla(),imgs,'gta_santander: sombrilla de playa')
 glb(outdir/'toalla_playa.glb',toalla(),imgs,'gta_santander: toalla de playa')
 glb(outdir/'pasarela_madera.glb',pasarela(),imgs,'gta_santander: pasarela de madera')
 zone_files()

if __name__=='__main__':main()
