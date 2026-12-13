import osmium,json,sys
from shapely import wkb,make_valid
from shapely.geometry import box,mapping
from shapely.ops import transform
from pyproj import Transformer
pr=Transformer.from_crs(4326,25830,always_xy=True)
clip=box(-14692,-4060,7308,5940); rows=[];factory=osmium.geom.WKBFactory()
def cv(a,b,c=None):
 x,y=pr.transform(a,b);return x-435192,4812440-y
class Forest(osmium.SimpleHandler):
 def area(self,a):
  t=a.tags
  forest=t.get('natural')=='wood' or t.get('landuse')=='forest'
  if not forest:return
  try:
   p=transform(cv,wkb.loads(factory.create_multipolygon(a),hex=True));g=make_valid(p).intersection(clip)
  except (RuntimeError,ValueError):return
  if g.is_empty or g.area<30:return
  rows.append({'type':'Feature','geometry':mapping(g),'properties':{'osm_type':'way' if a.from_way() else 'relation','osm_id':a.orig_id(),**{k:t[k] for k in ('name','leaf_type','source','natural','landuse') if k in t}}})
Forest().apply_file(sys.argv[1],locations=True,idx='flex_mem'); rows.sort(key=lambda x:(x['properties']['osm_type'],x['properties']['osm_id']));json.dump({'type':'FeatureCollection','features':rows},open(sys.argv[2],'w'),separators=(',',':')); print('polygons',len(rows));print([x['properties'] for x in rows if 'Liencres' in x['properties'].get('name','')])
