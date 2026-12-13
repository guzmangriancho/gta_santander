"""Refit Liencres and Mortera pavement borders to compiled streets and PNOA."""
import argparse
import struct
from pathlib import Path
from PIL import Image,ImageDraw
import numpy as np
from scipy.ndimage import gaussian_filter, distance_transform_edt, label, binary_fill_holes
from rasterio.features import rasterize
from affine import Affine
from shapely import union_all
from shapely.geometry import LineString, Polygon, box
from suelo_urbano_pielagos import SITES, geometry
from suelo_urbano_manzanas import MATERIALS, ROOT, geometry_layer
from costa_procedural import Raster
import json

W=ROOT/'data/processed/world'
ORIGIN_X,ORIGIN_Z=-14692,-4060
PLAZA='mortera_plaza_condes'

def ras(g,s,tf):return rasterize([(g,1)],out_shape=s,transform=tf,dtype='uint8').astype(bool) if not g.is_empty else np.zeros(s,bool)

def signed(mask): return distance_transform_edt(mask)-distance_transform_edt(~mask)

def edges(domain):
 roads=[]; curb=[]
 for path in W.glob('chunks/*/road_graph.json'):
  d=json.loads(path.read_text()); x,z=d['chunk_center_world_xz'];
  if not domain.buffer(350).intersects(box(x-1,z-1,x+1,z+1)):continue
  for e in d['edges']:
   p=[(x+i[0],z+i[2]) for i in e['spline_points_local']]
   if len(p)<2 or e['structure']!='ground' or e['highway'] in ('track','motorway'):continue
   c=LineString(p)
   if not c.intersects(domain.buffer(12)):continue
   w=float(e['width_m'])/2
   roads.append(c.buffer(w,quad_segs=4)); curb.append(c.buffer(w+2.7,quad_segs=4))
 return union_all(roads),union_all(curb)

def plaza_floor():
 """Project only the actual baked paver face. Planters remain a separate mask."""
 p=ROOT/'assets/biblioteca/local/pielagos'/PLAZA/'modelos'/f'{PLAZA}.glb'
 raw=p.read_bytes(); length=struct.unpack_from('<I',raw,12)[0]; gltf=json.loads(raw[20:20+length]); offset=28+length
 placed=json.loads((ROOT/'assets/mapa/zonas/pielagos'/PLAZA/'objetos.json').read_text())['items'][0]
 shift=np.asarray(placed['pos_xz'])
 assert placed['asset_id']==PLAZA and placed['rot_deg']==0 and placed['scale']==1
 def read_acc(aid,dt,dims):
  a=gltf['accessors'][aid]; bv=gltf['bufferViews'][a['bufferView']]
  return np.frombuffer(raw,dt,a['count']*dims,offset+bv.get('byteOffset',0)+a.get('byteOffset',0)).reshape(-1,dims)
 floors=[]; greens=[]
 for pr in gltf['meshes'][0]['primitives']:
  m=gltf['materials'][pr['material']]['pbrMetallicRoughness']; floor='baseColorTexture' in m
  bed=not floor and np.allclose(m.get('baseColorFactor',[])[:3],[.201556,.181164,.080220],atol=.0001)
  if not floor and not bed:continue
  xyz=read_acc(pr['attributes']['POSITION'],'<f4',3)
  idx=read_acc(pr['indices'],'<u4',1).reshape(-1,3)
  for tri in xyz[idx]:
   p=Polygon(tri[:,[0,2]]+shift)
   if p.area>.001:(floors if floor else greens).append(p)
 assert len(floors)>100 and len(greens)>100
 return union_all(floors),union_all(greens)


