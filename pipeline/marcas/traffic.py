"""Local pilot for evidence-led road arrows and vertical signs.

Only render markings/meshes, never change the road graph or collision. Inputs
are game data and a dated OSM XML extract with original way and node tags.
"""
from __future__ import annotations
import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass
import json
from pathlib import Path
import xml.etree.ElementTree as ET

import numpy as np
import shapely as sh
from pyproj import Transformer
from shapely import Point, Polygon, LineString, box, union_all

from .parkings import WORLD, WHITE, Painter, RoadDeck, read, read_chunks, write_mark_group

ROAD = {'residential','living_street','unclassified','tertiary','secondary','primary',
        'tertiary_link','secondary_link','primary_link','service'}
RED, BACK, STEEL = (.76,.045,.054,1.), (.46,.49,.50,1.), (.31,.34,.35,1.)
UP = np.array([0.,1.,0.])


def norm(v):
    d=np.linalg.norm(v)
    return v/d if d>1.e-8 else np.zeros_like(v)


def flat(v):
    return v[[0,2]]


def xyz(xz,y):
    return np.array([xz[0],y,xz[1]],float)


def right(d):
    return np.array([-d[1],d[0]])


def xy_sample(p, s):
    q=np.r_[0., np.cumsum(np.linalg.norm(np.diff(p[:,[0,2]],axis=0),axis=1))]
    if not 0.<=s<=q[-1]: return None,None
    pt=np.array([np.interp(s,q,p[:,i]) for i in range(3)])
    d=norm(np.array([np.interp(min(s+.35,q[-1]),q,p[:,i])-np.interp(max(s-.35,0.),q,p[:,i]) for i in (0,2)]))
    return pt,d


def len2(p): return float(np.linalg.norm(np.diff(p[:,[0,2]],axis=0),axis=1).sum())


def valtags(el): return {e.get('k'):e.get('v') for e in el.findall('tag')}


def osm_evidence(paths):
    tr=Transformer.from_crs('EPSG:4326','EPSG:25830',always_xy=True)
    ways, nodes, attached = {},{},defaultdict(list)
    for path in paths:
        r=ET.parse(path).getroot()
        for el in r.findall('node'):
            tags=valtags(el); e,n=tr.transform(float(el.get('lon')),float(el.get('lat')))
            ident=el.get('id'); current=nodes.get(ident)
            ver=int(el.get('version',0));
            if current is None or ver>=current['version']:
                nodes[ident]={'tags':tags,'p':np.array([e-435192.,4812440.-n]),'version':ver}
        for el in r.findall('way'):
            tags=valtags(el)
            if tags.get('highway') not in ROAD: continue
            ident=el.get('id'); ver=int(el.get('version',0)); current=ways.get(ident)
            if current is None or ver>=current['version']:
                ways[ident]={'tags':tags,'nodes':[nd.get('ref') for nd in el.findall('nd')],'version':ver}
    for ident,w in ways.items():
        for i,nd in enumerate(w['nodes']):
            if nd in nodes and nodes[nd]['tags'].get('highway')=='give_way':
                attached[nd].append((ident,i))
    return ways,nodes,attached


@dataclass
class RoadEdge:
    chunk: str
    record: dict
    p: np.ndarray
    start: dict
    finish: dict

    @property
    def way(self): return str(self.record['osm_id'])
    @property
    def direction(self): return self.record['oneway']
    @property
    def width(self): return float(self.record['width_m'])
    @property
    def key(self): return self.record['id']


def face_clockwise(a,b,c,n,rgba):
    if np.dot(np.cross(b-a,c-a),n)>0: b,c=c,b
    return np.c_[np.array([a,b,c]),np.tile(n,(3,1)),np.tile(rgba,(3,1))]


