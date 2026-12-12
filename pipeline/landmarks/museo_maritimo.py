"""Build the Museo Maritimo del Cantabrico from Catastro 6828001VP3162H.

Run at any path: python pipeline/landmarks/museo_maritimo.py
Build-only requirements: numpy, shapely>=2.1, Pillow + DejaVu Sans Bold.
Design per reference photos (Commons "Museo Maritimo del Cantabrico (Santander)"):
white volumes by the harbour, the tall west wing carrying the big navy MMC letters
over a glass atrium, a continuous dark window band on the long white volume, and
the corten-steel barrel vault over the east annex plus a small corten funnel.
"""
from __future__ import annotations
import json, math, os, struct
from collections import defaultdict
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from shapely import union_all, constrained_delaunay_triangles, intersects_xy, prepare
from shapely.geometry import Polygon, Point, box as rect
from shapely.geometry.polygon import orient

ROOT = Path(__file__).resolve().parents[2]
CH = ROOT/'data/processed/world/chunks/c_32_12'
CHUNKS_TRIM = ['c_32_12']
REF = '6828001VP3162H'
ALL_PARTS = None
ANCHOR = np.array([1427.0, -130.0])         # world XZ anchor = museum centre
MATS = {
 'facade':('e9dfc2',.9,0,'sillar'), 'liso':('e9dfc2',.9,0,'sillar_liso'),
 'white':('f2efe6',.88,0,None),
 'slate':('c9ced4',.85,.04,'pizarra'), 'glass':('2e3a3d',.5,.3,None),
 'door':('4a3b2c',.8,.05,None), 'hierro':('23262b',.7,.4,None),
 'stone':('cfc5ae',.92,0,'stone'), 'taco':('9a5b40',.92,0,None),
 'corten':('8a4a32',.8,.25,None), 'mmc':('f5f3ec',.85,0,'mmc'),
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
 def cylinder(self,m,c,r,h,n=16):
  x,y,z=c
  for i in range(n):
   a,b=2*math.pi*i/n,2*math.pi*(i+1)/n
   pa,pb=(x+r*math.cos(a),z+r*math.sin(a)),(x+r*math.cos(b),z+r*math.sin(b))
   self.face(m,[(pb[0],y,pb[1]),(pa[0],y,pa[1]),(pa[0],y+h,pa[1]),(pb[0],y+h,pb[1])])
   self.face(m,[(x,y+h,z),(pa[0],y+h,pa[1]),(pb[0],y+h,pb[1])],normal=(0,1,0))
 def lathe(self,m,c,r,h,profile,n=16):
  x,y,z=c
  rings=[(y+tt*h, rr*r) for tt,rr in profile]
  for i in range(n):
   a,b=2*math.pi*i/n,2*math.pi*(i+1)/n
   for (y0,r0),(y1,r1) in zip(rings,rings[1:]):
    p00=(x+r0*math.cos(a),y0,z+r0*math.sin(a)); p01=(x+r0*math.cos(b),y0,z+r0*math.sin(b))
    p10=(x+r1*math.cos(a),y1,z+r1*math.sin(a)); p11=(x+r1*math.cos(b),y1,z+r1*math.sin(b))
    self.face(m,[p00,p10,p11,p01])
 def disc(self,m,c,r,nrm,n=14):
  x,y,z=c; nrm=norm(nrm)
  u=norm(np.cross(nrm,(0,1,0) if abs(nrm[1])<.94 else (1,0,0)))
  v=norm(np.cross(nrm,u))
  ring=[(x+r*(math.cos(2*math.pi*i/n)*u[0]+math.sin(2*math.pi*i/n)*v[0]),
         y+r*(math.cos(2*math.pi*i/n)*u[1]+math.sin(2*math.pi*i/n)*v[1]),
         z+r*(math.cos(2*math.pi*i/n)*u[2]+math.sin(2*math.pi*i/n)*v[2])) for i in range(n)]
  for i in range(n):
   self.face(m,[(x,y,z),ring[i],ring[(i+1)%n]],normal=nrm)

def pngs():
 out={}
 # Cream sandstone ashlar with the kit window (darker, warmer than the faro's whitewash).
 im=Image.new('RGB',(256,256),(230,221,192)); d=ImageDraw.Draw(im)
 for yy in range(0,256,20):
  off=(yy//20%2)*32
  for xx in range(-64,256,64): d.line((xx+off,yy,xx+off,yy+20),fill=(199,190,158),width=2)
  d.line((0,yy,255,yy),fill=(199,190,158),width=2)
 d.rectangle((80,52,176,214),fill=(226,219,198))
 d.rectangle((88,60,168,206),fill=(74,88,96))
 for i in range(1,4): d.line((88+i*20,60,88+i*20,206),fill=(226,219,198),width=4)
 for i in range(1,4): d.line((88,60+i*36,168,60+i*36),fill=(226,219,198),width=4)
 d.rectangle((74,214,182,226),fill=(210,201,176))
 out['sillar']=im
 # Same ashlar, no window: gothic church walls.
 im=Image.new('RGB',(256,256),(230,221,192)); d=ImageDraw.Draw(im)
 for yy in range(0,256,20):
  off=(yy//20%2)*32
  for xx in range(-64,256,64): d.line((xx+off,yy,xx+off,yy+20),fill=(199,190,158),width=2)
  d.line((0,yy,255,yy),fill=(199,190,158),width=2)
 out['sillar_liso']=im
 g=np.uint8(np.clip(np.random.default_rng(11).normal(200,6,(256,256)),0,255)); out['stone']=Image.fromarray(np.stack([g,g*.97,g*.9],2).astype('uint8'))
 g=np.uint8(np.clip(np.random.default_rng(7).normal(88,5,(256,256)),0,255)); im=Image.fromarray(np.stack([g*.98,g,g*1.06],2).astype('uint8'))
 dd=ImageDraw.Draw(im)
 for x in range(0,256,32): dd.line((x,0,x,255),fill=(66,72,80),width=3)
 for y in range(0,256,42): dd.line((0,y,255,y),fill=(66,72,80),width=2)
 out['pizarra']=im
 # MMC sign: navy letters + ship glyph on the white tower panel.
 im=Image.new('RGB',(512,512),(245,243,236)); d=ImageDraw.Draw(im)
 try:
  f1=ImageFont.truetype('DejaVuSans-Bold.ttf',150); f2=ImageFont.truetype('DejaVuSans-Bold.ttf',26)
 except: f1=f2=ImageFont.load_default()
 d.text((256,120),'MMC',font=f1,anchor='mm',fill=(43,58,85))
 d.text((256,215),'MUSEO MARITIMO DEL CANTABRICO',font=f2,anchor='mm',fill=(43,58,85))
 d.line((156,240,356,240),fill=(43,58,85),width=3)
 # little ship: hull + masts + sails
 d.polygon([(196,320),(316,320),(296,350),(216,350)],fill=(43,58,85))
 d.line((226,320,226,268),fill=(43,58,85),width=5); d.line((286,320,286,268),fill=(43,58,85),width=5)
 d.polygon([(231,272),(231,312),(261,312)],fill=(43,58,85)); d.polygon([(281,272),(281,312),(251,312)],fill=(43,58,85))
 d.arc((166,356,346,396),0,180,fill=(43,58,85),width=4)
 out['mmc']=im
 return out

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

def arch_ring(A,C,cx,half_w,ybase,nrm,depth=.9,mat='stone'):
 # Semicircular arch ring in the plane perpendicular to nrm.
 nrm=norm(nrm); u=norm(np.cross((0,1,0),nrm))
 seg=12; prev=None
 for i in range(seg+1):
  th=math.pi*i/seg
  pt=(cx[0]+u[0]*half_w*math.cos(th), ybase+half_w*math.sin(th), cx[2]+u[2]*half_w*math.cos(th))
  if prev: A.beam(mat,prev,pt,.8,depth)
  prev=pt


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
 assert 20<removed<9000,removed
 print('Removed museo extrusion faces:',removed)

def curtain(A,C,a,b,y0,y1,n):
 # Stone plinth, terracotta band, iron-glass curtain with mullions, per wall edge.
 L=math.hypot(b[0]-a[0],b[1]-a[1])
 yp=y0+3.2
 for (ya,yb,mat) in ((y0,yp,'liso'),(yp,yp+.7,'taco'),(yp+.7,y1-.4,'glass'),(y1-.4,y1,'hierro')):
  pts=[(a[0],ya,a[1]),(b[0],ya,b[1]),(b[0],yb,b[1]),(a[0],yb,a[1])]
  A.face(mat,pts,normal=n); C.face('physics',pts,normal=n)
 d=1.1
 while d<L-.5:
  px=a[0]+(b[0]-a[0])/L*d; pz=a[1]+(b[1]-a[1])/L*d
  A.beam('hierro',(px,yp+.7,pz),(px,y1-.4,pz),.12,.18)
  d+=2.2

def build():
 A=Mesh(); C=Mesh()
 parts,_=cad_parts()
 for pid,y0,h,poly in parts:
  y1=y0+h
  mat='glass' if pid in ('part1','part5','part6') else 'white'
  ring=list(orient(poly,sign=1.).exterior.coords)
  for a,b in zip(ring,ring[1:]):
   a,b=np.array(a),np.array(b)
   if np.linalg.norm(b-a)<.05: continue
   n=norm(np.array([b[1]-a[1],0,-(b[0]-a[0])]))
   pts=[(a[0],y0,a[1]),(b[0],y0,b[1]),(b[0],y1,b[1]),(a[0],y1,a[1])]
   A.face(mat,pts,normal=n); C.face('physics',pts,normal=n)
  A.polygon('white',poly,y1-.02)
  C.polygon('physics',poly,y1+.02)
 # Continuous dark window band on the long white volume (part2): one segment per
 # long +/-z edge, offset OUTWARD from the wall.
 p2=next(p for p in parts if p[0]=='part2'); y0=p2[1]
 ring2=list(orient(p2[3],sign=1.).exterior.coords)
 for a,b in zip(ring2,ring2[1:]):
  a,b=np.array(a),np.array(b)
  L=math.hypot(b[0]-a[0],b[1]-a[1])
  if L<5: continue
  n=norm(np.array([b[1]-a[1],0,-(b[0]-a[0])]))
  if abs(n[2])<.9: continue
  d=b-a; e0=a+d*(1.0/L); e1=b-d*(1.0/L)
  o=n*.12
  A.face('glass',[(e0[0]+o[0],y0+4.5,e0[1]+o[2]),(e1[0]+o[0],y0+4.5,e1[1]+o[2]),
                  (e1[0]+o[0],y0+6.6,e1[1]+o[2]),(e0[0]+o[0],y0+6.6,e0[1]+o[2])],normal=tuple(n))
 # MMC sign on the tower (part4) north face: panel + textured quad.
 p4=next(p for p in parts if p[0]=='part3' and False or p[0]=='part4'); y0=p4[1]; y1=y0+p4[2]
 xs=[q[0] for q in p4[3].exterior.coords]; zs=[q[1] for q in p4[3].exterior.coords]
 sx=(min(xs)+max(xs))/2; zn=min(zs)-.06
 A.face('mmc',[(sx-7.,y0+2.2,zn),(sx+7.,y0+2.2,zn),(sx+7.,y1-.4,zn),(sx-7.,y1-.4,zn)],
        uv=[(1,1),(0,1),(0,0),(1,0)],normal=(0,0,-1))
 # Corten barrel vault over the east annex (part3), axis along x.
 p3=next(p for p in parts if p[0]=='part3'); y0=p3[1]; y1=y0+p3[2]
 xs=[q[0] for q in p3[3].exterior.coords]; zs=[q[1] for q in p3[3].exterior.coords]
 vx0,vx1=min(xs)+.6,max(xs)-.6; zc=(min(zs)+max(zs))/2; r=(max(zs)-min(zs))/2-.6
 seg=14
 for i in range(seg):
  a0,b0=math.pi*i/seg,math.pi*(i+1)/seg
  q=[(vx0,y1+r*math.sin(a0),zc+r*math.cos(a0)),(vx1,y1+r*math.sin(a0),zc+r*math.cos(a0)),
     (vx1,y1+r*math.sin(b0),zc+r*math.cos(b0)),(vx0,y1+r*math.sin(b0),zc+r*math.cos(b0))]
  A.face('corten',q); C.face('physics',q)
 for vx in (vx0,vx1):  # vault end caps
  for i in range(seg):
   a0,b0=math.pi*i/seg,math.pi*(i+1)/seg
   A.face('corten',[(vx,y1,zc),(vx,y1+r*math.sin(a0),zc+r*math.cos(a0)),(vx,y1+r*math.sin(b0),zc+r*math.cos(b0))],normal=(-1,0,0) if vx==vx0 else (1,0,0))
 # Small corten funnel on the atrium (part1) roof, per the photo.
 p1=next(p for p in parts if p[0]=='part1'); y1=p1[1]+p1[2]
 xs=[q[0] for q in p1[3].exterior.coords]; zs=[q[1] for q in p1[3].exterior.coords]
 fx,fz=(min(xs)+max(xs))/2,(min(zs)+max(zs))/2
 A.cylinder('corten',(fx,y1,fz),.7,3.4,n=12)
 A.cylinder('corten',(fx,y1+3.4,fz),.9,.35,n=12)
 shell=union_all([p[3] for p in parts]).buffer(1.0)
 return A,C,shell

def zone_files(shell):
 zdir=ROOT/'assets/mapa/zonas/puerto/museo'; zdir.mkdir(parents=True,exist_ok=True)
 (zdir/'zona.json').write_text(json.dumps({"id":"puerto/museo","nombre":"Museo Maritimo del Cantabrico","activa":True,"version":1},ensure_ascii=False,indent=2)+"\n")
 items=[{"id":"museo_maritimo","asset_id":"museo_maritimo","pos_xz":[float(ANCHOR[0]),float(ANCHOR[1])],"y_offset":0.0,"rot_deg":0.0,"scale":1,"snap_to_ground":False,"collision_asset_id":"museo_colision","collision_layer":4}]
 (zdir/'objetos.json').write_text(json.dumps({"items":items},ensure_ascii=False,indent=1)+"\n")
 ipath=ROOT/'assets/biblioteca/catalogo/indice.json'; idx=json.loads(ipath.read_text())
 m=idx['recursos']['modelos']
 m['museo_maritimo']='assets/biblioteca/local/puerto/museo/modelos/museo_maritimo.glb'
 m['museo_colision']='assets/biblioteca/local/puerto/museo/modelos/museo_colision.glb'
 ipath.write_text(json.dumps(idx,ensure_ascii=False,indent=1)+"\n")
 zpath=ROOT/'assets/mapa/indice_zonas.json'; zi=json.loads(zpath.read_text())
 if 'puerto/museo' not in zi['zonas']: zi['zonas'].append('puerto/museo')
 zpath.write_text(json.dumps(zi,ensure_ascii=False,indent=2)+"\n")
 print('museo zone items:',len(items))

def main():
 outdir=ROOT/'assets/biblioteca/local/puerto/museo/modelos'; outdir.mkdir(parents=True,exist_ok=True)
 if not os.environ.get('NO_RESTORE'):
  for cid in CHUNKS_TRIM:
   pr=Path(f'/tmp/piq0/data/processed/world/chunks/{cid}/buildings_mesh.bin')
   if pr.exists(): (ROOT/'data/processed/world/chunks'/cid/'buildings_mesh.bin').write_bytes(pr.read_bytes())
 A,C,shell=build()
 trim_merged_buildings(shell)
 imgs=pngs()
 glb(outdir/'museo_maritimo.glb',A,imgs,'gta_santander: Museo Maritimo del Cantabrico')
 glb(outdir/'museo_colision.glb',C,imgs,'gta_santander: Museo Maritimo del Cantabrico (colision)')
 zone_files(shell)
 (ROOT/'game/landmarks/museo_maritimo').mkdir(parents=True,exist_ok=True)
 (ROOT/'game/landmarks/museo_maritimo/origen.json').write_text(json.dumps({'origen_local_xz':[float(ANCHOR[0]),float(ANCHOR[1])],'giro_y_grados':0.0,'ref':'Catastro 6828001VP3162H (Museo Maritimo del Cantabrico)'},ensure_ascii=False,indent=1)+"\n")

if __name__=='__main__':main()
