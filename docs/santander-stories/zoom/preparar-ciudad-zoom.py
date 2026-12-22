#!/usr/bin/env python3
"""Build the complete, static Stories aerial building layer from native GTAB meshes.
Uses the actual roof/wall triangle groups from the world, not guessed silhouettes.
Requires NumPy and the project's map. A sparse clone can read original versioned blobs.
"""
import argparse, json, os, struct, subprocess as sp
from pathlib import Path
import numpy as np


def read_blob(f):
 h=f.read(12)
 magic,version,ng=struct.unpack('<4sII',h)
 if magic!=b'GTAB' or version not in (1,2):raise ValueError((magic,version,ng))
 out=[]
 for group in range(ng):
  count,=struct.unpack('<I',f.read(4))
  ni=struct.unpack('<I',f.read(4))[0] if version==2 else count
  vert=np.frombuffer(f.read(count*12),dtype='<f4').reshape(-1,3)
  norm=np.frombuffer(f.read(count*12),dtype='<f4').reshape(-1,3)
  tri=(np.frombuffer(f.read(ni*4),dtype='<u4') if version==2 else np.arange(count,dtype=np.uint32)).reshape(-1,3)
  if not ni:continue
  if ng<=4:
   if group==ng-1:
    out.append((9,vert,norm,tri));continue
   roof=np.all(norm[tri,1]>.72,axis=1)
   if roof.any():out.append((10 if group==0 else 11,vert,norm,tri[roof]))
   if not roof.all():out.append((group,vert,norm,tri[~roof]))
  else:out.append((group,vert,norm,tri))
 return out


def simplify(groups,edge):
 packs={}
 inp=0
 for mat,v,n,t in groups:
  inp+=len(t)
  ids,inv=np.unique(t.reshape(-1),return_inverse=True);v=v[ids];n=n[ids];t=inv.reshape(-1,3)
  if edge:
   # Keep wall/roof orientation bins separate to avoid rounding roof lines down into walls.
   ax=np.argmax(np.abs(n),axis=1);sign=(n[np.arange(len(n)),ax]<0).astype(np.int32)
   vox=np.floor(v/edge+.5).astype(np.int32)
   key=np.column_stack((vox,ax*2+sign));_,remap=np.unique(key,axis=0,return_inverse=True)
   nnew=int(remap.max()+1)
   if nnew<len(v):
    k=np.bincount(remap,minlength=nnew)
    vd=np.column_stack([np.bincount(remap,weights=v[:,x],minlength=nnew)/k for x in range(3)]).astype('<f4')
    nd=np.column_stack([np.bincount(remap,weights=n[:,x],minlength=nnew) for x in range(3)])
    nd=(nd/np.maximum(.001,np.linalg.norm(nd,axis=1))[:,None]).astype('<f4');td=remap[t]
    keep=(td[:,0]!=td[:,1])&(td[:,1]!=td[:,2])&(td[:,2]!=td[:,0]);td=td[keep]
    if len(td):
     ix=np.cross(vd[td[:,1]]-vd[td[:,0]],vd[td[:,2]]-vd[td[:,0]])
     td=td[np.linalg.norm(ix,axis=1)>.016]
     if len(td)>max(1,len(t)*.13):
      canon=np.sort(td,axis=1);_,unique=np.unique(canon,axis=0,return_index=True);td=td[np.sort(unique)]
      rem,inv=np.unique(td.reshape(-1),return_inverse=True);v,n,t=vd[rem],nd[rem],inv.reshape(-1,3)
  packs.setdefault(mat,[]).append((v,n,t))
 return packs,inp


def encode(path,packs):
 if not packs:
  path.write_bytes(b'');return 0,0
 final=0; data=bytearray(struct.pack('<4sII',b'GTAB',2,max(12,max(packs)+1)))
 for i in range(max(12,max(packs)+1)):
  seq=packs.get(i,[]);vs=[];ns=[];ts=[];c=0
  for v,n,t in seq:
   vs.append(v);ns.append(n);ts.append(t+c);c+=len(v)
  if not c:data+=struct.pack('<II',0,0);continue
  vi=np.vstack(vs).astype('<f4',copy=False);no=np.vstack(ns).astype('<f4',copy=False);tr=np.vstack(ts).astype('<u4',copy=False);final+=len(tr)
  data+=struct.pack('<II',len(vi),tr.size);data+=vi.tobytes();data+=no.tobytes();data+=tr.tobytes()
 path.write_bytes(data)
 return final,len(data)