def board_triangles(base, facing, kind):
    """Catalog silhouettes: R-101 red circle with white horizontal bar; R-1 inverted triangle."""
    eye=xyz(facing,0.); side=xyz(right(facing),0.); result=[]
    def emit(a,b,c,n,col): result.append(face_clockwise(a,b,c,n,col))
    def fan(poly, center, off, n, col):
        points=[center+side*x+UP*y+eye*off for x,y in poly]
        inside=np.mean(points,axis=0)
        for a,b in zip(points,points[1:]+points[:1]): emit(inside,a,b,n,col)
    def rect(center, width, height, off, color):
        fan([(-width/2,-height/2),(width/2,-height/2),(width/2,height/2),(-width/2,height/2)],center,off,eye,color)
    pole_h=2.40; pole_r=.035
    for a,b in zip(np.linspace(0,2*np.pi,9)[:-1],np.linspace(0,2*np.pi,9)[1:]):
        a0=base+xyz(np.array([np.cos(a),np.sin(a)])*pole_r,0.)
        b0=base+xyz(np.array([np.cos(b),np.sin(b)])*pole_r,0.)
        n=norm((a0+b0)/2-base); a1=a0+UP*pole_h; b1=b0+UP*pole_h
        emit(a0,b0,a1,n,STEEL); emit(b0,b1,a1,n,STEEL)
    center=base+UP*2.40+eye*.049
    if kind=='R-101':
        angle=np.linspace(0.,2*np.pi,32,endpoint=False)
        disk=list(zip(np.cos(angle)*.3,np.sin(angle)*.3))
        fan(disk,center,-.013,-eye,BACK)
        fan(disk,center,.013,eye,WHITE)
        fan([(x*.962,y*.962) for x,y in disk],center,.015,eye,RED)
        rect(center,.425,.103,.018,WHITE)
    else:
        tri=[(-.337,.195),(.337,.195),(0.,-.388)]
        fan(tri,center,-.013,-eye,BACK)
        fan(tri,center,.013,eye,RED)
        fan([(x*.70,y*.70) for x,y in tri],center,.016,eye,WHITE)
    return result


def edge_and_shapes(root, chunks):
    edges, centers, faces, lane_data = [],{},{},{}
    index=defaultdict(list)
    for ck in chunks:
        d=root/WORLD/'chunks'/ck; g=read(d/'road_graph.json'); x,z=g['chunk_center_world_xz']; c=np.array([x,0.,z]); centers[ck]=c
        groups=read_chunks(d/'roads_mesh.bin',b'GTAR')
        for f in groups: f[:,:,:3]+=c
        faces[ck]=groups
        lane_data[ck]=read(d/'lane_graph.json')
        nodes={n['id']:n for n in g['nodes']}
        for e in g['edges']:
            if (e.get('structure')!='ground' or e.get('highway') not in ROAD or e.get('is_shared_pedestrian')
                    or e.get('length_m',0)<.5): continue
            p=np.asarray(e['spline_points_local'])+c
            edge=RoadEdge(ck,e,p,nodes[e['from_node']],nodes[e['to_node']]); edges.append(edge)
            for pos,is_start in ((p[0],True),(p[-1],False)):
                index[tuple(np.round(flat(pos),2))].append((edge,is_start))
    return edges,centers,faces,lane_data,index


def agrees_oneway(edge, ways):
    props=ways.get(edge.way,{}).get('tags',{})
    return (props.get('oneway')=={'forward':'yes','reverse':'-1'}.get(edge.direction,'impossible')
            and not any(props.get(k) not in (None,'','no') for k in ('oneway:conditional','oneway:motor_vehicle','oneway:vehicle'))
            and props.get('oneway:bicycle') not in ('no','-1')
            and props.get('access') not in ('private','no') and props.get('motor_vehicle') not in ('private','no'))


def sidewalk_spot(p, travel, width, side, asphalt, walk, border, used, buildings=None, entries=()):
    n=right(travel)*(1 if side=='right' else -1)
    for off in (1.04,.84,.64,.44,.28,1.28,1.48):
        xz=flat(p)+n*(width/2+off)
        pt=Point(*xz)
        if not border.covers(pt) or asphalt.distance(pt)<.30 or any(pt.distance(q)<1.4 for q in used): continue
        if buildings is not None and not buildings.is_empty and buildings.distance(pt)<.48: continue
        if any(pt.distance(entry)<.95 for entry in entries): continue
        h=walk.at(xz,p[1],max_distance=.04,max_height_delta=.5)
        if h is None: continue
        # 0.08 m on all sides of the pole must be supported by actual sidewalk.
        if any(walk.at(xz+d *.08,p[1],max_distance=.03,max_height_delta=.55) is None
               for d in (n,-n,travel,-travel)):
            continue
        return xyz(xz,h.y)
    return None


