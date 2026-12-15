from collections import defaultdict
import numpy as np
import shapely as sh
from shapely import LineString

def graph_paths(chunks, way_ids):
    allowed=set(map(str,way_ids)); vals=defaultdict(list)
    for center,g in chunks.values():
        for e in g['edges']:
            oid=str(e['osm_id'])
            if oid not in allowed or e['structure']!='ground' or e.get('is_shared_pedestrian') or e['length_m']<.10:continue
            shape=np.asarray(e['spline_points_local'])+center
            v=np.round(shape[:,[0,2,1]],3)
            if e.get('oneway')=='reverse': v=v[::-1]
            if len(v)>1:vals[(oid,e.get('oneway'))].append(LineString(v))
    collected=[]
    for (oid,oneway),ls in sorted(vals.items(),key=lambda q:q[0][0]):
        pieces=sh.line_merge(sh.MultiLineString(ls),directed=oneway in ('forward','reverse'))
        for q in sh.get_parts(pieces):
            if q.geom_type!='LineString':continue
            a=np.asarray(q.coords)[:,[0,2,1]];
            if len(a)>1 and np.max(np.abs(np.diff(a[:,1])))<1.4:collected.append((oid,a))
    return collected
