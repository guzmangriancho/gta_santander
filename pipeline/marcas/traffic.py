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
from shapely.affinity import affine_transform, scale, translate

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
            if nd in nodes and nodes[nd]['tags'].get('highway') in ('give_way','stop'):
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


def glyphs(word):
    # Stroke-font segments in an upright unit square, reader left to right.
    glyph={
        'S':[(.91,.94),(.22,.94),(.09,.81),(.09,.63),(.24,.50),(.75,.50),(.90,.37),(.90,.19),(.76,.06),(.09,.06)],
        'T':[(.04,.94),(.96,.94),None,(.50,.94),(.50,.06)],
        'O':[(.21,.06),(.09,.18),(.09,.82),(.21,.94),(.79,.94),(.91,.82),(.91,.18),(.79,.06),(.21,.06)],
        'P':[(.09,.06),(.09,.94),(.78,.94),(.90,.82),(.90,.62),(.78,.50),(.09,.50)],
        'B':[(.09,.06),(.09,.94),(.74,.94),(.88,.81),(.88,.66),(.74,.52),(.09,.52),None,
             (.74,.52),(.91,.41),(.91,.20),(.74,.06),(.09,.06)],
        'L':[(.09,.94),(.09,.06),(.91,.06)],
        'A':[(.04,.06),(.50,.94),(.96,.06),None,(.22,.40),(.78,.40)],
        'X':[(.10,.94),(.90,.06),None,(.90,.94),(.10,.06)],
        'I':[(.50,.94),(.50,.06)],
        'M':[(.06,.06),(.06,.94),(.50,.45),(.94,.94),(.94,.06)],
        'U':[(.09,.94),(.09,.19),(.22,.06),(.78,.06),(.91,.19),(.91,.94)],
    }
    strokes=[]
    for i,ch in enumerate(word):
        path=glyph[ch]; a=0
        for b,p in enumerate(path+[None]):
            if p is None:
                strokes.append(LineString([(x+i*1.19,y) for x,y in path[a:b]]).buffer(.08,cap_style='flat',join_style='bevel'))
                a=b+1
    return union_all(strokes)


def board_triangles(base, facing, kind):
    """Red barred circle, inverted triangle or red octagonal STOP."""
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
    elif kind=='R-2':
        alpha=np.arange(8)*np.pi/4+np.pi/8
        octagon=[(.365*np.cos(a),.365*np.sin(a)) for a in alpha]
        fan(octagon,center,-.013,-eye,BACK)
        fan(octagon,center,.013,eye,WHITE)
        fan([(x*.93,y*.93) for x,y in octagon],center,.015,eye,RED)
        for panel in sh.constrained_delaunay_triangles(glyphs('STOP')).geoms:
            points=[center-side*(x-2.285)*.107+UP*(y-.50)*.155+eye*.019
                    for x,y in list(panel.exterior.coords)[:3]]
            emit(*points,eye,WHITE)
    elif kind=='R-1':
        tri=[(-.337,.195),(.337,.195),(0.,-.388)]
        fan(tri,center,-.013,-eye,BACK)
        fan(tri,center,.013,eye,RED)
        fan([(x*.70,y*.70) for x,y in tri],center,.016,eye,WHITE)
    else: raise ValueError(kind)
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
    return drape_template(paint,c,d,arrow_shape(turns),lane_width)


def drape_template(paint, c, d, poly, lane_width):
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


def priority_evidence(tags):
    direction,side=tags.get('direction'),tags.get('side')
    kind={'give_way':'R-1','stop':'R-2'}.get(tags.get('highway'))
    if kind is None or direction not in ('forward','backward') or side not in ('left','right'):
        return None
    if tags.get('traffic_sign','').replace('-','').upper()!='ES:'+kind.replace('-',''):
        return None
    # OSM side is relative to way order. sidewalk_spot uses driving direction.
    travel_side=side if direction=='forward' else {'left':'right','right':'left'}[side]
    return kind,direction,travel_side


def world_from_pnoa(bbox, size, pixel):
    e0,n0,e1,n1=map(float,bbox); w,h=map(float,size); u,v=map(float,pixel)
    if not (0<=u<=w and 0<=v<=h and e0<e1 and n0<n1): raise ValueError('bad evidence georeference')
    return np.array([e0+(e1-e0)*u/w-435192.,4812440.-n1+(n1-n0)*v/h])


