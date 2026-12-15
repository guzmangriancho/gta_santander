"""Non-colliding motorway edge finish, following the baked road deck."""
import argparse
import json
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from shapely import LineString, Point, Polygon, STRtree, box

from .build import Axis
from ..marcas.parkings import WORLD, RoadDeck, read, read_chunks, write_mark_group
from ..marcas.traffic import face_clockwise
from ..tunnels.mesh_io import Terrain
from ..tunnels.geometry import lateral

UP = np.array([0., 1., 0.])
WHITE = (.90, .91, .90, 1.)
METAL = (.53, .58, .60, 1.)
POST = (.43, .48, .49, 1.)
DARK = (.40, .44, .46, 1.)
PAINT_RISE = .033


def runs(good):
    i = 0
    while i < len(good):
        if not good[i]:
            i += 1
            continue
        j = i + 1
        while j < len(good) and good[j]:
            j += 1
        yield i, j
        i = j


def quad(buf, a,b,c,d, n,col, back=None):
    for x,y,z in ((a,b,c),(a,c,d)):
        if np.linalg.norm(np.cross(y-x,z-x)) < 1e-7:
            continue
        buf.append(face_clockwise(x,y,z,n,col))
        if back is not None:
            buf.append(face_clockwise(x,y,z,-n,back))


def sample_strip(deck, a, b):
    pts = np.array([a,.5*(a+b),b])
    # The authored interchange surface can sit below its logical lane spline.
    # .90 m is still well inside the separation of its two levels. The mesh,
    # never the graph height, supplies every painted vertex.
    hits = [deck.at(v[[0,2]], v[1], max_distance=.012, max_height_delta=.90) for v in pts]
    if any(x is None for x in hits) or np.ptp([x.y for x in hits]) > .13:
        return None
    return np.array([[a[0],hits[0].y+PAINT_RISE,a[2]],[b[0],hits[-1].y+PAINT_RISE,b[2]]])


def strip_faces(axis, start,end, off,width, deck, native, occupancy):
    q=axis.sample(start,end,.42)
    p=axis.at(q); n=lateral(p)
    station=[sample_strip(deck,v+(off-width/2)*d,v+(off+width/2)*d) for v,d in zip(p,n)]
    ok=[]; tally=Counter(); tris=[]; metres=0.
    for i in range(len(q)-1):
        a,b=station[i:i+2]
        code='ok'
        if a is None or b is None or sample_strip(deck, (p[i]+p[i+1])/2+(off-width/2)*(n[i]+n[i+1])/2,
                                                  (p[i]+p[i+1])/2+(off+width/2)*(n[i]+n[i+1])/2) is None:
            code='no_asphalt_at_grade'
        else:
            poly=Polygon(np.vstack((a,b[::-1]))[:,[0,2]]); lev=p[i:i+2,1].mean()
            if not poly.is_valid or not native.covers(poly):
                code='native_boundary'
            elif any(abs(occupancy[1][j]-lev)<.45 for j in occupancy[0].query(poly.buffer(.16),predicate='intersects')):
                code='existing_paint'
        tally[code]+=1; ok.append(code=='ok')
    recorded=[]
    for i,j in runs(ok):
        if q[j]-q[i]<2.8:
            tally['short_gap_fragment']+=j-i
            continue
        recorded.append([round(float(q[i]),2),round(float(q[j]),2)])
        metres+=q[j]-q[i]
        for k in range(i,j):
            a,b=station[k:k+2]; quad(tris,a[0],a[1],b[1],b[0],UP,WHITE)
    return tris, round(float(metres),2), dict(tally), recorded


def guardrail(axis,other,start,end,ground,deck,native,bridge):
    q=np.linspace(start,end,int(np.ceil((end-start)/1.10))+1); railaxis=axis.at(q); n=lateral(railaxis)
    dots=[np.dot(np.asarray(other.line.interpolate(other.line.project(Point(*p[[0,2]]))).coords[0])-p[[0,2]],t[[0,2]]) for p,t in zip(railaxis,n)]
    side=np.sign(np.median(dots))
    p=railaxis+n*side*4.78; road_y=p[:,1].copy(); p[:,1]=[ground.point(v[[0,2]]) for v in p]
    ok=[]; tally=Counter(); tris=[]; length=0.; posts=0; intervals=[]
    for k in range(len(q)-1):
        a,b=p[k:k+2]; segment=LineString([a[[0,2]],b[[0,2]]]);
        code='ok'
        if side==0 or min(abs(dots[k]),abs(dots[k+1]))<10.25 or dots[k]*side<=0 or dots[k+1]*side<=0:
            code='median_narrow_or_ambiguous'
        elif not native.covers(segment.buffer(.35)) or bridge.distance(segment)<7.50:
            code='bridge_or_boundary'
        elif abs(b[1]-a[1])>.35*(q[k+1]-q[k]) or np.any(abs(p[k:k+2,1]-road_y[k:k+2])>1.05):
            code='terrain_at_wrong_grade'
        elif any(deck.at(m[[0,2]],m[1],max_distance=.26,max_height_delta=.8) is not None for m in (a,b,(a+b)/2)):
            code='native_road_overlap'
        tally[code]+=1;ok.append(code=='ok')
    for i,j in runs(ok):
        if q[j]-q[i]<21:
            tally['short_run']+=j-i
            continue
        length+=q[j]-q[i]; intervals.append([round(float(q[i]),2),round(float(q[j]),2)])
        total=q[j]-q[i]; rows=p[i:j+1]; nn=n[i:j+1]*side; s=q[i:j+1]-q[i]
        fade=.42+.58*np.clip(np.minimum(s,total-s)/4.,0,1)
        profile=[(-.02,.58),(-.12,.63),(-.015,.69),(-.12,.75),(-.02,.80)]
        layers=[rows+off*nn+UP*fade[:,None]*y for off,y in profile]
        for l,u in zip(layers,layers[1:]):
            for k in range(len(rows)-1):
                quad(tris,l[k],u[k],u[k+1],l[k+1],-nn[k],METAL,DARK)
        for at in np.arange(1.4,total-1.,3.8):
            k=np.searchsorted(s,at,side='right')-1
            frac=(at-s[k])/(s[k+1]-s[k]); v=rows[k]+(rows[k+1]-rows[k])*frac
            z=nn[k]; x=np.cross(z,UP)
            w=.057; h=.69*(fade[k]+(fade[k+1]-fade[k])*frac)
            corners=[v+u*x*w+t*z*w-UP*.04 for u,t in ((1,1),(-1,1),(-1,-1),(1,-1))]
            for a,b in zip(corners,corners[1:]+corners[:1]):
                normal=(a+b)/2-(v-UP*.04);normal/=np.linalg.norm(normal)
                quad(tris,a,b,b+UP*(h+.04),a+UP*(h+.04),normal,POST)
            posts+=1
    return tris,round(float(length),2),posts,dict(tally),intervals