def revise(site,pnoa,audit):
 spec=SITES[site]; x0,z0,x1,z1=spec['bounds']; paved,grass,*_=geometry(site); ll=box(*spec['bounds']);r,c=edges(ll);h,w=z1-z0,x1-x0;tf=Affine(1,0,x0,0,1,z0); x,z=np.meshgrid(x0+np.arange(w)+.5,z0+np.arange(h)+.5);
 photo=pnoa.read(np.stack((x,z),axis=-1));R,G,B=photo.transpose(2,0,1);mean=(R+G+B)/3.; sat=photo.max(2)-photo.min(2)
 old=ras(paved,(h,w),tf);green=ras(grass,(h,w),tf);street=ras(r,(h,w),tf);curb=ras(c,(h,w),tf)
 curate=ras(union_all([box(*b) for b in spec.get('curated',[])]),(h,w),tf)
 builds=union_all([g for g,t in geometry_layer('edificios_catastro',ll)])
 houses=ras(builds,(h,w),tf); house_zone=distance_transform_edt(~houses)
 near_road=distance_transform_edt(~street); near_town=distance_transform_edt(~old)
 asphalt=(mean>68)&(mean<222)&(sat<=21)&((G-R)<6)&~houses
 plant=((G-R>3)&(G-B>7))|((G-B>12)&(G>R*.95)&(mean<137))
 green_evidence=gaussian_filter(plant.astype(float),4.)
 grey_evidence=gaussian_filter(asphalt.astype(float),2.2)
 path=(near_road<6)&(house_zone<36)&(near_town<31)&(grey_evidence>.19)&(green_evidence<.5)&~green
 seeds=old|path
 base=gaussian_filter(signed(seeds),3.4)
 perimeter=(np.abs(base)<40)
 hard=np.clip((grey_evidence-.20)*16.,-2.,8.)
 farm=np.clip((green_evidence-.28)*30.,0.,16.)
 access=np.where(curb & (house_zone<34)&(near_town<24),3.4,0.)
 # Near streets, taper photometric growth beyond the surveyed curb, instead of
 # letting a green verge look like a wide parking lane.
 hard *= np.where((near_road>4)&(near_road<11)&(house_zone>14),.4,1.)
 valid=(base + perimeter*(hard-farm+access)>0.) &~green&~curate
 # Keep the compiled road visible. Touch its curb, rather than the broad slope
 # next to it. Connected insets with genuine orthophoto grass can stay green.
 cut=(green_evidence>.66)&(near_road>5.5)&(house_zone>5.5)&(grey_evidence<.13)
 tmp,n=label(cut)
 sizes=np.bincount(tmp.ravel()); cut=(tmp>0)&(sizes[tmp]>=105)
 valid &= ~cut
 # Omit tiny islands, which are not distinguishable urban blocks.
 labels,num=label(valid);sz=np.bincount(labels.ravel());valid&=sz[labels]>=90
 fin=np.clip(.5+gaussian_filter(signed(valid),1.15)/2.9,0.,1.)
 # Protected lawns stay unpainted, including the edge samples used by GPU
 # filtering. Reuse the exact custom plaza outline separately from masks of
 # the surrounding buildings and gardens.
 fin *= np.clip((distance_transform_edt(~(green|curate))-.6)/1.8,0.,1.)
 pavers=fin.copy()
 if site=='mortera':
  floor,bed=plaza_floor()
  bridge=ras(floor.buffer(.16),(h,w),tf)
  protected_bed=ras(bed,(h,w),tf)
  pavers=np.maximum(fin,np.clip(.5+signed(bridge)/2,0.,1.))
  pavers[protected_bed]=0.
 for side,mask in [('old',old),('refined',fin>.5)]:
  if not audit:break
  im=np.clip(photo,0,255).astype('uint8')
  im[mask]=(im[mask]*.81+np.array([226,32,156])*.19).astype('uint8')
  im[signed(mask)==1]=[236,63,161]
  im[signed(street)==1]=[53,213,255]
  Image.fromarray(im).save(audit/f'{site}-{side}-edge-review.png')
 r={'prior_m2':int(old.sum()),'refined_m2':int((fin>.5).sum()),
    'pnoa_neutral_m2_before':int((old&asphalt).sum()),'pnoa_neutral_m2_after':int(((fin>.5)&asphalt).sum()),
    'pnoa_green_m2_before':int((old&plant).sum()),'pnoa_green_m2_after':int(((fin>.5)&plant).sum()),
    'plaza_fallback_m2':int((pavers>.5).sum()-(fin>.5).sum())}
 assert not np.any(fin[green|curate]>.001)
 print(site,r,flush=True)
 return pavers,r


def main():
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('--audit',type=Path); parser.add_argument('--apply',action='store_true')
 a=parser.parse_args()
 if a.audit:a.audit.mkdir(exist_ok=True,parents=True)
 folder=MATERIALS/'manzanas-mapa'; prior=json.loads((folder/'pielagos.json').read_text()); reports={}; all_pages={}
 pnoa=Raster('ortofoto_ref_continuo.tif')
 for site,spec in SITES.items():
  x0,z0,x1,z1=spec['bounds']; marks,reports[site]=revise(site,pnoa,a.audit)
  for filename in prior['pages']:
   ix,iz=map(int,Path(filename).stem.split('_')); x=ORIGIN_X+500*ix-6; z=ORIGIN_Z+500*iz-6
   ox,oz,mx,mz=max(x,x0),max(z,z0),min(x+512,x1),min(z+512,z1)
   if ox>=mx or oz>=mz:continue
   page=all_pages.setdefault(filename,np.zeros((512,512),dtype=np.uint8))
   page[oz-z:mz-z,ox-x:mx-x]=np.rint(marks[oz-z0:mz-z0,ox-x0:mx-x0]*255).astype(np.uint8)
 for filename,page in all_pages.items():
  assert page.any(),filename
  if a.apply:Image.fromarray(page).save(folder/filename,optimize=True)
 assert set(all_pages)==set(prior['pages'])
 if a.apply:
  prior['edge_refinement']=reports
  (folder/'pielagos.json').write_text(json.dumps(prior,indent=2)+'\n')


if __name__=='__main__':main()
