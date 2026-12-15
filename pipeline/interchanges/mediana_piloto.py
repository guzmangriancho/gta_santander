"""Three short median previews on the exact edge-paint base, plus an unmodified sample."""
import argparse

from hashlib import sha256
from pathlib import Path
import numpy as np
from shapely import LineString, Point, Polygon, STRtree, box
from .acabado import DARK, METAL, POST, quad
from .arcen import mesh_parts, road_frame
from .build import Axis
from .perimetro import get, group_bytes, mesh, output_path, write_json
from ..marcas.parkings import RoadDeck, WORLD, read, read_chunks
from ..tunnels.mesh_io import Terrain

SITES={'a67':('e_21_05_0004',23.36,315.38,92.), 's10':('e_23_05_0045',92.18,162.62,52.),
       's20':('e_18_10_0016',4.30,569.68,94.), 's30':('e_17_06_0006',4.30,195.03,86.)}
UP=np.array([0.,1.,0.])


def digest(p):return sha256(p.read_bytes()).hexdigest()


def section(base, stage, tag, entry):
    eid,lo,hi,w=entry; ck='c_'+'_'.join(eid.split('_')[1:3]); d,j,c=get(base,ck); x,_,z=c
    ax={e['id']:Axis(np.array(e['spline_points_local'])+c) for e in j['edges']}
    main=ax[eid]; record=next(e for e in j['edges'] if e['id']==eid)
    mid=(lo+hi)/2; p,n=road_frame(main,[mid]); p,n=p[0],n[0]
    compatible=[]
    protected=[]
    for e in j['edges']:
        o=ax[e['id']]
        if e['highway']=='motorway_link' or e['structure']!='ground':protected.append(o.line)
        if e['id']==eid or (e['highway'],e['structure'],e['ref'],e['oneway'],e['lanes'])!=('motorway','ground',record['ref'],'forward',2):continue
        s=o.line.project(Point(*p[[0,2]])); q,m=road_frame(o,[s]); delta=(q[0]-p)@n
        if 10.25<delta<22 and m[0]@n<-.86 and abs(q[0][1]-p[1])<.85:
            compatible.append((delta,e['id'],s,e['width_m']))
    result=dict(tag=tag,chunk=ck,main=eid,status='candidate_only',census_station_m=[lo,hi])
    if not compatible:return result|dict(reason='no verified opposing pair'),None
    _,opp,mid1,width1=min(compatible);other=ax[opp]; result['opposite']=opp
    if min(mid,main.length-mid,mid1,other.length-mid1)<w/2+24:
        return result|dict(reason='insufficient stable approach for both directions'),None
    reg=box(x-246,z-246,x+246,z+246); terrain=Terrain(d/'terrain_mesh.bin',c);g=mesh(base,ck); deck=RoadDeck(g[:2],reg)
    pav=[]
    for f in (*g[0],*g[1],*g[2]):
        a=Polygon(f[:,[0,2]])
        if a.is_valid and a.area>1e-7:pav.append(a)
    tree=STRtree(pav); hazards=STRtree(protected)
    q=np.linspace(mid-w/2,mid+w/2,int(w/.5)+1);v,h=road_frame(main,q); pts=v+4.79*h
    for k in range(len(pts)):pts[k,1]=terrain.point(pts[k,[0,2]])
    xy=LineString(pts[:,[0,2]]); envelope=xy.buffer(.15);dist=tree.query(envelope,predicate='dwithin',distance=.68)
    if len(dist) or not reg.covers(envelope) or len(hazards.query(envelope,predicate='dwithin',distance=14.)):
        return result|dict(reason='conflict with nearby pavement, structure, link or tile seam'),None
    steps=[]
    for p0,n0 in zip(v,h):
        s=other.line.project(Point(*p0[[0,2]])); u,m=road_frame(other,[s]); delta=u[0]-p0; steps.append(delta@n0)
        if not (10.25<delta@n0<22 and m[0]@n0<-.84 and abs(delta[1])<.85 and np.linalg.norm(delta[[0,2]])<delta@n0+1.4):
            return result|dict(reason='opposing carriageway diverges or changes grade'),None
    diffs=np.abs(pts[:,1]-v[:,1]);slope=np.abs(np.diff(pts[:,1])/np.diff(q));
    if diffs.max()>.81 or slope.max()>.22:
        return result|dict(reason='footing too irregular or different from carriageway',height_delta_m=round(float(diffs.max()),3),max_ground_gradient=round(float(slope.max()),3)),None
    faces=[];posts=0; station=q-q[0]; fade=.38+.62*np.clip(np.minimum(station,w-station)/5.,0,1)
    profile=[(-.055,.57),(-.115,.64),(-.02,.685),(-.115,.746),(-.055,.80)]
    for sign in (-1,1):
        layers=[pts+off*h*sign+UP*fade[:,None]*y for off,y in profile]
        for low,high in zip(layers,layers[1:]):
            for k in range(len(pts)-1):quad(faces,low[k],high[k],high[k+1],low[k+1],-h[k]*sign,METAL,DARK)
    for s0 in np.arange(1.8,w-1.5,3.7):
        k=int(np.searchsorted(station,s0)-1); t=(s0-station[k])/(station[k+1]-station[k]);v0=pts[k]+t*(pts[k+1]-pts[k]);
        v0[1]=terrain.point(v0[[0,2]])-.07; nr=h[k];fwd=np.cross(nr,UP); top=UP*(.08+.73*((1-t)*fade[k]+t*fade[k+1]));
        corners=[v0+.055*(a*nr+b*fwd) for a,b in ((1,1),(-1,1),(-1,-1),(1,-1))]
        for a,b in zip(corners,np.roll(corners,-1,axis=0)):quad(faces,a,b,b+top,a+top,((a+b)/2-v0)/.055,POST)
        posts+=1
    routes=[];probes=[];sight=[]
    for axis,sp,key in ((main,mid,'ida'),(other,mid1,'vuelta')):
        for ii,lateral in enumerate((-1.72,1.72)):
            label=f'{tag}_{key}_{ii}'; st=np.linspace(sp-w/2-16.,sp+w/2+16.,int((w+32)/1.6)+1); a,b=road_frame(axis,st); path=a+b*lateral
            for u in path:
                y=deck.at(u[[0,2]],u[1],.014,.84)
                if y is None or not reg.covers(Point(*u[[0,2]])):return result|dict(reason='test route not on in-tile native asphalt'),None
                u[1]=y.y
            for k in range(0,len(path)-29,4):sight.append(envelope.distance(LineString(path[[k,k+29]][:,[0,2]])))
            routes.append(dict(id=label,points=path.round(5).tolist()));probes.extend(dict(id=label,p=u.round(5).tolist()) for u in path[4::15])
    if not sight or min(sight)<.50:return result|dict(reason='46 m sight chord goes too close to new barrier'),None
    original=output_path(stage,ck); data=read_chunks(original,b'GTAR'); arr=np.array(faces);
    result.update(status='mesh_preview',rail_m=round(float(xy.length),2),posts=posts,triangles=len(arr),visibility_samples=len(sight),min_sight_separation_m=round(min(sight),3),min_pave_clearance_m=round(min(envelope.distance(pav[i]) for i in tree.query(envelope,predicate='dwithin',distance=5)),3),
                  median_pair_axis_m=[round(float(min(steps)),2),round(float(max(steps)),2)],max_ground_grade=round(float(slope.max()),3), station_m=[round(float(a),2) for a in (q[0],q[-1])],max_ground_vs_axis_y_m=round(float(diffs.max()),3),
                  base=digest(original), rail_xz=pts[:,[0,2]].round(4).tolist(),mid_xz=main.at(mid)[[0,2]].round(4).tolist())
    cam=[];v0,n0=road_frame(main,[q[0]+3,mid+12]);near=v0[0]+n0[0]*1.55+[0,1.35,0];far=v0[1]+n0[1]*3.45
    cam.append([*far,tag,*near,50]); cp=main.at(mid); cam.append([*cp,tag+'-norte',cp[0],cp[1]+145,cp[2],-110]);
    return result,(arr,c,cam,routes,probes,original,data)