def road_word(word, length, width):
    poly=glyphs(word); x0,y0,x1,y1=poly.bounds
    v=width/(x1-x0); u=length/(y1-y0)
    return affine_transform(poly,[0.,u,v,0.,-u*(y0+y1)/2,-v*(x0+x1)/2])


def ground_shape(kind):
    # First coordinate is forward. For ceda, the point faces the driver.
    if kind=='M-6.5':
        a=Polygon([(-1.56,0.),(1.56,-.66),(1.56,.66)])
        return a.difference(a.buffer(-.125,join_style='mitre'))
    if kind=='M-6.3': return road_word('STOP',1.46,2.13)
    if kind=='BUS-PSV':
        return union_all([translate(road_word(w,1.66,2.05),xoff=p)
                          for w,p in zip(('SOLO','BUS','TAXI','MOTO'),(3.75,1.25,-1.25,-3.75))])
    raise ValueError(kind)


def is_rightmost(lane, group, center, p, direction):
    xy=flat(p); pt=Point(*xy); side=right(direction)
    for other in group:
        if other['lane_id']==lane['lane_id']:continue
        segment=LineString((np.asarray(other['points_local'])+center)[:,[0,2]])
        neighbor=np.array(segment.interpolate(segment.project(pt)).coords[0])
        if (neighbor-xy)@side>.30:return False
    return True


def ground_placements(spec, c, local, lane_data, ways, nodes, bounds, pavement, occupied, paint, skips):
    if not spec: return []
    ew={e.record['global_edge_id']:e for e in local}
    all_ln=defaultdict(list)
    for l in lane_data['lanes']: all_ln[l['edge_id']].append(l)
    hits=[]
    for rec in spec['marks']:
        source=spec['orthos'][rec['image']]; ident=rec['id']; kind=rec['type']
        xy=world_from_pnoa(source['bbox'],source['size'],rec['pixel']); pt=Point(*xy)
        if not bounds.covers(pt): continue
        way=str(rec['way']); w=ways.get(way,{}); tags=w.get('tags',{}); direct=rec['direction']
        if kind=='BUS-PSV':
            if tags.get('busway')!='right_lane' or tags.get('oneway')!='yes' or direct!='forward':
                skips['ground_missing_explicit_busway']+=1; continue
        else:
            target='R-2' if kind=='M-6.3' else 'R-1'; sid=str(rec['sign_node']); no=nodes.get(sid,{})
            match=priority_evidence(no.get('tags',{}))
            if not match or match[:2]!=(target,direct) or sid not in w.get('nodes',[]) or np.linalg.norm(no['p']-xy)>9.:
                skips['ground_missing_priority_match']+=1; continue
        poly=ground_shape(kind); a,_,b,_=poly.bounds; nmax=rec.get('max_shift_m',.7); choices=[]
        for eid,g in all_ln.items():
            e=ew.get(eid)
            if e is None or e.way!=way or e.record['is_roundabout']:continue
            if kind=='BUS-PSV' and (not agrees_oneway(e,ways) or not tags.get('lanes','').isdigit()
                or len(g)!=int(tags['lanes']) or any(ln['direction']!=direct for ln in g)):continue
            for l in g:
                if l['direction']!=direct:continue
                lp=np.asarray(l['points_local'])+c; le=LineString(lp[:,[0,2]]); L=le.length
                ss=le.project(pt); m=.35; low,high=-a+m,L-b-m
                if high<low:continue
                s=float(np.clip(ss,low,high)); p,d=xy_sample(lp,s); shift=abs(s-ss)
                if shift>nmax or le.distance(pt)>1.6:continue
                centerline=LineString(e.p[:,[0,2]])
                reference=sh.line_interpolate_point(centerline,centerline.project(Point(*flat(p))))
                direction=osm_dir_at(w,nodes,np.array(reference.coords[0])); mult=1 if direct=='forward' else -1
                if direction is None or direction@d*mult<.78:continue
                if kind=='BUS-PSV' and not is_rightmost(l,g,c,p,d):continue
                choices.append((float(np.linalg.norm(xy-flat(p))),l['lane_id'],l,e,p,d))
        if not choices: skips['ground_no_compatible_lane']+=1; continue
        distance,_,l,e,p,d=min(choices,key=lambda a:a[:2]); side=right(d); x,z=flat(p)
        patch=affine_transform(poly,[d[0],side[0],d[1],side[1],x,z]); guard=patch.buffer(.10)
        if not bounds.covers(guard) or not pavement.buffer(.012).covers(guard):
            skips['ground_missing_asphalt']+=1; continue
        if occupied.intersection(guard).area>.011:
            skips['ground_preexisting_paint']+=1; continue
        if not drape_template(paint,p,d,poly,float(l['width_m'])):
            skips['ground_cannot_drape']+=1; continue
        occupied=union_all([occupied,patch]); hits.append({'type':kind,'site':ident,'edge':e.key,'way':way,'lane':l['lane_id'],
             'position':p.round(3).tolist(),'facing':d.round(4).tolist(),'offset_from_ortho_m':round(distance,2),
             'proof':source['url']})
    return hits


