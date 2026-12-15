"""Local visual pass for speed-change markings and photographed guide signs.

Replaces only matched detail triangles in GTAR, preserving groups 0 through 2.
Reads existing ramp axes and baked elevations. Never grows the road surface.
"""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from shapely import Point, Polygon, STRtree, box, union_all

from .acabado import PAINT_RISE, WHITE, quad, runs
from .build import Axis
from ..marcas.parkings import WORLD, RoadDeck, read, read_chunks, write_mark_group
from ..marcas.traffic import face_clockwise
from ..tunnels.geometry import footprint, lateral, smoothstep
from ..tunnels.mesh_io import Terrain

UP = np.array([0., 1., 0.])
METAL = (.47, .49, .49, 1.)
BACK = (.58, .59, .60, 1.)
BLUE_FACE = (.036, .245, .62, 1.)
EXIT_FACE = (.80, .81, .79, 1.)
INK = (.09, .11, .12, 1.)
WHITE_FACE = (.98, .98, .94, 1.)
FONT = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'


def at_offset(axis, station, offset):
    q = np.array([max(0, station - .08), station, min(axis.length, station + .08)])
    p = axis.at(q)
    return p[1] + offset * lateral(p)[1]


def deck_support(deck, face, rise=PAINT_RISE):
    """Lift a triangle onto native asphalt and reject a chord that clips the deck."""
    points = []
    for v in face:
        hit = deck.at(v[[0,2]], v[1], max_distance=.011, max_height_delta=1.05)
        if hit is None:
            return None
        points.append(np.array([v[0], hit.y + rise, v[2]]))
    q = np.array(points)
    probes = list((q + np.roll(q, 1, axis=0)) / 2) + [q.mean(0)]
    for v in probes:
        hit = deck.at(v[[0,2]],v[1] - rise,max_distance=.014,max_height_delta=.11)
        if hit is None or not .002 < v[1] - hit.y < .068:
            return None
    return face_clockwise(*q, UP, WHITE)


def tangent_frame(axis, station, side):
    c = axis.at(station)
    v = axis.at(station-.20) - axis.at(station+.20)  # drive toward an exit junction
    v[1] = 0
    v /= np.linalg.norm(v)
    right = at_offset(axis, station, side) - c
    return c, v, right


def wide_dashes(axis, side, length, deck):
    faces = []
    accepted = []
    requested = list(np.arange(1.30, length-9., 3.1))
    for start in requested:
        q = axis.sample(start,start+1.45,.30)
        p = axis.at(q)
        n = lateral(p)*side
        l,r=p+n*(3.62-.17),p+n*(3.62+.17)
        buf=[]
        for k in range(len(q)-1):
            for t in ((l[k],r[k],r[k+1]),(l[k],r[k+1],l[k+1])):
                a=deck_support(deck,t)
                if a is None:
                    break
                buf.append(a)
            else:
                continue
            break
        else:
            faces.extend(buf)
            accepted.append(round(float(start),2))
    return faces, accepted, len(requested)


def old_dash_bounds(axis, side, length):
    # Same sampling/stations used by the authored interchange, padded by
    # centimetres to survive the original chunk clipping and float rounding.
    st = axis.sample(0., length)
    p = axis.at(st)
    n = lateral(p)*side
    polys=[]
    for s in np.arange(1.5,length-9.,6.):
        i,j=np.searchsorted(st,[s,s+2.6]); zz=p[i:j+1]; nn=n[i:j+1]
        if len(zz)>=2:
            polys.append(footprint(zz+nn*3.69, zz+nn*3.55))
    return union_all(polys)


