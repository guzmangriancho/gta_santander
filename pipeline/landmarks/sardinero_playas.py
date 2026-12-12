"""Dress the Sardinero beaches (Primera y Segunda), the seafront promenade and Playa de la Magdalena.

Reuses catalogued library assets only (sombrilla_playa, toalla_playa, pasarela_madera,
farola_globo, banco_piedra): this writes the zone definition along the real sand lines
sampled from the project terrain. Run: python pipeline/landmarks/sardinero_playas.py
"""
from __future__ import annotations
import json, math, random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

# Sand centerlines sampled from the terrain grids (southern/northern sand edges per x slice).
PRIMERA=[(1380,-1419),(1420,-1375),(1460,-1355),(1500,-1295),(1540,-1259),(1580,-1220),(1620,-1190)]
SEGUNDA=[(1140,-1825),(1180,-1725),(1220,-1655),(1260,-1585),(1300,-1530)]
MAGDALENA=[(2660,-549),(2700,-549),(2740,-539),(2780,-505),(2820,-475),(2860,-425)]

def umbrella_rows(line,step=32.0):
 pts=[]
 for a,b in zip(line,line[1:]):
  d=math.hypot(b[0]-a[0],b[1]-a[1]); n=max(1,int(d/step))
  for i in range(n):
   f=i/n; pts.append((a[0]+(b[0]-a[0])*f,a[1]+(b[1]-a[1])*f))
 pts.append(line[-1])
 return pts


# --- terrain-aware promenade placement: put lamps/benches on the bank top behind the sand
import struct as _struct
import numpy as _np
_CHUNKS={}
def _load_chunks():
 base=ROOT/'data/processed/world/chunks'
 import json as _json
 for d in base.glob('c_*_*'):
  meta=d/'buildings_and_pois.json'
  if not meta.exists(): continue
  c=_json.loads(meta.read_text()).get('chunk_center_world_xz')
  if not c: continue
  cx,cz=c
  if (900<cx<1900 and -2000<cz<-900) or (2400<cx<3100 and -1200<cz<-300):
   b=(d/'terrain_mesh.bin').read_bytes()
   _CHUNKS[(cx,cz)]=_np.frombuffer(b,dtype='<f4',offset=16,count=101*101*3).reshape(101,101,3)
def _h(wx,wz):
 for (cx,cz),arr in _CHUNKS.items():
  lx,lz=wx-cx,wz-cz
  if -250<=lx<=250 and -250<=lz<=250:
   iz=max(0,min(100,int(round((lz+250)/5)))); ix=max(0,min(100,int(round((lx+250)/5))))
   return float(arr[iz,ix,1])
 return None
def bank_top(x,z,dz):
 # scan landward (direction dz) until ground rises to promenade level (>=4.2m), cap 45m
 zz=z
 for _ in range(18):
  y=_h(x,zz)
  if y is not None and y>=4.2: return zz
  zz+=dz*2.5
 return z+dz*30.0

def main():
 _load_chunks()
 rng=random.Random(77)
 items=[]
 for tag,line in (('prim',PRIMERA),('segu',SEGUNDA),('magd',MAGDALENA)):
  for i,(x,z) in enumerate(umbrella_rows(line)):
   jx,jz=x+rng.uniform(-4,4),z+rng.uniform(-4,4)
   items.append({"id":f"{tag}_sombrilla_{i:02d}","asset_id":"sombrilla_playa","pos_xz":[round(jx,2),round(jz,2)],"rot_deg":round(rng.uniform(0,360),1),"scale":round(rng.uniform(.9,1.15),2),"snap_to_ground":True})
   items.append({"id":f"{tag}_toalla_{i:02d}","asset_id":"toalla_playa","pos_xz":[round(jx+rng.uniform(-3,3),2),round(jz+rng.uniform(-3,3),2)],"rot_deg":round(rng.uniform(0,360),1),"scale":1,"snap_to_ground":True})
 # Walkways to the water: mid Primera (in front of the Casino) and mid Segunda.
 items.append({"id":"pasarela_primera","asset_id":"pasarela_madera","pos_xz":[1500.0,-1300.0],"rot_deg":-32.0,"scale":1,"snap_to_ground":True})
 items.append({"id":"pasarela_segunda","asset_id":"pasarela_madera","pos_xz":[1180.0,-1730.0],"rot_deg":-25.0,"scale":1,"snap_to_ground":True})
 items.append({"id":"pasarela_magdalena","asset_id":"pasarela_madera","pos_xz":[2740.0,-545.0],"rot_deg":55.0,"scale":1,"snap_to_ground":True})
 # Seafront promenade: globe lamps and stone benches along the back of each beach.
 lid=0
 for tag,line,dz in (('prim',PRIMERA,1.0),('segu',SEGUNDA,1.0),('magd',MAGDALENA,-1.0)):
  for i,(x,z) in enumerate(umbrella_rows(line,step=46.0)):
   items.append({"id":f"paseo_farola_{lid:02d}","asset_id":"farola_globo","pos_xz":[round(x,2),round(bank_top(x,z,dz),2)],"rot_deg":0.0,"scale":1,"snap_to_ground":True}); lid+=1
 bid=0
 for tag,line,dz in (('prim',PRIMERA,1.0),('segu',SEGUNDA,1.0),('magd',MAGDALENA,-1.0)):
  for i,(x,z) in enumerate(umbrella_rows(line,step=92.0)):
   items.append({"id":f"paseo_banco_{bid:02d}","asset_id":"banco_piedra","pos_xz":[round(x,2),round(bank_top(x,z,dz)+dz*1.5,2)],"rot_deg":180.0,"scale":1,"snap_to_ground":True}); bid+=1
 zdir=ROOT/'assets/mapa/zonas/sardinero/playas'; zdir.mkdir(parents=True,exist_ok=True)
 (zdir/'zona.json').write_text(json.dumps({"id":"sardinero/playas","nombre":"Paseo y playas del Sardinero (Primera y Segunda) y playa de la Magdalena","activa":True,"version":1},ensure_ascii=False,indent=2)+"\n")
 (zdir/'objetos.json').write_text(json.dumps({"items":items},ensure_ascii=False,indent=1)+"\n")
 zpath=ROOT/'assets/mapa/indice_zonas.json'; zi=json.loads(zpath.read_text())
 if 'sardinero/playas' not in zi['zonas']: zi['zonas'].append('sardinero/playas')
 zpath.write_text(json.dumps(zi,ensure_ascii=False,indent=2)+"\n")
 print('playas zone items:',len(items))

if __name__=='__main__':main()
