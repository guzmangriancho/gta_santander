"""Mortera pin 5. Numbered detached houses at Barrio La Mar 10, blocks 9-22."""
import numpy as np
from shapely.geometry import Polygon, box
from bolera_mateo import save
from club_maritimo import block, panel
from hernan_cortes import WORLD, center, read
from mortera_iglesia import MATS, Mesh
from mortera_atalaya_chalet import trim, localize, write_assets
from mortera_mirasol import orient, roof
from reina_victoria_127 import framed

CH='c_08_08'; NAME='mortera_la_mar_chalets'; ZONE='pielagos/'+NAME
# Catastro groups 9–12, 13, 14–15 and 16–22 respectively. Do not include separate complexes next to them.
REFS={'4808017VP2140N':range(13,17),'4808014VP2140N':range(1,2),'4808018VP2140N':range(1,3),'4808016VP2140N':range(8,15)}
MATS.update({'m5_wall':('d7d3c5',.93,0,'lm_stucco'),'m5_base':('9c9c91',.96,0,'lm_stucco'),'m5_roof':('4d5661',.93,0,'lm_slate'),'m5_trim':('48525b',.93,0,None),'m5_recess':('b6b2a5',.93,0,'lm_stucco'),'m5_door':('635c54',.93,0,None)})


def house(g,addons,y):
 ctr=center(CH);o,r=orient(Polygon(np.asarray(g.exterior.coords)+ctr));m,c=Mesh(),Mesh()
 cv=lambda q:Polygon((np.asarray(q.exterior.coords)+ctr-o)@r.T)
 G=cv(g);P=[cv(q) for q in addons];x0,z0,x1,z1=G.bounds;ym=y+5.04;low=y-1.08
 north=sum(1 for x,z in G.exterior.coords if z<z0+1.5);south=sum(1 for x,z in G.exterior.coords if z>z1-1.5)
 short=z1 if north>south else z0; sign=1 if short==z0 else -1
 block(m,'m5_wall',G,low,ym);block(m,'m5_base',G.buffer(.018,join_style=2),low,y+.46);block(c,'physics',G,low,ym)
 for p in P:
  a,b,d,e=p.bounds;a0=y+2.44
  block(m,'m5_recess',p,low,a0);block(c,'physics',p,low,a0)
  block(m,'m5_trim',p.buffer(.11,join_style=2),a0-.08,a0+.07);block(c,'physics',p.buffer(.08,join_style=2),a0-.06,a0+.07)
 # Dark gable on the long axis, continuing over the short exterior projections.
 roof_box=box(x0-.13,z0-.18,x1+.13,z1+.18)
 block(m,'m5_trim',roof_box,ym-.087,ym+.052)
 a,b,d,e=roof_box.bounds
 roof(m,c,a,b,d,e,ym+.046,ym+2.04,'m5_roof')
 for mat,verts in list(m.b.items()):
  if mat in ['mlm_edge','mlm_tile2']:m.b['m5_trim'].extend(m.b.pop(mat))
  if mat=='mms_lime':m.b['m5_wall'].extend(m.b.pop(mat))
 mid=(x0+x1)*.5;rz=(z0+z1)*.5
 block(m,'m5_trim',box(mid+1.55,rz-.20,mid+1.97,rz+.22),ym+1.84,ym+2.53)
 # Rectangular skylights and the photographed small street-facing lower projection.
 for rx in (mid-1.18,mid+3.27):
  zz=rz+(z1-rz)*.36;hh=lambda v:ym+2.04-(v-rz)/(e-rz)*1.99
  points=[(rx-.28,hh(zz-.3)+.028,zz-.3),(rx+.28,hh(zz-.3)+.028,zz-.3),(rx+.28,hh(zz+.30)+.028,zz+.30),(rx-.28,hh(zz+.30)+.028,zz+.30)]
  m.face('r127_glass2',points,normal=(0,1,.35))
 # Small hipped entrance canopy on the indented facade, within the roof projection seen in PNOA.
 zz=z0 if sign==1 else z1;k0=zz-sign*.12;k1=zz-sign*1.08
 c0=mid-.96;c1=mid+.96;l=min(k0,k1);h=max(k0,k1);eave=y+2.72
 roof(m,c,c0,l,c1,h,eave,eave+.42,'m5_roof',hip=True)
 m.b['m5_trim'].extend(m.b.pop('mlm_edge',[]));m.b['m5_trim'].extend(m.b.pop('mlm_tile2',[]))
 coords=list(G.exterior.coords)
 for a,b in zip(coords,coords[1:]):
  a,b=np.array(a),np.array(b);delta=b-a;L=np.linalg.norm(delta)
  if L<1.9:continue
  k=delta/L;n=np.array([k[1],-k[0]])*(1 if G.exterior.is_ccw else -1)
  for u in (.18,.45,.72) if L>8 else (.32,.72) if L>4.5 else (.50,):
   q=a+delta*u+n*.035;w=k*min(.59,L*.17)
   framed(m,q-w,q+w,n,y+3.19,y+4.59,2)
   if L>8 and u==.45 and n[1]*sign<-.5:panel(m,'m5_door',q-k*.64,q+k*.64,y+.11,y+2.43,n)
   else:framed(m,q-w,q+w,n,y+.74,y+2.24,2)
 return o,localize(m,r),localize(c,r)


def main():
 rows={i['ref_catastro']:i for i in read(WORLD/CH/'buildings_and_pois.json')['buildings'] if i['ref_catastro'] in REFS}
 models=[];masks=[];refs=[];counts=[]
 for ref,ids in REFS.items():
  parts=[(int(p['part_id'].split('part')[-1]),Polygon(p['outer_ring_local']),p['base_elevation_m']) for p in rows[ref]['parts']]
  mains=[(g,y) for i,g,y in parts if i in ids]; bins=[[] for _ in mains]
  for i,g,y in parts:
   if i in ids:continue
   ds=np.array([q.distance(g) for q,_ in mains]);j=int(ds.argmin())
   if ds[j]<.08:bins[j].append(g)
  for (g,y),addons in zip(mains,bins):
   models.append(house(g,addons,y));masks.extend([g,*addons]);refs.append(ref);counts.append(len(addons))
 assert len(models)==14
 print('accessory parts',counts,'trim',trim(masks,60,88,[312,252,0,0,0,0,0,0,0,564,0,216]));write_assets(NAME,ZONE,models,refs)

if __name__=='__main__':main()
