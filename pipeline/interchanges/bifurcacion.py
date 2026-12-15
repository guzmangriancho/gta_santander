"""Transfer visual rules to a motorway fork without mapping fictitious lanes."""
import argparse
import json
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from shapely import LineString, Point, Polygon, STRtree, box, union_all

from .acabado import WHITE, guardrail, quad, runs, sample_strip
from .arcen import mesh_parts, road_frame
from .build import Axis
from .guiado import BLUE_FACE, FONT, METAL, UP, WHITE_FACE, frame_box, raster_rects
from ..marcas.parkings import WORLD, RoadDeck, read, read_chunks, write_mark_group
from ..tunnels.build import clip_new
from ..tunnels.mesh_io import Terrain


def chain(parts):
    for p,q in zip(parts,parts[1:]):
        if np.linalg.norm(p[-1]-q[0])>.032:raise ValueError('Discontinuous directed graph')
    return Axis(np.vstack([v[:-1] for v in parts[:-1]]+[parts[-1]]))


def rim(axis,start,end,side,half,deck,paint):
    """Paint only the external boundary. An overlapping branch is not a verge."""
    q=axis.sample(start,end,.42); p,n=road_frame(axis,q); n*=side
    edges=p+(half-.25)*n
    stripe=[sample_strip(deck,v-t*.068,v+t*.068) for v,t in zip(edges,n)]
    projected=p+(half+.21)*n
    exterior=[deck.at(t[[0,2]],t[1],.012,.75) is None for t in projected]
    good=[]; hist=Counter()
    for i,(a,b) in enumerate(zip(stripe,stripe[1:])):
        cause='ok'; t=(projected[i]+projected[i+1])/2
        if a is None or b is None:
            cause='no asphalt'
        elif not (exterior[i] and exterior[i+1]) or deck.at(t[[0,2]],t[1],.013,.75) is not None:
            cause='another paved branch continues beyond the line'
        else:
            poly=Polygon(np.asarray([a[0],a[1],b[1],b[0]])[:,[0,2]])
            if not poly.is_valid or poly.area<1e-7:cause='degenerate'
            elif any(abs(paint[1][j]-t[1])<.70 for j in paint[0].query(poly.buffer(.12),predicate='intersects')):
                cause='is already painted'
            elif sample_strip(deck,(a[0]+b[0])/2,(a[1]+b[1])/2) is None:
                cause='no asphalt'
        hist[cause]+=1;good.append(cause=='ok')
    faces=[]; spans=[]
    for i,j in runs(good):
        if q[j]-q[i]<4.:continue
        for k in range(i,j):
            a,b=stripe[k:k+2]; quad(faces,a[0],a[1],b[1],b[0],UP,WHITE)
        spans.append([round(float(q[i]),2),round(float(q[j]),2)])
    return faces,{'metres':round(sum(b-a for a,b in spans),2),'intervals_m':spans,'station_segments':dict(hist)}


def branch_sign(faces,p,v,r,route,hand):
    width,height=2.8,1.77; f=p-v*.10
    frame_box(faces,p,r,v,width,height,.175,METAL)
    quad(faces,f-r*width/2-UP*height/2,f+r*width/2-UP*height/2,
         f+r*width/2+UP*height/2,f-r*width/2+UP*height/2,-v,BLUE_FACE)
    W,H=156,100; mask=Image.new('1',(W,H)); d=ImageDraw.Draw(mask)
    d.rounded_rectangle((3,3,W-4,H-4),radius=6,outline=1,width=2)
    font=ImageFont.truetype(FONT,33); d.text((W/2,34),route,fill=1,font=font,anchor='mm')
    pts=[(-4,-13),(4,-13),(4,1),(12,1),(0,13),(-12,1),(-4,1)]
    d.polygon([(W/2+(x+hand*y)*.707,73+(-hand*x+y)*.707) for x,y in pts],fill=1)
    f-=v*.005
    for a,b,c,e in raster_rects(np.asarray(mask)):
        x0,x1=(a/W-.5)*width,(c/W-.5)*width;y0,y1=(.5-e/H)*height,(.5-b/H)*height
        quad(faces,f+r*x0+UP*y0,f+r*x1+UP*y0,f+r*x1+UP*y1,f+r*x0+UP*y1,-v,WHITE_FACE)


