"""Verify both local gantry choices against the driving graph and island outline."""
import argparse
import heapq
import json
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree
from shapely import LineString, Point, STRtree
from shapely.geometry import shape

from ..marcas.parkings import WORLD, read

DRIVEABLE = {'motorway', 'motorway_link', 'trunk', 'trunk_link', 'primary',
             'primary_link', 'secondary', 'secondary_link', 'tertiary',
             'tertiary_link', 'residential', 'unclassified', 'service', 'living_street'}
ROAD_WEIGHT = {'motorway': .56, 'motorway_link': .72, 'trunk': .73,
               'trunk_link': .82, 'primary': .91, 'primary_link': .94,
               'service': 1.55, 'living_street': 1.30}


def directions(edge):
    return {'forward': (True,), 'backward': (False,), 'bidirectional': (True, False)}[edge['oneway']]


def graph(base, mask, origin):
    data, road, starts, ends = {}, {}, [], []
    for f in sorted((base/WORLD/'chunks').glob('*/road_graph.json')):
        j=read(f); x,z=j['chunk_center_world_xz']; center=np.array([x,0.,z]); chunk=f.parent.name
        nodes={n['id']:n for n in j['nodes']}
        for e in j['edges']:
            kind=e['highway']
            if kind not in DRIVEABLE: continue
            p=np.asarray(e['spline_points_local'])+center
            xy=p[:,[0,2]]*np.array([1,-1])+origin
            line=LineString(xy)
            if not mask.covers(line): continue
            road[e['id']]=e['global_edge_id']
            for forward in directions(e):
                a,b=[nodes[e[k]] for k in ('from_node','to_node')]
                if not forward: a,b=b,a
                key=e['id']+('+' if forward else '-')
                data[key]=(line,kind,chunk,a,b,e['global_edge_id'],e['name'])
                starts.append(a['pos_local']+center); ends.append(b['pos_local']+center)
    keys=list(data); onward={}
    for i, ids in enumerate(cKDTree(starts).query_ball_point(ends,.40)):
        k=keys[i]; _,_,ck,_,b,eid,_=data[k]
        links=[]
        for v in ids:
            q=keys[v]; _,_,cq,a,_,eq,_=data[q]
            if ck==cq and b['id']==a['id'] and eid!=eq:
                links.append(q)
            if ck!=cq and b['is_chunk_border'] and a['is_chunk_border'] and eid==eq and k[-1]==q[-1]:
                links.append(q)
        onward[k]=sorted(links)
    return keys, data, onward, road


def paths(data, onward, start):
    dist, prev = {}, {}
    todo=[(0.,start,None)]
    while todo:
        score,k,p=heapq.heappop(todo)
        if k in dist: continue
        dist[k]=score;prev[k]=p
        line,kind,*_=data[k]
        for next_key in onward[k]:
            if next_key not in dist:
                heapq.heappush(todo,(score+line.length*ROAD_WEIGHT.get(kind,1.05),next_key,k))
    return dist,prev


def lane_choices(base, road, gate):
    approach,main,ramp=[road[gate[k]] for k in ('approach','through','exit')]
    j=read(base/WORLD/'chunks'/'c_19_11'/'lane_graph.json')
    lanes={ln['lane_id']:ln for ln in j['lanes']}
    conn={(co['from_lane_id'],co['to_lane_id']) for co in j['connectors']}
    aa=[f'ln_{approach}_f{i}' for i in range(2)]
    assert all(k in lanes for k in aa), aa
    p0,p1=[np.array(lanes[k]['points_local']) for k in aa]
    v=(p0[-1]-p0[-3])[[0,2]]
    if (p1[-1]-p0[-1])[[0,2]]@np.array([-v[1],v[0]])<0: aa=aa[::-1]
    left,right=aa
    want=[(left,f'ln_{main}_f0'),(right,f'ln_{main}_f1'),(right,f'ln_{ramp}_f1')]
    assert all(link in conn for link in want), want
    return {left: ['recto'],right: ['recto','salida a derecha'], 'direct_connectors':want,
            'note':'Flechas como guía visual. El grafo aún permite algunos giros adicionales; no se restringieron.'}


def verify(base, blueprint, guides, config):
    assert guides['approaches'].keys()==config['junctions'].keys()
    mask=shape(blueprint['island']['outline'])
    origin=blueprint['coordinate_reference_system']['source_origin_e_n_m']
    keys,data,onward,road=graph(base,mask,origin)
    tree=STRtree([data[k][0] for k in keys]); out={}
    for gate,b in config['junctions'].items():
        assert all(b[p]+'+' in onward[b['approach']+'+'] for p in ('through','exit'))
        out[gate]={'lanes':lane_choices(base,road,b)}
        tables={p:paths(data,onward,b[p]+'+') for p in ('through','exit')}
        for branch in ('through','exit'):
            dist,prev=tables[branch]; legend=guides['approaches'][gate]['through'] if branch=='through' else guides['exit_destinations']; results={}
            for label in legend:
                poi=Point(*config['landmarks'][label]); assert mask.covers(poi), label
                candidates=[]
                for i in tree.query(poi,predicate='dwithin',distance=85):
                    k=keys[i]; line,kind,*_=data[k]
                    if kind in ('motorway','motorway_link','trunk','trunk_link'):continue
                    candidates.append((line.distance(poi),k))
                if not candidates: raise ValueError(f'No road access near {label}')
                nearest=min(candidates)[0]
                # Prefer the destination's surroundings, not a distant route
                # that merely passes in the general neighbourhood.
                ends=[(gap,k) for gap,k in candidates if gap<=nearest+20]
                def best(costs): return min((costs[k]+gap*3,gap,k) for gap,k in ends if k in costs)
                score,gap,k=best(dist); alternative=best(tables['exit' if branch=='through' else 'through'][0])[0]
                if score>=alternative:
                    raise ValueError(f'{label}: the other branch is the better match at {gate}')
                route=[]
                while k is not None:route.append(k);k=prev[k]
                route.reverse()
                results[label]=dict(anchor_utm=list(poi.coords)[0],access_m=round(gap,1),
                                    route_m=round(sum(data[x][0].length for x in route)),
                                    directness_cost=round(score),other_branch_cost=round(alternative),
                                    edges=route, roads=list(dict.fromkeys(data[x][6] for x in route if data[x][6])))
            out[gate][branch]=results
    return out


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base',type=Path,required=True)
    parser.add_argument('--blueprint',type=Path,default=Path('datos_reales/island_blueprint.json'))
    parser.add_argument('--guides',type=Path,default=Path('pipeline/interchanges/sites/s20_alisal_guiado.json'))
    parser.add_argument('--destinations',type=Path,default=Path('pipeline/interchanges/sites/s20_destinos_isla.json'))
    a=parser.parse_args()
    print(json.dumps(verify(a.base,read(a.blueprint),read(a.guides),read(a.destinations)),indent=2,ensure_ascii=False))
