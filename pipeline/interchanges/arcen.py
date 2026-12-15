"""Add a supported shoulder and a short painted fork on one S-20 exit.

No existing asphalt triangles are deleted or moved. Candidate triangles are
clipped out of the baked asphalt at grade, so the wheel does not see a layer
sitting over an existing lane. Refuse poor seams, terrain conflicts and spill
outside the authored window. Group 0 gives new surfaces normal road collision.
"""
import argparse
import json
import struct
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from shapely import LineString, Point, Polygon, STRtree, box, union_all

from .build import ASPHALT, Axis, deck_triangles
from .guiado import PAINT_RISE, deck_support
from ..marcas.parkings import WORLD, RoadDeck, read, read_chunks, write_mark_group
from ..tunnels.geometry import footprint as strip_footprint, lateral, smoothstep
from ..tunnels.mesh_io import Terrain, clip_triangles

CELL='c_19_11'
RAMP='0001'
MAIN='0069'
SHOULDER=(8.,111.,10.,1.67)
GORES=(74.,85.5)
INPUT_HASHES={
    'roads_mesh.bin':'910ae4563fdcf162e88c05374b2a8e513442159e3184fe1ca39b8ded6b1a30dd',
    'terrain_mesh.bin':'1e28f1b20531d077da6d8938d94ddab05428354e2beeaa3fe6553c85dc598fab',
    'road_graph.json':'4976e70da9ce8cca9a32a2c28caf4e98c279932c8fbea338abaaa7a6dd751455',
}


def road_frame(axis, stations):
    q=np.asarray(stations)
    p=axis.at(q)
    n=np.array([lateral(axis.at([k-.08,k+.08]))[0] for k in q])
    return p,n


def mesh_parts(raw):
    if struct.unpack_from('<4sII',raw)!=(b'GTAR',3,4):raise ValueError('Only GTAR v3')
    a=12; groups=[]
    for _ in range(4):
        nv,ni=struct.unpack_from('<II',raw,a); b=a+8+nv*40+ni*4
        groups.append(raw[a:b]);a=b
    if a!=len(raw):raise ValueError('Unexpected GTAR payload length')
    return groups


def append_major(source,dest,faces,center):
    """Add indexed triangles, preserving the original vertex/index sequences."""
    raw=source.read_bytes(); a,*others=mesh_parts(raw)
    v,i=struct.unpack_from('<II',a); vv=np.asarray(faces,float).reshape(-1,10).copy(); vv[:,:3]-=center
    rows,ix=np.unique(vv.round(6),axis=0,return_inverse=True)
    p=8; result=bytearray(struct.pack('<II',v+len(rows),i+len(ix)))
    for lo,hi in ((0,3),(3,6),(6,10)):
        d=v*(hi-lo)*4;result+=a[p:p+d];result+=np.asarray(rows[:,lo:hi],'<f4').tobytes();p+=d
    result+=a[p:];result+=np.asarray(ix+v,'<u4').tobytes()
    dest.write_bytes(raw[:12]+result+b''.join(others))


def probes(tri):
    return np.vstack((tri, .5*(tri+np.roll(tri,1,axis=0)), tri.mean(0)))


def surface_row(deck,row):
    out=[]
    for v in row:
        h=deck.at(v[[0,2]],v[1],.003,1.3)
        if h is None:raise ValueError(f'No asphalt at seam {v.tolist()}')
        out.append(np.array([v[0],h.y,v[2]]))
    return np.asarray(out)