def fork_gantry(approach,left,right,labels,terrain,deck):
    a=approach.length-45.; p,n=road_frame(approach,[a]); c=p[0]; r=-n[0];v=np.cross(UP,r)
    # v is the direction of travel, right is from the actual approach tangent.
    if (approach.at(a+1)-c)@v<0: v=-v
    d0=right.at(230)-left.at(230)
    if d0@r<3:raise ValueError('The signed legs do not follow the sign')
    posts=[]
    for side in (-1.,1.):
        for w in np.arange(4.7,7.,.15):
            p0=c+r*side*w
            if deck.at(p0[[0,2]],c[1],.35,1.25) is None:
                posts.append(p0);break
    if len(posts)!=2:raise ValueError('No clear footing for gantry')
    crest=max(deck.at((c+r*w)[[0,2]],c[1],.02,.85).y for w in np.linspace(-3.,3.,15))
    bottom=crest+5.35; feet=[];faces=[]
    for p0 in posts:
        y=terrain.point(p0[[0,2]])-.05
        if abs(crest-y)>.9:raise ValueError('Gantry near a wall or wrong grade')
        p0[1]=(bottom+1.65+y)/2
        frame_box(faces,p0,r,v,.23,bottom+1.65-y,.25,METAL);feet.append(p0)
    m=np.mean(feet,axis=0)+v*.20
    for y in (bottom+.19,bottom+1.53):
        m[1]=y;frame_box(faces,m,r,v,np.linalg.norm((posts[1]-posts[0])[[0,2]]),.14,.21,METAL)
    for w,k,s in [(-1.94,'left',-1),(1.94,'right',1)]:
        f=c+r*w; f[1]=bottom+.88; branch_sign(faces,f,v,r,labels[k],s)
    return faces,{'labels':labels,'clearance_m':5.35,'branch_separation_right_m':round(float(d0@r),2),'station_before_graph_split_m':45.}


