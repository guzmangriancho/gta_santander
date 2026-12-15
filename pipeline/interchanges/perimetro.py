"""Conservative island motorway audit and append-only preview patches."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import csv
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
import struct

import numpy as np
from shapely import LineString, Point, Polygon, STRtree, box, union_all
from shapely.geometry import shape
from shapely.prepared import prep

from .acabado import PAINT_RISE, WHITE, quad, runs
from .arcen import mesh_parts, road_frame
from .build import Axis
from .guiado import UP
from ..marcas.parkings import WORLD, RoadDeck, read, read_chunks

REFS={'A-67','S-10','S-20','S-30'}
RESERVED={'c_16_09','c_17_09','c_17_10','c_19_10','c_19_11','c_20_11','c_22_12','c_23_12'}
COLORS={'A-67':'#176b5b','S-10':'#705137','S-20':'#39568a','S-30':'#845d79'}


def border_strip(ref,side,p,n,deck,old,risk):
    # The use of the old deck here never implies that more surface is needed.
    # The line follows a baked two-lane width, or this station is refused.
    half=ref['width_m']*.5; n=n*side; q=p+(half-.26)*n
    edge=p+(half+.22)*n
    whisk=np.stack([q-.073*n,q+.073*n],axis=1)
    gt=deck.tree.query([Point(*v) for v in whisk[:,0][:,[0,2]]],predicate='dwithin',distance=.022)
    possible=set(gt[0].tolist()); valid=[]; why=[]; positions=[]
    for k,(a,b) in enumerate(whisk):
        m=q[k];w=edge[k]; pos=Point(*m[[0,2]])
        if risk.intersects(pos): w0='near_junction_or_structure'
        elif k not in possible:w0='no_reliable_deck_at_edge'
        elif deck.at(w[[0,2]],m[1],.012,.62) is not None:w0='continues_into_adjoining_pavement'
        else:
            occ=old[0].query(pos,predicate='dwithin',distance=.19)
            if any(abs(old[1][i]-m[1])<.68 for i in occ): w0='prior_paint'
            else:
                ha=deck.at(a[[0,2]],a[1],.018,.78); hb=deck.at(b[[0,2]],b[1],.018,.78)
                if ha is None or hb is None or abs(ha.y-hb.y)>.054:w0='no_reliable_deck_at_edge'
                else:
                    w0='ok';a=a.copy();b=b.copy();a[1]=ha.y+PAINT_RISE;b[1]=hb.y+PAINT_RISE
        valid.append(w0=='ok');why.append(w0);positions.append([a,b] if w0=='ok' else None)
    accepted=[]; spans=[]; counts=Counter();
    for k in range(len(valid)-1):
        a,b=positions[k:k+2]
        key=why[k] if not valid[k] else why[k+1]
        if valid[k] and valid[k+1]:
            key='ok'; pr=Polygon(np.array([a[0],a[1],b[1],b[0]])[:,[0,2]])
            if not pr.is_valid or risk.intersects(pr):key='near_junction_or_structure'
            else:
                for v in [(a[0]+b[0])/2,(a[1]+b[1])/2,(a[0]+b[1])/2]:
                    hz=deck.at(v[[0,2]],v[1]-PAINT_RISE,.017,.10)
                    if hz is None or not .006<v[1]-hz.y<.061:key='no_reliable_deck_at_edge';break
        counts[key]+=1; accepted.append(key=='ok')
    faces=[]
    for i,j in runs(accepted):
        dist=np.sum(np.linalg.norm(np.diff(q[i:j+1,:],axis=0),axis=1))
        if dist<7.:counts['fragment_below_7m']+=j-i;continue
        start=len(faces)
        for k in range(i,j):
            a,b=positions[k:k+2];quad(faces,a[0],a[1],b[1],b[0],UP,WHITE)
        if len(faces)>start:
            spans.append(dict(m=round(float(dist),3),xz=q[i:j+1,[0,2]].round(3).tolist()))
    return faces, spans, counts


def group_bytes(src,arr,c):
    raw=src.read_bytes(); main,minor,ped,detail=mesh_parts(raw); v,i=struct.unpack_from('<II',detail)
    val=np.asarray(arr,float).reshape(-1,10).copy(); val[:,:3]-=c
    rr,ix=np.unique(val.round(6),axis=0,return_inverse=True)
    group=bytearray(struct.pack('<II',v+len(rr),i+len(ix))); offset=8
    for l,h in ((0,3),(3,6),(6,10)):
        size=(h-l)*v*4;group+=detail[offset:offset+size];offset+=size
        group+=np.asarray(rr[:,l:h],'<f4').tobytes()
    group+=detail[offset:];group+=np.asarray(ix+v,'<u4').tobytes()
    return raw[:12]+main+minor+ped+group


def output_path(root,ck):
    dst=root/WORLD/'chunks'/ck/'roads_mesh.bin'
    if not dst.resolve().is_relative_to(root.resolve()): raise ValueError('Destination escapes preview')
    return dst


@lru_cache(maxsize=10)
def get(base,ck):
    d=base/WORLD/'chunks'/ck;j=read(d/'road_graph.json');x,z=j['chunk_center_world_xz'];c=np.array([x,0.,z]);
    return d,j,c


@lru_cache(maxsize=5)
def mesh(base,ck):
    d,j,c=get(base,ck);g=read_chunks(d/'roads_mesh.bin',b'GTAR');
    for a in g:a[:,:,:3]+=c
    return g


def one(args):
    base,out,ck,entries=args; d,j,c=get(base,ck); x,_,z=c
    region=box(x-251.2,z-251.2,x+251.2,z+251.2); inside=box(x-249.99,z-249.99,x+249.99,z+249.99)
    # Use same-level support but keep a small unpainted gap at tile seams.
    # In another pass, resolve the actual cross-tile ribbon before stitching.
    local=mesh(base,ck); deck=RoadDeck(local[:2],region)
    native_marks=[]
    for f in local[3]:
        if f[:,4].min()<.67 or f[:,6:9].min()<.65:continue
        p=Polygon(f[:,[0,2]])
        if p.is_valid and p.area>1e-7:native_marks.append((p,f[:,1].mean()))
    old=(STRtree([p for p,y in native_marks]),[y for p,y in native_marks])
    ix,iz=map(int,ck.split('_')[1:]); avoid=[]
    for a in range(ix-1,ix+2):
        for b in range(iz-1,iz+2):
            k=f'c_{a:02d}_{b:02d}'; path=base/WORLD/'chunks'/k/'road_graph.json'
            if not path.is_file():continue
            _,g,cc=get(base,k)
            for n in g['nodes']:
                if n['degree']>=3 and not n['is_chunk_border']:
                    v=np.asarray(n['pos_local'])+cc; p=Point(*v[[0,2]])
                    if region.distance(p)<33:avoid.append(p.buffer(28.))
            for e in g['edges']:
                if e['highway']=='motorway_link' or (e['highway']=='motorway' and e['structure']!='ground'):
                    v=np.asarray(e['spline_points_local'])+cc; li=LineString(v[:,[0,2]]);
                    if region.distance(li)<24:avoid.append(li.buffer(max(e['width_m']/2+6.,10.)))
    risk=prep(union_all(avoid))
    patch=[];geo=[]; log=[]
    for info,e in entries:
        q=Axis(np.asarray(e['spline_points_local'])+c); q0=np.linspace(4.3,q.length-4.3,max(2,int((q.length-8.6)/.68)+1));
        p,n=road_frame(q,q0); e_places=[]; detail=Counter()
        for side in (-1,1):
            f,g,counts=border_strip(e,side,p,n,deck,old,risk)
            kept=[(h,Polygon(h[:,[0,2]])) for h in f];
            if any(not inside.covers(P) for h,P in kept):
                # All vertices lie within the chunk. This fallback refuses the
                # entire border streak if the source axis overshoots the tile.
                detail['edge_at_tile_boundary']+=len(kept);continue
            patch.extend(h for h,P in kept);detail.update(counts);e_places.extend(g)
            geo.extend(dict(record=info['id'],ref=info['ref'],side=side,**a) for a in g)
        info.update(status='preview_applied' if e_places else 'no_safe_strip',paint_m=round(sum(a['m'] for a in e_places),3),decisions=dict(detail));log.append(info)
    if not patch:return log,[],None
    arr=np.asarray(patch); src=d/'roads_mesh.bin'; payload=group_bytes(src,arr,c); source=src.read_bytes()
    assert mesh_parts(source)[:3]==mesh_parts(payload)[:3]
    dst=output_path(out/'preview',ck);dst.parent.mkdir(parents=True,exist_ok=True); dst.write_bytes(payload)
    original=read_chunks(src,b'GTAR');final=read_chunks(dst,b'GTAR');assert np.array_equal(original[3],final[3][:len(original[3])]);
    recovered=final[3][len(original[3]):];recovered[:,:,:3]+=c
    heights=[]
    for f in recovered:
        q=f[:,:3]; ss=[*q,*((q+np.roll(q,1,axis=0))*.5),q.mean(0)]
        for v in ss:
            h=deck.at(v[[0,2]],v[1]-PAINT_RISE,.018,.12)
            if h is None or not .001<v[1]-h.y<.070:raise ValueError(f'{ck}: paint probe failed {v.tolist()}')
            heights.append(v[1]-h.y)
    folder=out/'patches';folder.mkdir(parents=True,exist_ok=True); np.savez_compressed(folder/f'{ck}.npz',faces=arr,center=c)
    return log,geo,dict(chunk=ck,base=sha256(source).hexdigest(),preview=sha256(payload).hexdigest(),triangles=len(arr),paint_probes=len(heights),clearance_mm=[round(1000*h,2) for h in (min(heights),max(heights))])


def decision(e,ck,line,island):
    if not island.covers(line):return 'outside_main_island'
    if ck in RESERVED:return 'protected_pilot_or_tunnel'
    if e['structure']!='ground':return 'bridge_or_tunnel'
    if e['highway']=='motorway_link':return 'link_review'
    if e['ref'] not in REFS or e['lanes']!=2 or e['oneway']!='forward' or not 7.3<=e['width_m']<=8.0:return 'variable_lane_geometry'
    if e['length_m']<35.:return 'too_short_for_conservative_pass'
    return 'candidate'


def write_json(f,x):f.write_text(json.dumps(x,ensure_ascii=False,separators=(',',':'))+'\n')


def scan(base,out,blueprint,workers):
    if out.resolve().is_relative_to(base.resolve()):raise ValueError('Output must be outside base')
    out.mkdir(parents=True,exist_ok=True)
    bl=read(blueprint); poly=prep(shape(bl['island']['outline'])); origin=np.asarray(bl['coordinate_reference_system']['source_origin_e_n_m'])
    candidates=[]; rest=[]; all_geom=[]
    for f in sorted((base/WORLD/'chunks').glob('*/road_graph.json')):
        ck=f.parent.name; _,j,c=get(base,ck); entries=[]
        for e in j['edges']:
            if e['highway'] not in ('motorway','motorway_link'):continue
            xz=(np.asarray(e['spline_points_local'])+c)[:,[0,2]]; line=LineString(xz*[1,-1]+origin); b=decision(e,ck,line,poly)
            rec=dict(id=e['id'],ref=e['ref'],osm_id=e['osm_id'],chunk=ck,length_m=e['length_m'],condition=e['structure'],status=b,paint_m=0.)
            if b=='candidate':entries.append((rec,e))
            else:rest.append(rec)
            all_geom.append(dict(id=e['id'],ref=e['ref'],xz=xz.round(3).tolist()))
        if entries:candidates.append((base,out,ck,entries))
    manifest=[]; accepted=[]
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for log,lines,m in pool.map(one,candidates):
            rest.extend(log);accepted.extend(lines)
            if m:manifest.append(m)
    rest.sort(key=lambda x:x['id']); write_json(out/'inventory.json',rest);write_json(out/'roads-xz.json',all_geom);write_json(out/'preview-xz.json',accepted);write_json(out/'manifest.json',manifest)
    with (out/'inventory.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=['ref','chunk','id','osm_id','length_m','condition','status','paint_m','decisions'],extrasaction='ignore');w.writeheader();w.writerows(rest)
    return {'pieces':len(rest),'status':Counter(v['status'] for v in rest),'tiles':len(manifest),'edge_m':round(sum(v['paint_m'] for v in rest),2),'samples':sum(q['paint_probes'] for q in manifest)}


def apply(base,patch,out):
    if out.resolve().is_relative_to(base.resolve()) or out.resolve().is_relative_to(patch.resolve()):raise ValueError('Output must be a separate directory')
    manifest=read(patch/'manifest.json'); done=[]
    for m in manifest:
        ck=m['chunk']; a=output_path(base,ck); tgt=output_path(out,ck)
        if sha256(a.read_bytes()).hexdigest()!=m['base']:raise ValueError(f'{ck} base does not match; nothing written')
        with np.load(patch/'patches'/f'{ck}.npz') as npz:
            new=group_bytes(a,npz['faces'],npz['center'])
        if sha256(new).hexdigest()!=m['preview']:raise ValueError(f'{ck} preview hash does not match; nothing written')
        done.append((tgt,new))
    for tgt,new in done:tgt.parent.mkdir(parents=True,exist_ok=True);tgt.write_bytes(new)
    return {'verified_chunks':len(done)}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--base',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--blueprint',type=Path,default=Path('datos_reales/island_blueprint.json'));p.add_argument('--workers',default=3,type=int);p.add_argument('--apply',type=Path)
    a=p.parse_args(); print(json.dumps(apply(a.base,a.apply,a.output) if a.apply else scan(a.base,a.output,a.blueprint,a.workers),ensure_ascii=False))
