from sardinero_shore import ATLAS,MATERIALS,PIQUIO
from costa_procedural import Raster,layer,native_samples
from shapely import contains_xy,union_all
from shapely.geometry import box
from scipy.ndimage import binary_closing,binary_opening,gaussian_filter
from PIL import Image
import numpy as np
x0,z0,x1,z1=ATLAS
x,z=np.meshgrid(np.arange(x0+.5,x1,1.),np.arange(z0+.5,z1,1.)); xy=np.stack((x,z),axis=-1)
base=np.asarray(Image.open(MATERIALS/'atlas-piq-shore.png'))[...,0]; active=base>0
r,g,b=Raster('ortofoto_ref_continuo.tif').read(xy).transpose(2,0,1)
photo=(r>120)&(g>109)&(r-b>13)&(r-b<69)&(r-g>1)&(r-g<31)&(g-b>8)&(g-b<50)&(r<246)
supported=gaussian_filter(binary_closing(binary_opening(photo,iterations=2),iterations=3).astype(np.float32),2.25)
supported=np.clip((supported-.35)/.5,0,1)
aoi=box(*ATLAS); features=[PIQUIO.buffer(3)]
for layer_name in ('calles_osm','peatonal_osm','edificios_catastro'):
 for geom,props in layer(layer_name):
  if not geom.intersects(aoi):continue
  if layer_name=='calles_osm':
   if props.get('bridge') not in (None,'','no') or props.get('tunnel') not in (None,'','no'):continue
   features.append(geom.buffer(2.5 if props.get('highway') in ('footway','path','steps','cycleway') else 5.5))
  else:features.append(geom.buffer(2.))
blocked=contains_xy(union_all(features),x,z); h=native_samples(xy); dry=(h>.15)&(h<9.)
mask=np.rint(base*supported*np.where(blocked|~dry,0,1)).astype('uint8');print('sand positive pixels',np.count_nonzero(mask),'strong',np.sum(mask>165),'strong over 2.2',np.sum((mask>165)&(h>2.2)), 'bad',np.sum((mask>0)&(blocked|~dry)), 'y range', h[mask>0].min(),h[mask>0].max())
Image.fromarray(mask).save(MATERIALS/'atlas-sardinero-arena-seca.png',optimize=True)