def build(base,output,site):
    if base.resolve()==output.resolve() or output.resolve().is_relative_to(base.resolve()):
        raise ValueError('The preview must be outside the base')
    ck=site['chunk']; rel=WORLD/'chunks'/ck; d=base/rel; graph=read(d/'road_graph.json'); cx,cz=graph['chunk_center_world_xz']; center=np.array([cx,0.,cz]); limits=box(cx-249.6,cz-249.6,cx+249.6,cz+249.6)
    groups=read_chunks(d/'roads_mesh.bin',b'GTAR');
    for m in groups:m[:,:,:3]+=center
    deck=RoadDeck(groups[:2],limits)
    t=Terrain(d/'terrain_mesh.bin',center)
    e={v['id'].split('_')[-1]:v for v in graph['edges']}
    def get(id): return Axis(np.array(e[id]['spline_points_local'])+center)
    bridge=get(site['bridge']).line; paint=[]; alt=[]; report={'chunk':ck,'stripes':[], 'rails':[]}
    pg=[(Polygon(row[:,[0,2]]),row[:,1].mean()) for row in groups[3] if row[:,4].min()>.55]
    pg=[i for i in pg if i[0].area>1e-6]; occupancy=(STRtree([i[0] for i in pg]),[i[1] for i in pg]);
    main={v['edge']:v for v in site['trunks']}
    for v in site['trunks']+site['links']:
        ident=v['edge'];record=e[ident];axis=get(ident);links=ident not in main
        if record['highway']!=('motorway_link' if links else 'motorway') or record['width_m']<3.6:
            raise ValueError('Unexpected road class or width')
        allow=v.get('ends',[9,9]); n0=lateral(axis.at(np.array([axis.length*.47,axis.length*.53])))[0]; side=0.
        if not links:
            other_id=next(i for i in main if i!=ident); other=get(other_id); point=axis.at(axis.length*.50)
            nearest=np.array(other.line.interpolate(other.line.project(Point(*point[[0,2]]))).coords[0]); side=np.sign((nearest-point[[0,2]])@n0[[0,2]])
        for k in (-1.,1.):
            ends=allow if links or k!=side else [v.get('median_end',13)]*2;
            if axis.length-sum(ends)<9:continue
            off=k*(record['width_m']/2-(.27 if not links else .21))
            a,L,counts,interval=strip_faces(axis,ends[0],axis.length-ends[1],off,.15 if not links else .12,deck,limits,occupancy);
            paint+=a;report['stripes'].append({'edge':record['id'],'osm':record['osm_id'],'side':int(k),'type':'ramal' if links else 'mediana' if k==side else 'exterior','m':L,'counts':counts,'intervals':interval})
        if links:continue
        a,L,num,counts,interval=guardrail(axis,other,21.,axis.length-23.,t,deck,limits,bridge);alt+=a
        report['rails'].append({'edge':record['id'],'m':L,'posts':num,'counts':counts,'intervals':interval})
    report['triangles']={'paint':len(paint),'rail':len(alt)}
    outroot=output.resolve(); dest=output/rel/'roads_mesh.bin'; report_path=output/'acabado-review.json'
    if not dest.resolve().is_relative_to(outroot) or not report_path.resolve().is_relative_to(outroot):
        raise ValueError('A symlink would write outside the preview')
    arr=np.asarray(paint+alt).reshape(-1,3,10)
    dest.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(prefix='.s20-',dir=dest.parent) as tmp:
        preview=Path(tmp)/'roads_mesh.bin'
        write_mark_group(d/'roads_mesh.bin',preview,np.concatenate([groups[3],arr]),center)
        preview.replace(dest)
    with TemporaryDirectory(prefix='.s20-',dir=output) as tmp:
        preview=Path(tmp)/'acabado-review.json'
        preview.write_text(json.dumps(report,indent=2)+'\n')
        preview.replace(report_path)
    return report


if __name__=='__main__':
    CLI=argparse.ArgumentParser(description=__doc__);CLI.add_argument('site',type=Path);CLI.add_argument('--base',type=Path,required=True);CLI.add_argument('--output',type=Path,required=True);a=CLI.parse_args(); print(build(a.base,a.output,read(a.site))['triangles'])
