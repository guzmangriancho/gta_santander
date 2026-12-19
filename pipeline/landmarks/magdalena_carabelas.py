"""Build the three galleons of the El Hombre y la Mar museum (Peninsula de la Magdalena).

One reusable galleon asset (assets/biblioteca/comun/modelos/naval/galeon.glb) placed three
times on the museum terrace over the cliff, prows facing the Cantabrico (north), as the
real Vital Alsar ships stand. Run: python pipeline/landmarks/magdalena_carabelas.py
"""
from __future__ import annotations
import json, math, struct
from collections import defaultdict
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from shapely import constrained_delaunay_triangles
from shapely.geometry import Polygon

ROOT = Path(__file__).resolve().parents[2]
MATS = {
 'casco':('4f3826',.82,0,'madera'), 'casco2':('7a5a3a',.82,0,'madera'),
 'cubierta':('a98963',.88,0,'madera'), 'mastil':('3f2e1e',.85,0,None),
 'vela':('e8e0cc',.9,0,None), 'soporte':('6b5335',.9,0,None),
 'glass':('2e3a3d',.5,.3,None), 'gold':('c9a44a',.6,.4,None),
 'flagwhite':('eef0e6',.88,0,None), 'physics':('ffffff',1.0,0,None),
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
  q=[pt(-1,-1,-1),pt(1,-1,-1),pt(1,-1,1),pt(-1,-1,1),pt(-1,1,-1),pt(1,1,-1),pt(1,1,1),pt(-1,1,1)]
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

# Hull sections: (x, half_beam, deck_y, keel_y), stern -> bow. Length 22 m.
SECTIONS=[(-11.0,.9,5.0,1.4),(-8.5,2.5,4.6,.5),(-4.5,3.1,4.2,0.0),(0.0,3.2,4.0,-.2),(4.5,2.9,4.2,0.0),(8.0,2.1,4.7,.7),(10.5,.8,5.3,1.6)]

def hull(A,C):
 # cross-section points per section (port to starboard over the bottom)
 def sec(s):
  x,hb,dy,ky=s
  return [(x,dy+1.0,-hb),(x,dy-.6,-hb*.99),(x,ky+.7,-hb*.62),(x,ky,0.0),(x,ky+.7,hb*.62),(x,dy-.6,hb*.99),(x,dy+1.0,hb)]
 rings=[sec(s) for s in SECTIONS]
 for r0,r1 in zip(rings,rings[1:]):
  for i in range(6):
   face=[r0[i],r0[i+1],r1[i+1],r1[i]]
   # Section runs port -> keel -> starboard; its exterior is on the other side.
   face.reverse()
   A.face('casco2' if i in (1,4) else 'casco',face)
   C.face('physics',face)
 # Close both ends using the section outline, not the first four vertices.
 for ring, outward in ((rings[0],(-1,0,0)), (rings[-1],(1,0,0))):
  cap=Polygon([(y,z) for x,y,z in ring])
  for tri in constrained_delaunay_triangles(cap).geoms:
   pts=[(ring[0][0],y,z) for y,z in list(tri.exterior.coords)[:3]]
   A.face('casco2',pts,normal=outward)
   C.face('physics',pts,normal=outward)
 deck=Polygon([(x,z) for x,hb,dy,ky in SECTIONS for z in (-hb*.98,)]+[(x,hb*.98) for x,hb,dy,ky in reversed(SECTIONS)])
 dy=min(s[2] for s in SECTIONS)
 for x,hb,dyy,ky in SECTIONS[:1]: pass
 A.polygon('cubierta',deck,4.05,uvscale=.35)
 C.polygon('physics',deck,4.05)
 return deck

def castles(A,C):
 # sterncastle: two levels over the stern, with lit windows on the transom face
 A.box('casco2',(-8.6,6.1,0),(4.8,4.2,4.6)); C.box('physics',(-8.6,6.1,0),(4.8,4.2,4.6))
 A.box('casco',(-8.9,9.3,0),(3.6,2.6,3.6)); C.box('physics',(-8.9,9.3,0),(3.6,2.6,3.6))
 A.box('cubierta',(-8.9,10.75,0),(3.9,.3,3.9))
 for i in range(3):
  A.box('glass',(-10.75,7.3,-1.2+i*1.2),(.1,1.0,.8))
 A.box('gold',(-10.78,6.0,0),(.08,.5,2.6))
 # forecastle
 A.box('casco2',(7.9,6.0,0),(3.6,2.8,3.2)); C.box('physics',(7.9,6.0,0),(3.6,2.8,3.2))
 A.box('cubierta',(7.9,7.55,0),(3.9,.3,3.5))

def masts(A,C):
 # fore and main masts with two square sails each, slightly billowed
 for mx,h,yards in ((4.2,15.5,[(13.4,7.5),(10.6,6.4)]),(-2.6,17.5,[(15.2,8.6),(12.2,7.2)])):
  A.beam('mastil',(mx,4.6,0),(mx,h,0),.22)
  A.beam('mastil',(mx,h,0),(mx,h+1.8,0),.12)
  for yy,span in yards:
   A.beam('mastil',(mx,yy,-span/2),(mx,yy,span/2),.14)
   # sail: 4x3 grid billowed forward (+x)
   for i in range(4):
    for j in range(3):
     z0=-span/2+span*i/4; z1=-span/2+span*(i+1)/4
     y0=yy-.15-(yy-3.2- .15)*j/3*.55; y1=yy-.15-(yy-3.2-.15)*(j+1)/3*.55
     b0=math.sin(math.pi*(i+.5)/4)*1.1; b1=b0
     A.face('vela',[(mx+b0,y0,z0),(mx+b1,y1,z0),(mx+b1,y1,z1),(mx+b0,y0,z1)])
 # mizzen beam on the sterncastle + bowsprit
 A.beam('mastil',(-8.9,10.6,0),(-8.9,13.6,0),.14)
 A.beam('mastil',(10.6,5.6,0),(14.8,8.2,0),.13)
 # white flag on the main mast
 for k in range(3):
  A.face('flagwhite',[(-2.6,19.0-k*.3,0),(-2.6,19.0-(k+1)*.3,0),(-1.6,18.85-(k+1)*.3,-.15),(-1.6,18.85-k*.3,-.15)])

def cradle(A):
 # wooden props and keel blocks: the ships stand on land on the museum terrace
 for x in (-7.5,-2.5,2.5,7.0):
  A.box('soporte',(x,.5,0),(1.2,1.0,1.6))
  for sgn in (-1,1):
   A.beam('soporte',(x,0.0,sgn*2.6),(x,2.6,sgn*.9),.3)

def pngs():
 rng=np.random.default_rng(77)
 out={}
 g=np.uint8(np.clip(rng.normal(150,6,(256,256)),0,255))
 im=Image.fromarray(np.stack([g,g,g],2).astype('uint8')); dd=ImageDraw.Draw(im)
 for y in range(0,256,18): dd.line((0,y,255,y),fill=(110,110,110),width=2)
 out['madera']=im
 return out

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
  mat={'name':name,'pbrMetallicRoughness':attrs,'doubleSided':name in ('vela','flagwhite')}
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

def zone_files():
 zdir=ROOT/'assets/mapa/zonas/magdalena/carabelas'; zdir.mkdir(parents=True,exist_ok=True)
 (zdir/'zona.json').write_text(json.dumps({"id":"magdalena/carabelas","nombre":"Museo El Hombre y la Mar (galeones de Vital Alsar)","activa":True,"version":1},ensure_ascii=False,indent=2)+"\n")
 # Three ships in a row along the terrace over the cliff, prows facing north (-z, the Cantabrico).
 ships=[((2437.0,-929.0),1.0,86.0),((2463.0,-933.0),.93,90.0),((2489.0,-937.0),.86,94.0)]
 items=[]
 for i,((x,z),sc,rot) in enumerate(ships):
  items.append({"id":f"galeon_{i+1}","asset_id":"galeon_vital_alsar","pos_xz":[x,z],"rot_deg":rot,"scale":sc,"snap_to_ground":True,"collision_asset_id":"galeon_colision","collision_layer":4})
 # Centre and pose of the separate raft cradle from the EPSG:25830 PNOA.
 items.append({'id':'balsa_vital_alsar_exposicion','asset_id':'balsa_vital_alsar_exposicion','pos_xz':[2483.35,-935.25],'rot_deg':8.4,'scale':1.0,'snap_to_ground':True,'collision_asset_id':'balsa_vital_alsar_colision','collision_layer':4})
 (zdir/'objetos.json').write_text(json.dumps({"items":items},ensure_ascii=False,indent=1)+"\n")
 ipath=ROOT/'assets/biblioteca/catalogo/indice.json'; idx=json.loads(ipath.read_text())
 m=idx['recursos']['modelos']
 m['galeon_vital_alsar']='assets/biblioteca/comun/modelos/naval/galeon.glb'
 m['galeon_colision']='assets/biblioteca/comun/modelos/naval/galeon_colision.glb'
 ipath.write_text(json.dumps(idx,ensure_ascii=False,indent=1)+"\n")
 for id in ('balsa_vital_alsar_exposicion','balsa_vital_alsar_colision'):
  route='assets/biblioteca/local/magdalena/carabelas/modelos/'+id+'.glb'
  if (ROOT/route).is_file(): m[id]=route
 ipath.write_text(json.dumps(idx,ensure_ascii=False,indent=1)+"\n")
 zpath=ROOT/'assets/mapa/indice_zonas.json'; zi=json.loads(zpath.read_text())
 if 'magdalena/carabelas' not in zi['zonas']: zi['zonas'].append('magdalena/carabelas')
 zpath.write_text(json.dumps(zi,ensure_ascii=False,indent=2)+"\n")
 print('carabelas zone items:',len(items))

def main():
 outdir=ROOT/'assets/biblioteca/comun/modelos/naval'; outdir.mkdir(parents=True,exist_ok=True)
 A=Mesh(); C=Mesh()
 hull(A,C); castles(A,C); masts(A,C); cradle(A)
 # collision: coarse hull + castle boxes only
 Cc=Mesh()
 Cc.box('physics',(0,3.0,0),(21.5,6.4,6.4))
 Cc.box('physics',(-8.6,7.5,0),(5.0,7.0,4.6))
 Cc.box('physics',(7.9,6.2,0),(3.8,3.2,3.4))
 imgs=pngs()
 glb(outdir/'galeon.glb',A,imgs,'gta_santander: galeon Vital Alsar')
 glb(outdir/'galeon_colision.glb',Cc,imgs,'gta_santander: galeon colision')
 zone_files()

if __name__=='__main__':main()