def build(base,prior,out):
    if any(out.resolve().is_relative_to(x.resolve()) for x in (base,prior)):raise ValueError('Use a new output root')
    out.mkdir(parents=True,exist_ok=True); prior_manifest={a['chunk']:a for a in read(prior.parent/'manifest.json')}
    manifest=[]; audit=[]; allcams=[]; routes=[]; probes=[]
    for tag,entry in SITES.items():
        result,bits=section(base,prior,tag,entry);audit.append(result)
        if bits is None:continue
        arr,c,cam,r,pr,src,g=bits; ck=result['chunk']; assert result['base']==prior_manifest[ck]['preview'];
        dst=output_path(out/'preview',ck); dst.parent.mkdir(parents=True,exist_ok=True); raw=group_bytes(src,arr,c); dst.write_bytes(raw)
        assert mesh_parts(src.read_bytes())[:3]==mesh_parts(raw)[:3]; final=read_chunks(dst,b'GTAR'); np.testing.assert_array_equal(g[3],final[3][:len(g[3])]);
        patches=out/'patches';patches.mkdir(exist_ok=True);np.savez_compressed(patches/f'{ck}.npz',faces=arr,center=c);result['preview']=digest(dst)
        manifest.append({k:result[k] for k in ('chunk','base','preview','triangles')}); allcams.extend(cam);routes.extend(r);probes.extend(pr)
    (out/'cameras.txt').write_text('\n'.join(' '.join(map(str,c)) for c in allcams)+'\n');
    spec={'routes':routes,'aux_probes':probes,'bridge_surface':routes[0]['points'][0],'clearance_points':[]};write_json(out/'mediana.json',spec)
    write_json(out/'manifest.json',manifest);write_json(out/'audit.json',audit)
    return audit


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--base',type=Path,required=True);p.add_argument('--prior',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();build(a.base,a.prior,a.out)