def patch(base,out,site):
    if out.resolve().is_relative_to(base.resolve()):raise ValueError('Preview must have a separate root')
    data={};all_faces=[]; mark_spans=[]
    for k in site['active_window']:
        rel=WORLD/'chunks'/k;d=base/rel;j=read(d/'road_graph.json');x,z=j['chunk_center_world_xz'];c=np.array([x,0.,z]); src=d/'roads_mesh.bin'; groups=read_chunks(src,b'GTAR');
        for g in groups:g[:,:,:3]+=c
        edges={e['id'][-4:]:e for e in j['edges'] if e['highway']=='motorway'}
        t=Terrain(d/'terrain_mesh.bin',c); bounds=box(x-250,z-250,x+250,z+250)
        data[k]=dict(rel=rel,c=c,groups=groups,edges=edges,t=t,bounds=bounds,src=src);all_faces.extend(groups[:2]);
    region=union_all([v['bounds'] for v in data.values()]);deck=RoadDeck(all_faces,region)
    for m in (f for v in data.values() for f in v['groups'][3] if f[:,4].min()>.55):
        p=Polygon(m[:,[0,2]])
        if p.is_valid and p.area>1e-7:mark_spans.append((p,m[:,1].mean()))
    occupancy=STRtree([p for p,_ in mark_spans]),[y for _,y in mark_spans]
    def axis(k,e):return np.asarray(data[k]['edges'][e]['spline_points_local'])+data[k]['c']
    roads={role:chain([axis(k,e) for k,e in site[role]]) for role in ('approach','left','right','return')}
    app=roads['approach']; left=roads['left']; right=roads['right']; opposing=roads['return']
    for r in ('left','right'):
        a=data[site[r][0][0]]['edges'][site[r][0][1]]
        if a['ref']!=site['local_names'][r] or a['oneway']!='forward' or np.linalg.norm(roads[r].v[0]-app.v[-1])>.04:
            raise ValueError('Wrong branch')
    result={'marks':{},'chunks':{}};mark=[]
    cfg=[('approach',app,app.length-128,app.length-1,3.8),('left',left,1,316,3.8),('right',right,1,316,3.8)]
    for k,e in site['return']:
        r=Axis(axis(k,e)); cfg.append(('return '+k+' '+e,r,1,r.length-1,data[k]['edges'][e]['width_m']/2))
    for role,ax,start,end,half in cfg:
        for side in (-1,1):
            f,notes=rim(ax,start,end,side,half,deck,occupancy);mark+=f;result['marks'][f'{role}:{side:+d}']=notes
    route=chain([app.v,left.v]); start=app.length-113; end=app.length+263
    class Ground:
        def point(self,xz):
            p=Point(*xz); return min(data.values(),key=lambda d:d['bounds'].distance(p))['t'].point(xz)
    # The inspected pilot interval lies at grade, well before the flyover.
    rail,m,num,skipped,seg=guardrail(route,opposing,start,end,Ground(),deck,region,Point(-6540,1430))
    result['rail']=dict(m=m,posts=num,rejections=skipped,intervals_m=seg)
    sign,result['sign']=fork_gantry(app,left,right,site['local_names'],Ground(),deck)
    ck,e=site['approach'][-1]; lane=read(base/data[ck]['rel']/'lane_graph.json')
    a_id=data[ck]['edges'][e]['global_edge_id']; a_lanes={g['lane_id'] for g in lane['lanes'] if g['edge_id']==a_id}
    result['sign']['heads_to']={}
    for role in ('left','right'):
        ck,e=site[role][0]; e_id=data[ck]['edges'][e]['global_edge_id']; target={g['lane_id'] for g in lane['lanes'] if g['edge_id']==e_id}
        links=sorted((g['from_lane_id'],g['to_lane_id']) for g in lane['connectors'] if g['from_lane_id'] in a_lanes and g['to_lane_id'] in target)
        if not links:raise ValueError(f'No lane connection to {role}')
        result['sign']['heads_to'][role]=links

    for k,d in data.items():
        groups=[np.array(list(clip_new(g,d['bounds']))).reshape(-1,3,10) for g in (mark,rail,sign)]
        if all(len(g)==0 for g in groups):continue
        dest=out/d['rel']/'roads_mesh.bin';dest.parent.mkdir(parents=True,exist_ok=True)
        if not dest.resolve().is_relative_to(out.resolve()):raise ValueError('Outside preview')
        with TemporaryDirectory(dir=dest.parent) as tmp:
            q=Path(tmp)/'r.bin'; write_mark_group(d['src'],q,np.concatenate([d['groups'][3],*groups]),d['c']); q.replace(dest)
        if mesh_parts(d['src'].read_bytes())[:3]!=mesh_parts(dest.read_bytes())[:3]:raise ValueError('Native mesh changed')
        result['chunks'][k]={a:len(v) for a,v in zip(('stripes','medians','sign'),groups)}
    # Validate all paint from the round-tripped binary. The signs and rails
    # are visual extras with a distinct role and are not paint probes.
    paint_heights=[]
    for k,d in data.items():
        if k not in result['chunks']:continue
        n=result['chunks'][k]['stripes']; extra=read_chunks(out/d['rel']/'roads_mesh.bin',b'GTAR')[3][len(d['groups'][3]):][:n]
        extra[:,:,:3]+=d['c']
        for f in extra:
            q=f[:,:3]
            for v in [*q,*((q+np.roll(q,1,axis=0))/2),q.mean(0)]:
                h=deck.at(v[[0,2]],v[1]-.033,.018,.13)
                if h is None or not .002<v[1]-h.y<.069:raise ValueError(f'Marking out of its baked deck in {k}')
                paint_heights.append(v[1]-h.y)
    result['paint_samples']=dict(count=len(paint_heights),lift_mm=[round(1000*x,2) for x in (min(paint_heights),max(paint_heights))])
    routes=[]
    for role in ('left','right','return'):
        ax=roads[role] if role=='return' else chain([app.v,roads[role].v]); offset=[-1.7,1.7] if role=='return' else [-1.6] if role=='right' else [1.6]
        start=15. if role=='return' else app.length-95
        end=(app.length if role!='return' else 0.)+site['right_and_left_test_length_m'];q=ax.sample(start,end,1.6);v,n=road_frame(ax,q)
        for i,z in enumerate(offset):routes.append(dict(id=f'{role}_{i}',points=(v+n*z).round(4).tolist()))
    probe=[]
    for a0 in routes:
        for p0 in np.array(a0['points'])[4::19]:
            h=deck.at(p0[[0,2]],p0[1],.011,.85)
            if h is None:raise ValueError(('Unpaved route',a0['id'],p0))
            p0[1]=h.y;probe.append(dict(id=a0['id'],p=p0.tolist()))
    result['geometry_route_samples']=len(probe)
    (out/'bifurcacion-audit.json').write_text(json.dumps(result,indent=2)+'\n')
    (out/'bifurcacion-drive.json').write_text(json.dumps(dict(routes=routes,aux_probes=probe,clearance_points=[],bridge_surface=app.v[-1].tolist()),indent=2)+'\n')
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--base',type=Path,required=True); p.add_argument('--output',type=Path,required=True)
    p.add_argument('--site',type=Path,default=Path('pipeline/interchanges/sites/s20_s30_piloto.json'))
    a=p.parse_args();print(json.dumps(patch(a.base,a.output,read(a.site)),indent=2))