def make_shoulder(deck,ramp,main):
    start,end,fade,extra=SHOULDER; q=ramp.sample(start,end,.38); p,n=road_frame(ramp,q)
    if (main.at(main.line.project(Point(*p[len(q)//2,[0,2]])))-p[len(q)//2])@n[len(q)//2]<0:n=-n
    outside=-n
    old=surface_row(deck,p+3.73*outside)
    width=extra*smoothstep(np.minimum(q-start,end-q)/fade)
    outer=old+outside*(width+.074)[:,None];outer[:,1]-=.012*(width+.074)
    strips=[old+(outer-old)*f for f in np.linspace(0,1,5)]
    return np.array([f for l,r in zip(strips[:-1],strips[1:]) for f in deck_triangles(l,r,ASPHALT)]), q,p,outside,outer


def make_gore(deck,ramp,main):
    q=ramp.sample(*GORES,.38); p,n=road_frame(ramp,q)
    t=main.at([main.line.project(Point(*v[[0,2]])) for v in p])
    if (t[-1]-p[-1])@n[-1]<0:n=-n
    ri=surface_row(deck,p+3.67*n)
    mi=[]
    for v,d,c in zip(p,n,t):
        # The trunk as seen from a ramp-normal section is not perfectly
        # parallel. Find the actual nearest inward edge, at the trunk level.
        middle=(c-v)@d; h=None
        for o in np.linspace(max(3.7,middle-4.),middle-3.1,41):
            w=v+o*d; s=deck.at(w[[0,2]],c[1],.003,.58)
            if s is not None and abs(s.y-c[1])<.26:
                q1=w+d*.09; rr=deck.at(q1[[0,2]],s.y,.003,.20)
                if rr is not None:q1[1]=rr.y;h=q1;break
        if h is None:raise ValueError(f'Cannot tie trunk at {v.tolist()}')
        mi.append(h)
    mi=np.asarray(mi)
    strips=[ri+(mi-ri)*f for f in np.linspace(0,1,6)]
    return np.array([f for l,r in zip(strips[:-1],strips[1:]) for f in deck_triangles(l,r,ASPHALT)]), q,ri,mi



def clear_crossed_edges(faces, ramp, main):
    # The old asphalt edges continued through the overlapping platform as
    # an X. Stop only their two white stripes before the shared nose.
    masks=[]
    for axis,off,end in ((ramp,3.59,70.10),(main,-3.53,70.10)):
        q=axis.sample(42.,end,.32); p,n=road_frame(axis,q)
        masks.append(strip_footprint(p+(off-.11)*n,p+(off+.11)*n))
    cut=union_all(masks)
    def trim(f):
        if f[:,4].min()<.70 or f[:,6:9].min()<.75:return None
        m=f[:,:3].mean(0)
        nominal=ramp.at(ramp.line.project(Point(*m[[0,2]])))[1]
        return cut if abs(m[1]-nominal)<1.35 else None
    return clip_triangles(faces,trim,cut)


def grid_tris(project, poly, deck):
    from ..tunnels.geometry import triangles
    for xy in triangles(poly):
        todo=[xy]
        while todo:
            v=todo.pop(); a,b,c=v
            if max(np.linalg.norm(a-b),np.linalg.norm(b-c),np.linalg.norm(c-a))>.56:
                ab=(a+b)/2;bc=(b+c)/2;ca=(c+a)/2
                todo.extend(np.asarray(k) for k in ((a,ab,ca),(ab,b,bc),(ca,bc,c),(ab,bc,ca)))
            else:
                tri=deck_support(deck,np.array([project(k) for k in v]))
                if tri is None:raise ValueError(f'Unsupported paint {v.tolist()}')
                yield tri


def build(base,painted,output):
    out=output.resolve(); src=painted/WORLD/'chunks'/CELL/'roads_mesh.bin'
    if any(out.is_relative_to(p.resolve()) for p in (base,painted)):raise ValueError('Separate output required')
    rel=WORLD/'chunks'/CELL; b=base/rel
    for p0 in (src,b/'road_graph.json',b/'terrain_mesh.bin'):
        if sha256(p0.read_bytes()).hexdigest()!=INPUT_HASHES[p0.name]:
            raise ValueError(f'{p0.name} differs from the reviewed S-20 reference')
    j=read(b/'road_graph.json'); cx,cz=j['chunk_center_world_xz']; c=np.array([cx,0.,cz]); bounds=box(cx-250,cz-250,cx+250,cz+250)
    es={v['id'][-4:]:Axis(np.asarray(v['spline_points_local'])+c) for v in j['edges'] if v['id'][-4:] in (RAMP,MAIN)}
    ramp,main=es[RAMP],es[MAIN]; region=LineString(ramp.at(np.linspace(5,116,80))[:,[0,2]]).buffer(14.); terrain=Terrain(b/'terrain_mesh.bin',c)
    groups=read_chunks(src,b'GTAR')
    for g in groups:g[:,:,:3]+=c
    native=RoadDeck(groups[:2],region)
    shoulder, q,p,n,outer=make_shoulder(native,ramp,main); gore,gq,gr,gt=make_gore(native,ramp,main)
    y0,y1=min(p[:,1].min(),gr[:,1].min())-1.5,max(p[:,1].max(),gr[:,1].max())+1.
    occupied=union_all([poly for poly,(a,y,g) in zip(native.polys,native.planes) if y0<y<y1]);
    extra=[]; seam=[]; clear=[]; max_cross=[]; areas=[]; added=[]
    for label, faces in [('arcen',shoulder),('cebreado',gore)]:
        ext=clip_triangles(faces,lambda _:occupied,occupied)
        if not len(ext):raise ValueError(f'No new road area: {label}')
        width=[]
        for t in ext:
            tri=t[:,:3]; poly=Polygon(tri[:,[0,2]])
            if not bounds.buffer(-.01).covers(poly):raise ValueError('Chunk boundary')
            if poly.intersection(occupied).area>2e-7:raise ValueError('Would overlap an original lane')
            for v in probes(tri):
                z=terrain.point(v[[0,2]]);clear.append(float(v[1]-z))
                h=native.at(v[[0,2]],v[1],.002,.25)
                if h is not None:seam.append(abs(v[1]-h.y))
            max_cross.append(float(np.linalg.norm(t[0,[3,5]])/t[0,4]))
        footprint=union_all([Polygon(t[:,[0,2]]) for t in ext]); areas.append(footprint.area); extra.append(ext);added.append((label,footprint,ext))
    if min(clear)<.022 or max(clear)>.31 or not seam or max(seam)>.028 or max(max_cross)>.19:
        raise ValueError(f'Physical fit: terrain={min(clear):.3f}..{max(clear):.3f}, seam={max(seam):.3f}, max slope={max(max_cross):.3f}')
    extension=np.concatenate(extra); complete=RoadDeck([*groups[:2],extension],region)
    marks=[]
    paint_front=clear_crossed_edges(groups[3],ramp,main); markpoly=[]
    for f in paint_front:
        if f[:,4].min()<.65 or f[:,6:9].min()<.70 or not y0<f[:,1].mean()<y1:continue
        k=Polygon(f[:,[0,2]])
        if k.is_valid and k.area>1e-7 and region.intersects(k):markpoly.append(k)
    paint_tree=STRtree(markpoly)
    for i in range(len(q)-1):
        a,b=p[i]+3.57*n[i],p[i+1]+3.57*n[i+1]
        z=[a-.06*n[i],a+.06*n[i],b+.06*n[i+1],b-.06*n[i+1]]
        poly=Polygon(np.asarray(z)[:,[0,2]])
        # Existing edge paint stays where it already does the job.
        if len(paint_tree.query(poly.buffer(.16),predicate='intersects')):continue
        for tri in (np.array(z)[[0,1,2]],np.array(z)[[0,2,3]]):
            f=deck_support(complete,tri)
            if f is None:raise ValueError('Unsupported shoulder edge line')
            marks.append(f)
    edge_tris=len(marks)
    # Chevron bars on the shared deck fill, inset from both original lane edges.
    def gore_proj(x):
        s,f=x; a=np.array([np.interp(s,gq,gr[:,i]) for i in range(3)]); b=np.array([np.interp(s,gq,gt[:,i]) for i in range(3)]);
        p=(1-f)*a+f*b; p[1]=(a[1]+b[1])/2;return p
    stripes=0
    for s in (77.0,80.0,83.0):
        q2=np.array([gore_proj(v) for v in [(s+.75,.15),(s,.5),(s+.75,.85),(s+1.11,.85),(s+.36,.5),(s+1.11,.15)]])
        poly=Polygon(q2[:,[0,2]]); ym=float(q2[:,1].mean())
        if len(paint_tree.query(poly.buffer(.035),predicate='intersects')):continue
        mark=list(grid_tris(lambda v:[v[0],ym,v[1]],poly,complete)); marks.extend(mark); stripes+=1
    if stripes<2:raise ValueError('Too little safe chevron area')
    dest=output/rel/'roads_mesh.bin'
    if not dest.resolve().is_relative_to(out):raise ValueError('Output symlink escapes the preview directory')
    dest.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=dest.parent) as d:
        tmp=Path(d)/'roads.bin'; new=Path(d)/'done.bin'
        append_major(src,tmp,extension,c); write_mark_group(tmp,new,np.concatenate([paint_front,marks]),c); new.replace(dest)
    native_count=len(groups[0]); parsed=read_chunks(dest,b'GTAR'); old_raw=read_chunks(src,b'GTAR')
    if not np.array_equal(parsed[0][:native_count],old_raw[0]) or not all(np.array_equal(parsed[k],old_raw[k]) for k in [1,2]):raise ValueError('Native geometry changed')
    assert len(parsed[3])==len(paint_front)+len(marks)
    for g in parsed:g[:,:,:3]+=c
    deck=RoadDeck(parsed[:2],region); collisions=[]; paint_test=[]
    for label,poly,ext in added:
        for f in ext[::max(1,len(ext)//32)]:
            v=np.mean(f[:,:3],axis=0); hit=deck.at(v[[0,2]],v[1],.003,.06)
            if hit is None or abs(hit.y-v[1])>.008:raise ValueError('Missing new asphalt after binary round trip')
            collisions.append({'id':label,'p':v.tolist()})
    for f in parsed[3][-len(marks):]:
        for v in probes(f[:,:3]):
            hit=deck.at(v[[0,2]], v[1]-PAINT_RISE, .015,.095)
            if hit is None or not .002<v[1]-hit.y<.066:raise ValueError('Paint does not sit on baked asphalt')
            paint_test.append(v[1]-hit.y)
    log=dict(road_mesh_sha256=sha256(dest.read_bytes()).hexdigest(), preserved_native_major=native_count,
             lengths_m={'arcen':SHOULDER[1]-SHOULDER[0],'cebreado':GORES[1]-GORES[0]},
             added_area_m2=dict(zip(('arcen','cebreado'),[round(v,3) for v in areas])),
             shoulder_extra_width_m=SHOULDER[-1],new_deck_triangles=len(extension),edge_marking_triangles=edge_tris,
             chevrons=stripes, prior_paint_triangles=[len(groups[3]),len(paint_front)], paint_samples=len(paint_test),terrain_clearance_mm=[round(1000*v,1) for v in (min(clear),max(clear))],
             seam_gap_mm=round(1000*max(seam),1),max_new_surface_grade_pct=round(100*max(max_cross),2),collisions=collisions)
    (output/'arcen-tests.json').write_text(json.dumps(log,indent=2)+'\n')
    return log


if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    for k in ('base','painted','output'):a.add_argument('--'+k,type=Path,required=True)
    p=a.parse_args();print(json.dumps(build(p.base,p.painted,p.output),indent=2))
