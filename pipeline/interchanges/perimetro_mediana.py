"""Screen median space from inspected boundary runs, without placing rails."""
import argparse
from collections import Counter, defaultdict
from pathlib import Path
import json

import numpy as np
from shapely import LineString, Point, STRtree, box

from .acabado import runs
from .arcen import road_frame
from .build import Axis
from .perimetro import get, mesh
from ..marcas.parkings import WORLD, RoadDeck, read
from ..tunnels.mesh_io import Terrain


def survey(base, audit):
    groups=defaultdict(list)
    for s in read(audit/'preview-xz.json'):
        groups['c_'+'_'.join(s['record'].split('_')[1:3])].append(s)
    results=[]
    for ck,runs0 in sorted(groups.items()):
        d,j,c=get(base,ck);x,_,z=c;region=box(x-249.7,z-249.7,x+249.7,z+249.7)
        level=Terrain(d/'terrain_mesh.bin',c); road=RoadDeck(mesh(base,ck)[:2],region)
        edges=[]
        ix,iz=map(int,ck.split('_')[1:]);
        for a in range(ix-1,ix+2):
            for b in range(iz-1,iz+2):
                k=f'c_{a:02d}_{b:02d}'; p=base/WORLD/'chunks'/k/'road_graph.json'
                if not p.is_file():continue
                _,j0,c0=get(base,k)
                for v in j0['edges']:
                    if v['highway']=='motorway' and v['structure']=='ground' and v['oneway']=='forward':
                        ax=Axis(np.array(v['spline_points_local'])+c0);edges.append((v,ax,k))
        tree=STRtree([ax.line for _,ax,_ in edges]); own={e['id']:a for e,a,key in edges if key==ck}
        for s in runs0:
            ax=own[s['record']]; sta0,sta1=[ax.line.project(Point(*s['xz'][k])) for k in (0,-1)]
            sta=np.linspace(sta0,sta1, max(2,int((sta1-sta0)/2.)+1)); p,n=road_frame(ax,sta); n*=s['side']; yes=[]; reason=Counter()
            for v,n0 in zip(p,n):
                p0=Point(*v[[0,2]]); post=v+n0*4.78; post0=Point(*post[[0,2]]); what='none';
                # Broad filter: candidate post/adjoining lanes at compatible grade,
                # 2 m sampling. This is not a certification of individual footings.
                for i in tree.query(p0,predicate='dwithin',distance=23):
                    e,ox,_=edges[i];
                    if s['record']==e['id'] or e['ref']!=s['ref']:continue
                    st=ox.line.project(p0); t=ox.at(st); dot=float((t-v)@n0)
                    if not 10.25<dot<22 or abs(t[1]-v[1])>.85:continue
                    if np.linalg.norm(t[[0,2]]-v[[0,2]])>dot+2.:continue
                    _,rt=road_frame(ox,[st]); in0=n0/s['side']
                    if rt[0]@in0>-.80:continue
                    if (t-v)@n0-(e['width_m']/2)-4.78<.82:continue
                    ground=level.point(post[[0,2]])
                    if not region.covers(post0) or abs(ground-v[1])>1.05:what='terrain_or_border';continue
                    if road.at(post[[0,2]],ground,.35,.80) is not None:what='road_conflict';continue
                    what='candidate';break
                yes.append(what=='candidate');reason[what]+=1
            for i,k in runs(yes):
                if sta[k-1]-sta[i]<23.:continue
                results.append(dict(code=s['ref'],piece=s['record'],tile=ck,side=s['side'],station_m=[round(sta[i],2),round(sta[k-1],2)],length_on_side_m=round(sta[k-1]-sta[i],2),reason=dict(reason)))
    return results


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--base',type=Path,required=True);p.add_argument('--audit',type=Path,required=True);a=p.parse_args()
    print(json.dumps(survey(a.base,a.audit),indent=2,ensure_ascii=False))