def painted_priority_evidence(tags):
    """A control proves priority; side is irrelevant to paint and no shape is inferred."""
    kind={'stop':('R2','M-6.3'),'give_way':('R1','M-6.5')}.get(tags.get('highway'))
    direction=tags.get('direction')
    if kind is None or direction not in ('forward','backward'): return None
    if tags.get('traffic_sign','').replace('-','').upper()!=f'ES:{kind[0]}': return None
    if any(k.endswith(':conditional') or k=='stop:all' and v=='yes' for k,v in tags.items()): return None
    return kind[1],direction


def paint_priority_approaches(c, local, lane_data, ways, nodes, attached, bounds, pavement, occupied, paint, already=()):
    """Procedural inference from a signed control and the native legal approach.

    Source must identify exactly one OSM way and travel direction. It need not be
    possible to render the vertical sign. A given roadside control alone cannot
    identify which of several lanes contains a painted symbol, so don't pick one.
    """
    report=[]; audit=[]
    by_way=defaultdict(list); edge_rows={e.record['global_edge_id']:e for e in local}
    by_id={ln['lane_id']:ln for ln in lane_data['lanes']}; grouped=defaultdict(list); cs=defaultdict(list)
    shapes={e.key:LineString(e.p[:,[0,2]]) for e in local}
    for e in local: by_way[e.way].append(e)
    for ln in lane_data['lanes']: grouped[ln['edge_id'],ln['direction']].append(ln)
    for conn in lane_data['connectors']: cs[conn['from_lane_id']].append(conn)
    candidates_by_lane=defaultdict(list)
    for sid, refs in sorted(attached.items()):
        no=nodes[sid]; xy=no['p']; pt=Point(*xy); tags=no['tags']
        if not bounds.covers(pt):continue
        evidence=painted_priority_evidence(tags); base={'source':sid,'control':tags['highway'],'source_world_xz':xy.round(3).tolist()}
        def result(status,**facts): audit.append({**base,'status':status,**facts})
        if not evidence:
            result('control_not_explicit_and_directed');continue
        if len(refs)!=1:
            result('osm_way_not_unique',osm_ways=sorted({w for w,i in refs}));continue
        kind,direct=evidence; way,k=refs[0]; w=ways[way]; nd=w['nodes']
        if (kind,sid) in already:
            result('existing_approved_control',way=way);continue
        way_tags=w['tags']
        if way_tags.get('highway')=='service' or any(way_tags.get(tag) in ('no','private','destination','permit','customers','delivery')
                                                   for tag in ('motor_vehicle','vehicle','access')):
            result('service_or_restricted_road_not_in_public_pilot',way=way);continue
        if any(tag in way_tags for tag in ('access:conditional','motor_vehicle:conditional','vehicle:conditional','oneway:conditional')):
            result('conditional_approach_not_resolved',way=way);continue
        if not 0<k<len(nd)-1 or nd[k-1] not in nodes or nd[k+1] not in nodes:
            result('osm_approach_incomplete',way=way);continue
        osm_dir=norm(nodes[nd[k+1]]['p']-nodes[nd[k-1]]['p'])*(1. if direct=='forward' else -1.)
        upstream=16.; approaches=[]; raw=[]; bad=[]; chunk_lanes=[]
        for e in by_way[way]:
            shape=shapes[e.key]; s0=shape.project(pt); L=shape.length; lateral=shape.distance(pt)
            if lateral>1.7 or L<1.:continue
            _,d=xy_sample(e.p,s0); alignment=float(d@osm_dir)
            if abs(alignment)<.78 or e.record.get('is_roundabout'):
                bad.append(e.key);continue
            head=e.finish if alignment>0. else e.start
            to_junction=(L-s0) if alignment>0. else s0
            if not head.get('is_intersection') or head.get('is_chunk_border') or to_junction>upstream:
                continue
            raw.append(e.key)
            native_dir='forward' if alignment>0. else 'backward'
            if native_dir!=direct: # generated direction labels and geometry must both agree
                bad.append(e.key);continue
            if (e.direction=='forward' and direct=='backward') or (e.direction=='reverse' and direct=='forward'):
                bad.append(e.key);continue
            g=grouped[e.record['global_edge_id'],native_dir]
            chunk_lanes.extend(ln['lane_id'] for ln in g)
            if len(g)>1:
                approaches.append((lateral,e,g,None));continue
            if len(g)!=1: continue
            ln=g[0]
            joins=[]
            for co in cs[ln['lane_id']]:
                target=by_id.get(co['to_lane_id']); other=edge_rows.get(target['edge_id']) if target is not None else None
                if (other is not None and other.way!=way and target['from_node_global']==ln['to_node_global'] and
                    co['junction_node_id']==ln['to_node_global'] and co['junction_degree']>=3 and
                    co['turn_type'] in ('straight','left','right')): joins.append(co)
            if joins: approaches.append((lateral,e,g,joins))
        if not approaches:
            result('no_legal_matching_approach',way=way,nearby_road_edges=raw,direction_mismatches=bad,
                   lane_candidates=chunk_lanes); continue
        if len(approaches)!=1:
            result('multiple_approaches',way=way,edges=[e.key for _,e,_,_ in approaches]);continue
        _,e,g,joins=approaches[0]
        if len(g)!=1:
            result('multiple_lanes_no_lane_level_evidence',way=way,edge=e.key,lanes=[l['lane_id'] for l in g]);continue
        ln=g[0]; lid=ln['lane_id']; key=(lid,ln['to_node_global'])
        candidates_by_lane[key].append((sid,base,xy,osm_dir,kind,direct,way,e,ln))
    for (lid,junction), same in sorted(candidates_by_lane.items()):
        if len(same)!=1:
            # Do not let node ID ordering select a priority when source controls conflict.
            ids=[s[0] for s in same]
            for _,base,_,_,_,_,way,e,_ in same:
                audit.append({**base,'status':'multiple_controls_same_lane_and_junction','way':way,'edge':e.key,
                              'lane':lid,'junction':junction,'conflicting_nodes':ids})
            continue
        sid,base,xy,osm_dir,kind,direct,way,e,ln=same[0]
        def result(status,**facts): audit.append({**base,'status':status,**facts})
        pt=Point(*xy); upstream=16.
        pts=np.asarray(ln['points_local'])+c; tile=LineString(pts[:,[0,2]]); L=tile.length; lane_width=float(ln['width_m'])
        half_clearance=lane_width/2-.15
        if half_clearance<=0.: result('insufficient_lane_width',way=way,edge=e.key,lane=lid);continue
        footprint=ground_shape(kind); a,v0,b,v1=footprint.bounds
        within=tile.buffer(half_clearance,cap_style='flat',join_style='round'); max_back=min(upstream,L+a-.30)
        clearance_dist=tile.project(pt); attempts=[]
        candidates=(1.40,1.70,2.0,2.4,2.8,3.3,3.8,4.4,5.0,5.6,6.2,6.8,7.4) if kind=='M-6.3' else (4.75,5.25,4.25,5.75,3.75,3.25,2.75,2.30,6.25,6.75,7.25,7.75,8.25)
        for back in candidates:
            if back<b+.30 or back>max_back or abs((L-back)-clearance_dist)>7.5:
                attempts.append('too_short_or_far_from_control');continue
            p,d=xy_sample(pts,L-back); x,z=flat(p); side=right(d)
            if d@osm_dir<.76 or min(v0,-v1)<-half_clearance:
                attempts.append('lane_direction_or_width');continue
            local_orient=[d[0],side[0],d[1],side[1],x,z]
            patch=affine_transform(footprint,local_orient); envelope=patch.convex_hull.buffer(.07)
            if not within.buffer(.008).covers(envelope) or not bounds.covers(envelope) or not pavement.buffer(.008).covers(envelope):
                attempts.append('not_wholly_on_lane_asphalt');continue
            # Use the whole footprint, including between strokes. A thin point
            # can otherwise land between zebra stripes without intersecting one.
            if occupied.intersects(patch.convex_hull.buffer(.30)):
                attempts.append('existing_mark_clearance');continue
            if not drape_template(paint,p,d,footprint,lane_width):
                attempts.append('cannot_drape');continue
            occupied=union_all([occupied,patch])
            report.append({'type':kind,'source':sid,'way':way,'edge':e.key,'lane':lid,'direction':direct,
                           'junction':ln['to_node_global'],'distance_before_lane_end_m':back,
                           'position':p.round(3).tolist(),'facing':d.round(4).tolist(),
                           'proof':'control dirigido OSM, enlace nativo y encaje en carril; no certifica pintura real'})
            result('placed',way=way,edge=e.key,lane=lid,junction=ln['to_node_global']);break
        else:
            result('no_safe_stamp_fit',way=way,edge=e.key,lane=lid,reasons=dict(Counter(attempts)))
    return report,audit