def fallback_from_catastro(doc):
 # Two original GTAB tiles are intentionally empty. Use their own surveyed
 # footprint/height, not a random box. This is far-only geometry.
 out=[]
 for b in doc.get('buildings',[]):
  for part in b.get('parts',[]):
   ring=np.asarray(part.get('outer_ring_local',[]),dtype='<f4')
   if len(ring)<3 or part.get('is_ground_or_courtyard'):continue
   if np.allclose(ring[0],ring[-1]):ring=ring[:-1]
   if len(ring)<3:continue
   y=float(part.get('base_elevation_m',b.get('base_elevation_m',0)))
   h=float(part.get('height_m',b.get('estimated_height_m',0)))
   if h<=0:continue
   area=float(np.dot(ring[:,0],np.roll(ring[:,1],-1))-np.dot(ring[:,1],np.roll(ring[:,0],-1)))
   if area<0:ring=ring[::-1]
   def cross(a,b):return float(a[0]*b[1]-a[1]*b[0])
   U=list(range(len(ring)));tris=[]
   while len(U)>3:
    cut=False
    for k,j in enumerate(U):
     a,c=U[k-1],U[(k+1)%len(U)];A,B,C=ring[[a,j,c]]
     if cross(B-A,C-A)<=1e-5:continue
     if any(min(cross(B-A,ring[k]-A),cross(C-B,ring[k]-B),cross(A-C,ring[k]-C))>=-1e-5 for k in U if k not in (a,j,c)):continue
     tris.append([a,j,c]);del U[k];cut=True;break
    if not cut:raise RuntimeError('No se pudo triangular la huella Catastro '+str(part.get('part_id')))
   tris.append(U)
   top=np.column_stack((ring[:,0],np.full(len(ring),y+h),ring[:,1])).astype('<f4')
   nrm=np.tile([0.,1.,0.],(len(top),1)).astype('<f4')
   out.append((10,top,nrm,np.asarray(tris,dtype='<u4')))
   wall=[];norm=[];wi=[]
   low=min(y-.12,max(y-1.35,float(part.get('foundation_bottom_y_m',y))))
   for i,A in enumerate(ring):
    B=ring[(i+1)%len(ring)];a,d=B-A;q=np.array([d,0.,-a]);q/=np.linalg.norm(q)
    k=len(wall);wall+= [(A[0],low,A[1]),(B[0],low,B[1]),(B[0],y+h,B[1]),(A[0],y+h,A[1])];norm.extend([q]*4);wi.extend([[k,k+2,k+1],[k,k+3,k+2]])
   out.append((1,np.asarray(wall,dtype='<f4'),np.asarray(norm,dtype='<f4'),np.asarray(wi,dtype='<u4')))
 return out


def prepare_depot(world: Path, output: Path, rev: str, core: tuple[float, float]):
 import io
 j=json.loads((world/'world_index.json').read_text())
 output.mkdir(parents=True,exist_ok=True)
 manifest=output/'manifest.json'
 if manifest.exists():
  raise RuntimeError('El destino ya contiene un inventario; prepara la nueva revisión en otra carpeta.')
 count=0;si=so=bs=0; report=[]
 for q in j['chunks']:
  if not q.get('has_buildings_mesh'):continue
  source=world/q['dir']
  d=((q['center_world_xz'][0]-core[0])**2+(q['center_world_xz'][1]-core[1])**2)**.5
  edge=0.0 if d<=1320 else .95 if d<=3600 else 1.7 if d<=7800 else 2.4
  native=read_blob(io.BytesIO((source/'buildings_mesh.bin').read_bytes()));fallback=not native
  if fallback:
   native=fallback_from_catastro(json.loads((source/'buildings_and_pois.json').read_text()))
   if not native:raise RuntimeError('El dato nativo no contiene malla ni huella: '+q['id'])
  pack,n0=simplify(native,0 if fallback else edge)
  nn,size=encode(output/(q['id']+'.bin'),pack)
  if not n0 or not nn:raise RuntimeError('Tesela sin geometría de salida: '+q['id'])
  count+=1;si+=n0;so+=nn;bs+=size
  report.append(dict(id=q['id'],roof_triangles=sum(len(e[2]) for group,meshes in pack.items() if group in (10,11) for e in meshes),source_triangles=n0,loaded_triangles=nn,lod_metres=edge,empty_source=False,fallback_catastro=fallback))
  if count%50==0:print(f'{count} tiles, {so} triangles',flush=True)
 if count!=j['totals']['chunks_with_buildings']:raise RuntimeError('Aerial map is incomplete')
 out=dict(revision=rev,building_tiles=count,triangles_native=si,triangles_cached=so,bytes=bs,tiles=report)
 pending=manifest.with_suffix('.tmp');pending.write_text(json.dumps(out,ensure_ascii=False,indent=1)+'\n');pending.replace(manifest)
 print({k:v for k,v in out.items() if k!='tiles'})


def main():
 import sys, tempfile
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('repo',type=Path);p.add_argument('output',type=Path)
 p.add_argument('--revision',required=True,help='commit exacto del mapa de rodaje')
 p.add_argument('--core',nargs=2,type=float,default=(-500,150),metavar=('X','Z'))
 p.add_argument('--datos',type=Path,help='capa de fuente existente para cotejar o completar; por defecto se usa una carpeta temporal')
 a=p.parse_args()
 helper=Path(__file__).with_name('preparar_datos_zoom.py')
 with tempfile.TemporaryDirectory(prefix='stories-zoom-') as scratch:
  datos=(a.datos or Path(scratch)).resolve()
  sp.run([sys.executable,str(helper),'--repo',str(a.repo),'--ref',a.revision,'--dest',str(datos)],check=True)
  prepare_depot(datos/'data/processed/world',a.output,a.revision,tuple(a.core))


if __name__=='__main__':main()