def marking_arrow(axis, station, side, lane, fork, deck):
    # Narrow lane-centred silhouette; two arrows, one per lane. The right
    # arrow forks without reaching the separation line or the next lane.
    c,v,n=tangent_frame(axis,station,side)
    p=c+n*lane
    tr=[]
    base=[(-.09,-2.4),(.09,-2.4),(.09,.83),(.29,.83),(0.,2.1),(-.29,.83),(-.09,.83)]
    arms=[base]
    if fork:
        arms.append([(.06,-.88),(.19,-.68),(.88,.67),(1.03,.55),(1.22,1.67),(.58,1.0),(.74,.89),(.08,-.40)])
    import shapely
    shapes=[Polygon(xy) for xy in arms]
    if not all(p.is_valid for p in shapes):
        return []
    for shape in [union_all(shapes)]:
        for tri in shapely.constrained_delaunay_triangles(shape).geoms:
            t=np.array([p+n*x+v*y for x,y in list(tri.exterior.coords)[:3]])
            # Small triangles prevent arrows spanning sloped deck splits.
            todo=[t]
            while todo:
                x=todo.pop(); a,b,o=x
                if max(np.linalg.norm(a-b),np.linalg.norm(b-o),np.linalg.norm(o-a))>.9:
                    ab=(a+b)/2; bo=(b+o)/2; oa=(o+a)/2
                    todo.extend([(a,ab,oa),(ab,b,bo),(oa,bo,o),(ab,bo,oa)])
                else:
                    f=deck_support(deck,x)
                    if f is None:
                        return []
                    tr.append(f)
    return tr


def edge_sections(axis, side, length, deck, occupied):
    """Retain visual road limits where an approach has a safe, unpainted deck."""
    faces=[]; intervals=[]
    for label, a in [('median',14.),('outer',.80*length)]:
        end=min(axis.length-.5,max(length+34.,a+26.))
        if end-a<3.:continue
        st=axis.sample(a,end,.40); p=axis.at(st); n=lateral(p)*side
        extra=3.35*(1-smoothstep(np.clip(st/length,0,1)))
        offsets=(-3.51*np.ones(len(st))) if label=='median' else (3.53+extra)
        l=p+n*(offsets-.06)[:,None]; r=p+n*(offsets+.06)[:,None]
        groups=[]
        for k in range(len(st)-1):
            v=np.array([l[k],r[k],r[k+1],l[k+1]])
            poly=Polygon(v[:,[0,2]])
            if not poly.is_valid or any(abs(occupied[1][j]-v[:,1].mean())<.85 for j in occupied[0].query(poly.buffer(.055),predicate='intersects')):
                groups.append([]);continue
            roads=[deck_support(deck,v[list(i)]) for i in [(0,1,2),(0,2,3)]]
            groups.append(roads if all(x is not None for x in roads) else [])
        for i,j in runs([bool(b) for b in groups]):
            if st[j]-st[i]<2.3:continue
            intervals.append(dict(edge=label, start_m=round(float(st[i]),2),end_m=round(float(st[j]),2)))
            faces.extend(x for b in groups[i:j] for x in b)
    return faces,intervals


def raster_rects(mask):
    """Merge scanline runs into non-overlapping rectangles of foreground."""
    active={}
    for y,row in enumerate(np.vstack((mask, np.zeros((1,mask.shape[1]),dtype=bool)))):
        x=np.flatnonzero(np.diff(np.r_[False,row,False])).reshape(-1,2)
        alive={tuple(k) for k in x}
        for key,y0 in list(active.items()):
            if key not in alive:
                yield key[0],y0,key[1],y
                del active[key]
        for key in alive:
            active.setdefault(key,y)


def sign_texture(legend, exit_panel=False):
    size=(170,153); im=Image.new('L',size); d=ImageDraw.Draw(im)
    def text(x,y,s,f):
        while True:
            font=ImageFont.truetype(FONT,f)
            if f<=8 or d.textlength(s,font=font)<152:
                break
            f-=1
        d.text((x,y),s,fill=255,font=font,anchor='mm')
    def arrow(x,y,diag=False):
        pts=[(-3,-12),(3,-12),(3,-1),(10,-1),(0,10),(-10,-1),(-3,-1)]
        if diag:
            pts=[((a+b)*.707,(-a+b)*.707) for a,b in pts]
        d.polygon([(x+a,y+b) for a,b in pts],fill=255)
    d.rounded_rectangle((3,3,166,149),radius=8,outline=255,width=2)
    if exit_panel:
        d.line((5,25,165,25),fill=255,width=2)
        text(26,14,'↗',21); text(151,15,legend[0],17)
        for i,s in enumerate(legend[1:]):
            text(85,(53 if len(legend)==4 else 38)+17*i,s,20 if len(legend)==4 else (16 if i<4 else 15))
        arrow(86,132,True)
    else:
        d.rounded_rectangle((57,8,113,29),radius=2,outline=255,width=2)
        text(85,19,legend[0],18)
        for i,s in enumerate(legend[1:]):
            text(85,(63 if len(legend)==3 else 46)+23*i,s,24 if len(legend)==3 else 22)
        arrow(25,137); arrow(145,137)
    return np.asarray(im)>105