def sidewalk_obstacles(root, chunk, center):
    p=root/WORLD/'chunks'/chunk/'buildings_and_pois.json'
    if not p.exists(): return Polygon(),[]
    footprints, doors=[],[]
    for b in read(p).get('buildings',[]):
        for part in b.get('parts',[]):
            ring=part.get('outer_ring_local',[])
            if len(ring)<3 or part.get('is_ground_or_courtyard'):continue
            poly=Polygon(np.asarray(ring)+flat(center))
            if poly.is_valid and poly.area>.1: footprints.append(poly)
        door=b.get('shop_access',{}).get('door_pos_local')
        if door is not None:doors.append(Point(*flat(np.asarray(door)+center)))
    return union_all(footprints,grid_size=.01),doors


def exact_turn_tags(props,direction,oneway):
    key='turn:lanes:'+direction
    if key not in props and oneway != 'bidirectional': key='turn:lanes'
    out=[tuple(x.split(';')) for x in props.get(key,'').split('|')]
    allowed={'left','right','through'}
    return out if any(set(x)&allowed for x in out) else None


def osm_dir_at(way, nodes, p):
    """Original OSM node order near the generated game path, not a name match."""
    refs=way['nodes']
    pt=Point(*p)
    best=None
    for a,b in zip(refs,refs[1:]):
        if a not in nodes or b not in nodes:continue
        a,b=nodes[a]['p'],nodes[b]['p']; d=norm(b-a)
        if not np.any(d):continue
        dist=LineString([a,b]).distance(pt)
        if dist<3. and (best is None or dist<best[0]):best=(dist,d)
    return best[1] if best else None


def arrow_shape(styles):
    shapes=[]
    if 'through' in styles:
        shapes.append(Polygon([(-1.9,-.105),(1.16,-.105),(1.16,-.40),(2.,0.),(1.16,.40),
                               (1.16,.105),(-1.9,.105)]))
    if 'left' in styles or 'right' in styles:
        def hooked(k):
            stem=LineString([(-1.9,0.),(-.30,0.),(.11,.04*k),(.44,.20*k),(.57,.42*k),(.57,.67*k)])
            arrow=Polygon([(.17,.66*k),(.97,.66*k),(.57,1.20*k)])
            return union_all([stem.buffer(.106,cap_style='flat',join_style='round'),arrow])
        shapes.extend(hooked(k) for key,k in (('left',-1.),('right',1.)) if key in styles)
    return union_all(shapes)


def filled_arrow(paint, c, d, turns, lane_width):
    poly=arrow_shape(turns)
    lo,lat0,hi,lat1=poly.bounds
    if max(-lat0,lat1)>lane_width/2.-.14:return False
    # Subdivide into short triangles to follow road elevation and avoid float.
    side=right(d); stamp=[]
    for u in np.arange(lo,hi,.35):
        piece=poly.intersection(box(u,lat0-1.,u+.35,lat1+1.))
        for item in ([piece] if piece.geom_type=='Polygon' else getattr(piece,'geoms',[])):
            if item.geom_type!='Polygon' or item.is_empty:continue
            for tri in sh.constrained_delaunay_triangles(item).geoms:
                points=[]
                for u0,v0 in list(tri.exterior.coords)[:3]:
                    xz=flat(c)+d*u0+side*v0
                    h=paint.y(xz,c[1]);
                    if h is None:return False
                    points.append(xyz(xz,h))
                stamp.append(face_clockwise(*points,UP,WHITE))
    paint.marks.extend(stamp)
    return bool(stamp)


