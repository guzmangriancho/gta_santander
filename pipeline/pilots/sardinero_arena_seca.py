from sardinero_shore import ATLAS,MATERIALS,PIQUIO,ROCK
from costa_procedural import Raster,layer,native_samples
from shapely import contains_xy,union_all,distance,points
from shapely.geometry import box,Polygon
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
# Trace the confirmed sand south-east of the headland in the 365 m PNOA
# close-up, independent of the older pilot boundary. Do not extend into sea.
closeup=[(186,269),(207,231),(220,190),(235,185),(251,203),(278,224),
         (314,262),(356,304),(395,349),(445,414),(417,432),(357,374),
         (316,339),(264,298),(237,279),(218,269),(198,280)]
first=Polygon([(1490-182.5+a*365/520,-1280-182.5+b*365/520) for a,b in closeup]);
local=contains_xy(first,x,z)&~contains_xy(union_all([PIQUIO,ROCK]).buffer(4),x,z)
# Pale windblown sand against the protected promenade. The shape alone is
# insufficient; confirm photo colour and allow a rounded metre-scale edge.
near=gaussian_filter(binary_closing((local&photo),iterations=3).astype(np.float32),2.)
edge=np.zeros_like(near)
edge[local]=np.clip(distance(first.boundary,points(x[local],z[local]))/6.,0,1)
extra=np.rint(255*np.clip((near-.35)/.45,0,1)*edge).astype('uint8')
old=np.rint(base*supported*np.where(blocked|~dry,0,1)).astype('uint8')
mask=np.maximum(old,np.where(local&dry&~blocked,extra,0)).astype('uint8')
print('Piquio extra texels',int(np.sum(mask>old)), 'new off headland min',float(h[mask>old].min()) if np.any(mask>old) else None);
print('sand positive pixels',np.count_nonzero(mask),'strong',np.sum(mask>165),'strong over 2.2',np.sum((mask>165)&(h>2.2)), 'bad',np.sum((mask>0)&(blocked|~dry)), 'y range', h[mask>0].min(),h[mask>0].max())
Image.fromarray(mask).save(MATERIALS/'atlas-sardinero-arena-seca.png',optimize=True)