def build(root, output, chunks, sources, mode=('arrows','r1','r101','r2','ground'), ground_spec=None,
          island=None, previous=(), evidence=None):
    ways,nodes,attached=evidence if evidence is not None else osm_evidence(sources)
    edges,centers,faces,lanes,index=edge_and_shapes(root,chunks)
    owners={}; report=[]; skips=Counter(); uses=[]; priority_audit=[]
    existing_controls={(r['type'],str(r['source'])) for r in previous if 'source' in r}
    existing_no_entry=defaultdict(list)
    for r in previous:
        if r.get('type') not in ('R-101','R-1','R-2'):continue
        mark=Point(*flat(np.asarray(r['position'])))
        uses.append(mark)
        if r['type']=='R-101':existing_no_entry[str(r['way'])].append(mark)
    for ck,c in centers.items():
        region=box(*(np.r_[flat(c)-250,flat(c)+250])); bounds=box(*(np.r_[flat(c)-245,flat(c)+245]))
        if island is not None:
            bounds=bounds.intersection(island.buffer(-.60))
            if bounds.is_empty:continue
        groups=faces[ck]; asphalt=RoadDeck(groups[:2],region); walk=RoadDeck((groups[2],),region)
        pavement=union_all(asphalt.polys,grid_size=.002)
        obstacles,doors=sidewalk_obstacles(root,ck,c)
        paint=Painter(asphalt); rendered=[]; local=[e for e in edges if e.chunk==ck]
        painted_base=union_all([Polygon(x[:,[0,2]]) for x in groups[3] if Polygon(x[:,[0,2]]).area>.0001],grid_size=.003)
        hits=set()
        def sign(e,p,d,kind,side,ident,proof):
            if not bounds.covers(Point(*flat(p))): return False
            if kind=='R-101' and any(Point(*flat(p)).distance(x)<14. for x in existing_no_entry[e.way]):
                skips['r101_existing_approved_control']+=1; return False
            if kind!='R-101' and (kind,str(ident)) in existing_controls:
                skips['vertical_existing_approved_control']+=1; return False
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
        if 'r1' in mode or 'r2' in mode:
            for ident, parent_refs in attached.items():
                no=nodes[ident]; xy=no['p']; tags=no['tags']
                if not bounds.covers(Point(*xy)): continue
                kind={'give_way':'R-1','stop':'R-2'}[tags['highway']]; key=kind.lower().replace('-','')
                if key not in mode: continue
                ev=priority_evidence(tags)
                if not ev or len(parent_refs)!=1:
                    if key=='r2': skips['r2_incomplete_or_ambiguous_osm']+=1
                    continue
                _,direct,side=ev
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
                if not candidates: skips[key+'_no_correspondence']+=1; continue
                _,_,e,p,d=min(candidates,key=lambda x:x[:2])
                if not sign(e,p,d,kind,side,ident,f'nodo OSM {kind}, sentido/lado explícitos y coincidencia con el tramo del juego'):
                    skips[key+'_no_sidewalk']+=1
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
                    if ln['width_m']<2.55 or not bounds.covers(Point(*flat(p)).buffer(2.5 if island is not None else 0.001)): continue
                    source_dir=osm_dir_at(ways[e.way],nodes,flat(p))
                    if source_dir is None or source_dir @ d * (1. if direction=='forward' else -1.)<.78:
                        skips['arrow_osm_geometry_mismatch']+=1; continue
                    pt=Point(*flat(p)); guard=pt.buffer(2.30)
                    if painted_base.intersection(guard).area>.23: skips['arrow_existing_mark']+=1; continue
                    if not filled_arrow(paint,p,d,turns,float(ln['width_m'])):
                        skips['arrow_missing_asphalt_or_width']+=1;continue
                    report.append({'type':'arrow','edge':e.key,'way':e.way,'lane':ln['lane_id'],
                                   'turns':turns,'position':p.round(3).tolist(),'facing':d.round(4).tolist(),'proof':'turn:lanes OSM, carril y enlace del juego'})
        def accumulated_paint():
            prior=[Polygon(x[:,[0,2]]) for x in paint.marks]
            return union_all([painted_base,*(p for p in prior if p.area>.0001)],grid_size=.003)
        if 'priority' in mode:
            positives,audit=paint_priority_approaches(c,local,lanes[ck],ways,nodes,attached,bounds,
                                                     pavement,accumulated_paint(),paint,existing_controls)
            report.extend(positives); priority_audit.extend({'chunk':ck,**row} for row in audit)
        if 'ground' in mode and ground_spec:
            # This mode replaces annotated STOP/ceda, but can keep the existing bus pilot.
            selected=ground_spec if 'priority' not in mode else {**ground_spec,'marks':[
                r for r in ground_spec['marks'] if r['type']=='BUS-PSV']}
            report.extend(ground_placements(selected,c,local,lanes[ck],ways,nodes,bounds,pavement,
                                            accumulated_paint(),paint,skips))
        row=np.asarray(rendered+paint.marks).reshape(-1,3,10)
        if len(row):
            rel=WORLD/'chunks'/ck/'roads_mesh.bin'
            write_mark_group(root/rel,output/rel,np.concatenate([groups[3],row]),c)
            owners[ck]=int(len(row))
    output.mkdir(parents=True,exist_ok=True)
    (output/'traffic-review.json').write_text(json.dumps({'generated':report,'triangles_by_chunk':owners,'skips':dict(skips)},ensure_ascii=False,indent=2)+'\n')
    if 'priority' in mode:
        (output/'priority-review.json').write_text(json.dumps(priority_audit,ensure_ascii=False,indent=2)+'\n')
        print('PRIORITY AUDIT',dict(Counter(row['status'] for row in priority_audit)))
    print('PLACED',dict(Counter(e['type'] for e in report)),'SKIPS',dict(skips),'CHUNKS',owners)
    return report


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--base',type=Path,required=True);p.add_argument('--root',type=Path,required=True)
    p.add_argument('--chunk',action='append',required=True);p.add_argument('--osm',type=Path,action='append',required=True)
    p.add_argument('--mode',nargs='+',choices=('arrows','r1','r101','r2','ground','priority'),default=('arrows','r1','r101','r2','ground'))
    p.add_argument('--ground-evidence',type=Path)
    args=p.parse_args()
    if args.base.resolve()==args.root.resolve(): p.error('use a separate test root')
    build(args.base,args.root,args.chunk,args.osm,args.mode,read(args.ground_evidence) if args.ground_evidence else None)


if __name__=='__main__': main()