def build(root, output, chunks, sources, mode=('arrows','r1','r101')):
    ways,nodes,attached=osm_evidence(sources)
    edges,centers,faces,lanes,index=edge_and_shapes(root,chunks)
    owners={}; report=[]; skips=Counter(); uses=[]
    for ck,c in centers.items():
        region=box(*(np.r_[flat(c)-250,flat(c)+250])); bounds=box(*(np.r_[flat(c)-245,flat(c)+245]))
        groups=faces[ck]; asphalt=RoadDeck(groups[:2],region); walk=RoadDeck((groups[2],),region)
        pavement=union_all(asphalt.polys,grid_size=.002)
        obstacles,doors=sidewalk_obstacles(root,ck,c)
        paint=Painter(asphalt); rendered=[]; local=[e for e in edges if e.chunk==ck]
        painted_base=union_all([Polygon(x[:,[0,2]]) for x in groups[3] if Polygon(x[:,[0,2]]).area>.0001],grid_size=.003)
        hits=set()
        def sign(e,p,d,kind,side,ident,proof):
            if not bounds.covers(Point(*flat(p))): return False
            hit=sidewalk_spot(p,d,e.width,side,pavement,walk,bounds,uses,obstacles,doors)
            if hit is None: return False
            uses.append(Point(*flat(hit)))
            rendered.extend(board_triangles(hit,-d,kind)); report.append({'type':kind,'edge':e.key,
                'way':e.way,'source':ident,'proof':proof,'position':hit.round(3).tolist(),'facing':(-d).round(4).tolist()}); return True
        if 'r101' in mode:
            for e in local:
                if (e.direction not in ('forward','reverse') or e.record['is_roundabout'] or e.record['highway']=='service'
                        or not agrees_oneway(e,ways)): continue
                q=e.p[::-1] if e.direction=='forward' else e.p
                node=e.finish if e.direction=='forward' else e.start
                if node.get('is_chunk_border') or not node.get('is_intersection') or len2(q)<7.: continue
                p_dir,d_dir=xy_sample(q,min(6.,len2(q)*.5))
                source_dir=osm_dir_at(ways[e.way],nodes,flat(p_dir))
                if source_dir is None or source_dir@d_dir * (-1. if e.direction=='forward' else 1.)<.78:
                    skips['r101_osm_geometry_mismatch']+=1; continue
                used=tuple(np.round(flat(q[0]),2)); joins=index[used]
                others=[(ee,start) for ee,start in joins if ee.way!=e.way and not ee.record['is_roundabout'] and
                        (ee.direction=='bidirectional' or (ee.direction=='forward' and not start) or (ee.direction=='reverse' and start))]
                if not others or (used,e.way) in hits: continue
                for dist in (2.8,3.8,4.8,5.8,6.8):
                    p,d=xy_sample(q,dist)
                    if sign(e,p,d,'R-101','right',e.way,'sentido explícito OSM y final no admisible del grafo del juego'):
                        hits.add((used,e.way)); break
                else: skips['r101_no_sidewalk']+=1
        if 'r1' in mode:
            for ident, parent_refs in attached.items():
                no=nodes[ident]; tags=no['tags']; xy=no['p']; direct=tags.get('direction'); side=tags.get('side')
                if not bounds.covers(Point(*xy)) or direct not in ('forward','backward') or side not in ('right','left'): continue
                if tags.get('traffic_sign','').replace('-','').upper()!='ES:R1' or len(parent_refs)!=1: continue
                way,k=parent_refs[0]; nids=ways[way]['nodes']
                if k<=0 or k>=len(nids)-1 or nids[k-1] not in nodes or nids[k+1] not in nodes: continue
                d0=norm(nodes[nids[k+1]]['p']-nodes[nids[k-1]]['p'])*(1 if direct=='forward' else -1)
                candidates=[]
                for e in local:
                    if e.way!=way or len2(e.p)<.5:continue
                    le=LineString(e.p[:,[0,2]]); near=le.distance(Point(*xy))
                    if near>1.7: continue
                    p,d=xy_sample(e.p,le.project(Point(*xy)))
                    align=float(d@d0)
                    if abs(align)<.70 or (align<0 and e.direction=='forward') or (align>0 and e.direction=='reverse'): continue
                    candidates.append((near,e.key,e,p,d if align>0 else -d))
                if not candidates: skips['r1_no_correspondence']+=1; continue
                _,_,e,p,d=min(candidates,key=lambda x:x[:2])
                if not sign(e,p,d,'R-1',side,ident,'nodo OSM R1, sentido/lado explícitos y coincidencia con el tramo del juego'):
                    skips['r1_no_sidewalk']+=1
        if 'arrows' in mode:
            ids=defaultdict(list); by_id={ln['lane_id']:ln for ln in lanes[ck]['lanes']}
            connectors=defaultdict(list); by_edge={e.record['global_edge_id']:e for e in local}
            for ln in lanes[ck]['lanes']: ids[ln['edge_id'],ln['direction']].append(ln)
            for co in lanes[ck]['connectors']:
                connectors[co['from_lane_id']].append(co)
            for (e_id,direction), group in ids.items():
                e=by_edge.get(e_id)
                if e is None or e.record['is_roundabout']: continue
                tag=exact_turn_tags(ways.get(e.way,{}).get('tags',{}),direction,e.direction)
                if tag is None: continue
                group.sort(key=lambda ln: ln['lane_index'],reverse=direction=='backward')
                if len(group)!=len(tag): skips['arrow_lane_count']+=1; continue
                for ln,turns in zip(group,tag):
                    if any(t not in ('left','right','through') for t in turns): continue
                    cs=connectors[ln['lane_id']]; usable={co['turn_type'] for co in cs if co['to_lane_id'] in by_id}
                    usable |= {'through'} if 'straight' in usable else set()
                    if not set(turns)<=usable: skips['arrow_turn_mismatch']+=1; continue
                    if not any(str(by_id[co['to_lane_id']]['osm_id'])!=e.way and co['junction_degree']>=3
                               for co in cs if co['to_lane_id'] in by_id): continue
                    lp=np.asarray(ln['points_local'])+c; L=len2(lp)
                    if L<12.: continue
                    p,d=xy_sample(lp,L-7.5)
                    if ln['width_m']<2.55 or not bounds.covers(Point(*flat(p))): continue
                    source_dir=osm_dir_at(ways[e.way],nodes,flat(p))
                    if source_dir is None or source_dir @ d * (1. if direction=='forward' else -1.)<.78:
                        skips['arrow_osm_geometry_mismatch']+=1; continue
                    pt=Point(*flat(p)); guard=pt.buffer(2.30)
                    if painted_base.intersection(guard).area>.23: skips['arrow_existing_mark']+=1; continue
                    if not filled_arrow(paint,p,d,turns,float(ln['width_m'])):
                        skips['arrow_missing_asphalt_or_width']+=1;continue
                    report.append({'type':'arrow','edge':e.key,'way':e.way,'lane':ln['lane_id'],
                                   'turns':turns,'position':p.round(3).tolist(),'facing':d.round(4).tolist(),'proof':'turn:lanes OSM, carril y enlace del juego'})
        row=np.asarray(rendered+paint.marks).reshape(-1,3,10)
        if len(row):
            rel=WORLD/'chunks'/ck/'roads_mesh.bin'
            write_mark_group(root/rel,output/rel,np.concatenate([groups[3],row]),c)
            owners[ck]=int(len(row))
    output.mkdir(parents=True,exist_ok=True)
    (output/'traffic-review.json').write_text(json.dumps({'generated':report,'triangles_by_chunk':owners,'skips':dict(skips)},ensure_ascii=False,indent=2)+'\n')
    print('PLACED',dict(Counter(e['type'] for e in report)),'SKIPS',dict(skips),'CHUNKS',owners)
    return report


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--base',type=Path,required=True);p.add_argument('--root',type=Path,required=True)
    p.add_argument('--chunk',action='append',required=True);p.add_argument('--osm',type=Path,action='append',required=True)
    p.add_argument('--mode',nargs='+',choices=('arrows','r1','r101'),default=('arrows','r1','r101'))
    args=p.parse_args()
    if args.base.resolve()==args.root.resolve(): p.error('use a separate test root')
    build(args.base,args.root,args.chunk,args.osm,args.mode)


if __name__=='__main__': main()