def frame_box(out, p, n, v, width, height, depth, color):
    pts=[p+n*x*width/2+UP*y*height/2+v*z*depth/2 for x,y,z in [(-1,-1,-1),(1,-1,-1),(1,1,-1),(-1,1,-1),(-1,-1,1),(1,-1,1),(1,1,1),(-1,1,1)]]
    for ids,normal in [((0,1,2,3),-v),((4,5,6,7),v),((0,3,7,4),-n),((1,2,6,5),n),((3,2,6,7),UP),((0,1,5,4),-UP)]:
        quad(out,*(pts[i] for i in ids),normal,color)


def draw_panel(out, center, v, right, width, height, legend, exit_panel):
    frame_box(out,center,right,v,width,height,.13,BACK)
    f=center-v*.071
    fill,ink=(EXIT_FACE,INK) if exit_panel else (BLUE_FACE,WHITE_FACE)
    quad(out,f-right*width/2-UP*height/2,f+right*width/2-UP*height/2,
         f+right*width/2+UP*height/2,f-right*width/2+UP*height/2,-v,fill)
    mask=sign_texture(legend,exit_panel); H,W=mask.shape; f=f-v*.005
    for a,b,c,d in raster_rects(mask):
        x0,x1=(a/W-.5)*width,(c/W-.5)*width; y0,y1=(.5-d/H)*height,(.5-b/H)*height
        quad(out,f+right*x0+UP*y0,f+right*x1+UP*y0,f+right*x1+UP*y1,f+right*x0+UP*y1,-v,ink)
    # Back of sign: two stiffeners visible coming the other way.
    for h in (-.65,.62):
        frame_box(out,center+v*.09+UP*h,right,v,width,.085,.06,METAL)


def gantry(axis, station, side, ground, deck, through, exit_legend):
    c,v,right=tangent_frame(axis,station,side)
    probes=[deck.at((c+s*right)[[0,2]], c[1],max_distance=.012,max_height_delta=1.05) for s in np.arange(-3.55,6.4,.20)]
    peak=max(p.y for p in probes if p is not None)
    # Uprights are outside the rendered/physical carriageway, not placed on an
    # assumed shoulder. Start narrow for the median and walk outward if needed.
    offsets=[]
    for direction,limit in ((-1,-4.9),(1,7.15)):
        for j in range(15):
            o=limit+direction*j*.19
            p=c+right*o
            if deck.at(p[[0,2]],c[1],max_distance=.30,max_height_delta=1.25) is None:
                offsets.append(o);break
        else:
            raise ValueError('No verified room for gantry upright')
    lo,hi=offsets; buf=[]; lower=peak+5.28; A=lower+1.04; B=lower+2.20
    for o in offsets:
        pp=c+right*o; base=ground(pp[[0,2]])-.07
        foot=c+right*o; foot[1]=(B+base)/2
        frame_box(buf,foot,right,v,.21,B-base,.24,METAL)
    cross=c+right*(lo+hi)/2
    for k in (A,B):
        pp=cross.copy();pp[1]=k;frame_box(buf,pp,right,v,hi-lo,.115,.15,METAL)
    for o in np.linspace(lo,hi,8)[1:-1]:
        pp=c+right*o;pp[1]=(A+B)/2;frame_box(buf,pp,right,v,.055,B-A,.08,METAL)
    pp=c+right*(-.95)-v*.19;pp[1]=lower+1.40; draw_panel(buf,pp,v,right,3.40,2.80,through,False)
    pp=c+right*1.98-v*.19;pp[1]=lower+1.40; draw_panel(buf,pp,v,right,2.26,2.80,exit_legend,True)
    return buf, dict(center=c.round(4).tolist(),post_offsets_m=offsets,under_board_clearance_m=round(lower-peak,2))


def render(base, painted, output, spec, sign_spec):
    out=output.resolve()
    if any(out.is_relative_to(p.resolve()) for p in (base,painted)):
        raise ValueError('Use an output directory separate from both inputs')
    cell=spec['chunk']; keys={cell}|{k for r in spec['ramps'] for k,_ in r['trunk_extension']}
    data={}; asphalt=[]; all_bounds=[]
    for k in sorted(keys):
        rel=WORLD/'chunks'/k; d=base/rel; center2=read(d/'road_graph.json')['chunk_center_world_xz']; center=np.array([center2[0],0.,center2[1]]); graph=read(d/'road_graph.json'); edges={e['id'][-4:]:np.array(e['spline_points_local'])+center for e in graph['edges']}
        src=painted/rel/'roads_mesh.bin'; src=src if src.is_file() else d/'roads_mesh.bin'
        groups=read_chunks(src,b'GTAR')
        for x in groups:x[:,:,:3]+=center
        asphalt.extend(groups[:2]); bounds=box(center[0]-250,center[2]-250,center[0]+250,center[2]+250)
        data[k]=dict(rel=rel, center=center, src=src, edges=edges, marks=groups[3], bounds=bounds, terrain=Terrain(d/'terrain_mesh.bin',center), removed=set(), paint=[], signs=[])
        all_bounds.append(bounds)
    deck=RoadDeck(asphalt,box(*union_all(all_bounds).bounds))
    paint_surfaces=[]; paint_y=[]
    for d in data.values():
        for tri in d['marks']:
            if tri[:,4].min()>.65 and tri[:,6:9].min()>.72:
                a=Polygon(tri[:,[0,2]])
                if a.is_valid and a.area>1e-6:
                    paint_surfaces.append(a); paint_y.append(tri[:,1].mean())
    occupied=(STRtree(paint_surfaces),paint_y)
    def find_chunk(xz):
        p=Point(*xz)
        return min(keys,key=lambda k:(data[k]['bounds'].distance(p),np.linalg.norm((data[k]['center'][[0,2]]-xz))))
    def ground(xz): return data[find_chunk(xz)]['terrain'].point(xz)
    def place(arr, group):
        for f in arr:
            data[find_chunk(f[:,[0,2]].mean(0))][group].append(f)
    report=dict(ramps={},chunks={})
    for r in spec['ramps']:
        rid=r['id']; split=r['junction']=='split'; ramp=np.vstack([data[cell]['edges'][k][:-1] for k in r['ramp']]+[data[cell]['edges'][r['ramp'][-1]][-1:]])
        ref=Axis(ramp); j=ramp[0 if split else -1]; probe=ref.at(32 if split else ref.length-32)
        parts=[]; last=j
        for k,e in r['trunk_extension']:
            p=data[k]['edges'][e]
            if np.linalg.norm(p[-1,[0,2]]-last[[0,2]])<np.linalg.norm(p[0,[0,2]]-last[[0,2]]):p=p[::-1]
            if np.linalg.norm(p[0,[0,2]]-last[[0,2]])>.06:raise ValueError('Non-continuous approach')
            parts.append(p);last=p[-1]
        axis=Axis(np.vstack([x[:-1] for x in parts]+[last])); side=int(np.sign((probe-j)@lateral(axis.at(np.array([0.,3.])))[0])); assert side
        length=r['aux_m']; tris,stations,total=wide_dashes(axis,side,length,deck)
        old=old_dash_bounds(axis,side,length).buffer(.010); removed=0; stats={}
        if len(stations)==total:
            for k,d in data.items():
                mn=d['marks'].mean(1); x0,z0,x1,z1=old.bounds
                yes=(mn[:,0]>=x0)&(mn[:,0]<=x1)&(mn[:,2]>=z0)&(mn[:,2]<=z1)&(mn[:,4]>.7)&(mn[:,6]>.75)&(mn[:,7]>.75)&(mn[:,8]>.75)
                for i in np.flatnonzero(yes):
                    p=Point(*mn[i,[0,2]])
                    if old.covers(p) and abs(mn[i,1]-axis.at(axis.line.project(p))[1])<1.04:
                        d['removed'].add(int(i));removed+=1
            place(tris,'paint')
        else:
            tris=[]
        stats.update(wide_dashes=len(stations) if tris else 0,requested_dashes=total,paint_triangles=len(tris),replaced_old_triangles=removed)
        edges,intervals=edge_sections(axis,side,length,deck,occupied);place(edges,'paint');stats['edge_intervals']=intervals
        if split:
            s=sign_spec['approaches'][rid]; arrows=[]
            for delta in (0.,2.,-2.,4.,-4.,6.,-6.):
                sta=s['arrow_station_m']+delta
                if not s['gantry_station_m']+4. < sta < axis.length-3.:continue
                a1=marking_arrow(axis,sta,side,-1.72,False,deck)
                a2=marking_arrow(axis,sta,side,1.63,True,deck)
                if a1 and a2:
                    arrows=[*a1,*a2];stats['arrow_station_m']=sta;break
            place(arrows,'paint'); stats['arrow_triangles']=len(arrows)
            structure,where=gantry(axis,s['gantry_station_m'],side,ground,deck,[sign_spec['route'],*s['through']],[sign_spec['exit_number'],*sign_spec['exit_destinations']]); place(structure,'signs');stats['gantry']=where
        # Measure the continuous support outside the existing through edge when
        # not in the auxiliary lane. No simulated shoulder over bare terrain.
        off=[]
        if split:
            for s in np.arange(length+3, min(axis.length-2,length+37),4.):
                mm=0.
                for x in np.arange(.10,2.01,.10):
                    p=at_offset(axis,s,side*(3.53+x))
                    if deck.at(p[[0,2]],p[1],max_distance=.007,max_height_delta=.95) is None:break
                    mm=x
                off.append(round(mm,2))
        stats['asphalt_m_outside_outer_edge_before_taper']=off
        report['ramps'][rid]=stats
    out.mkdir(parents=True,exist_ok=True)
    for k,d in data.items():
        if not (d['paint'] or d['signs'] or d['removed']):continue
        dest=output/d['rel']/'roads_mesh.bin'
        if not dest.resolve().is_relative_to(out):raise ValueError('A symlink points outside the preview')
        dest.parent.mkdir(parents=True,exist_ok=True)
        added=np.asarray([*d['paint'],*d['signs']]).reshape(-1,3,10)
        with TemporaryDirectory(prefix='.s20-guide-',dir=dest.parent) as tmp:
            mesh=Path(tmp)/'roads_mesh.bin'
            write_mark_group(d['src'],mesh,np.concatenate([np.delete(d['marks'],sorted(d['removed']),axis=0),added]),d['center'])
            mesh.replace(dest)
        report['chunks'][k]={'paint':len(d['paint']),'sign':len(d['signs']),'removed':len(d['removed'])}
    with TemporaryDirectory(prefix='.s20-guide-',dir=output) as tmp:
        path=Path(tmp)/'guiado-review.json';path.write_text(json.dumps(report,indent=2)+'\n');path.replace(output/'guiado-review.json')
    return report


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--base',type=Path,required=True)
    cli.add_argument('--painted',type=Path,required=True)
    cli.add_argument('--output',type=Path,required=True)
    cli.add_argument('--site',type=Path,default=Path('pipeline/interchanges/sites/s20_alisal_corban.json'))
    cli.add_argument('--sign-spec',type=Path,default=Path('pipeline/interchanges/sites/s20_alisal_guiado.json'))
    a=cli.parse_args();print(json.dumps(render(a.base,a.painted,a.output,read(a.site),read(a.sign_spec)),indent=2))
