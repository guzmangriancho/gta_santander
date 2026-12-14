"""Local 5 m shoreline geometry repair, with no changes to materials or overview."""
import argparse
import struct
import json
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter, distance_transform_edt, label, map_coordinates
from scipy.spatial import cKDTree

import subprocess
ROOT = Path(__file__).resolve().parents[2]
WORLD = ROOT / 'data/processed/world'

def baseline(base, path):
    return subprocess.check_output(['git', 'show', f'{base}:{path.relative_to(ROOT)}'], cwd=ROOT)


BASE = '0d54a14d'
# (display bounds, candidate edit bounds), all in world x/z metres.
SITES = {
    'banaperros': ((-2815,-2575,-2370,-2160), (-2717,-2585,-2360,-2210)),
    'rosamunda': ((-2700,-2450,-2555,-2310), (-2655,-2490,-2545,-2320)),
    'somo': ((4895,5450,335,570), (4920,5400,354,535)),
}


def inputs(names, base):
    bounds=[SITES[name][0] for name in names]
    rows = [r for r in json.loads((WORLD/'world_index.json').read_text())['chunks']
            if any(x0-40 <= r['center_world_xz'][0]+250 and x1+40 >= r['center_world_xz'][0]-250
                   and z0-40 <= r['center_world_xz'][1]+250 and z1+40 >= r['center_world_xz'][1]-250
                   for x0,x1,z0,z1 in bounds)]
    lo = np.min([r['center_world_xz'] for r in rows], axis=0)-250
    hi = np.max([r['center_world_xz'] for r in rows], axis=0)+250
    X, Z = np.meshgrid(np.arange(lo[0],hi[0]+5,5), np.arange(lo[1],hi[1]+5,5))
    H = np.full(X.shape, np.nan, dtype='<f4')
    tiles=[]
    for row in rows:
        p = WORLD/row['dir']/'terrain_mesh.bin'
        assert not p.with_name('terrain_contour.bin').exists(), p
        raw = baseline(base,p)
        assert struct.unpack_from('<4sIII',raw)==(b'GTAT',1,101,101)
        a = np.frombuffer(raw,'<f4',offset=16).reshape(2,101,101,3).copy()
        assert np.array_equal(a[0,:,:,1],np.frombuffer(baseline(base,p.with_name('terrain_heightmap.bin')),'<f4').reshape(101,101))
        x,z = (np.asarray(row['center_world_xz'])-250-lo).astype(int)//5
        sl = np.s_[z:z+101,x:x+101]
        shared = np.isfinite(H[sl]); assert np.allclose(H[sl][shared],a[0,:,:,1][shared],atol=.001)
        H[sl]=a[0,:,:,1]; tiles.append((p,raw[:16],sl,a))
    return X,Z,H,tiles


def sample(X,Z,H,x,z):
    """Interpolate exactly across each WorldChunk NW-SE diagonal."""
    step=X[0,1]-X[0,0]
    i=(x-X[0,0])/step; j=(z-Z[0,0])/step
    ix=np.clip(i.astype(int),0,H.shape[1]-2); iz=np.clip(j.astype(int),0,H.shape[0]-2)
    dx=i-ix; dz=j-iz
    a=H[iz,ix]; b=H[iz,ix+1]; c=H[iz+1,ix]; d=H[iz+1,ix+1]
    return a+np.where(dx>=dz,(b-a)*dx+(d-b)*dz,(c-a)*dz+(d-c)*dx)


def smooth(lo,hi,t):
    t=np.clip((t-lo)/(hi-lo),0,1)
    return t*t*(3-2*t)


def repair(name,X,Z,H):
    a,b,c,d=SITES[name][0]
    x0,x1,z0,z1=SITES[name][1]
    px,pz=np.meshgrid(np.arange(a-35,b+36,.5),np.arange(c-35,d+36,.5))
    before=sample(X,Z,H,px,pz)
    land=before>=0
    distance=np.where(land,distance_transform_edt(land),-distance_transform_edt(~land))*.5
    # Blur the signed distance, rather than the elevations: the latter would
    # bias the line inland where the original negative seabed step is larger.
    scale = {'banaperros': 6., 'rosamunda': 5.5, 'somo': 5.5}[name]
    blurred=gaussian_filter(distance,scale/.5)
    inside=(X>=a)&(X<=b)&(Z>=c)&(Z<=d)&np.isfinite(H)
    x,z,h=X[inside],Z[inside],H[inside]
    at=lambda q:map_coordinates(q,[(z-pz[0,0])/.5,(x-px[0,0])/.5],order=1)
    local,filtered=at(distance),at(blurred)
    extent=np.minimum.reduce([x-x0,x1-x,z-z0,z1-z])
    # Fade into untouched geometry over 16 m; keep the upper beach and the
    # seabed. Use a low and continuous beach gradient, not a two-level step.
    alpha=smooth(0,16,extent)*(1-smooth(6,17,abs(local)))
    alpha*=1-smooth(1.40,2.15,h)
    if name=='rosamunda':
        # Lock the recovered core of the rocky tongue; softer adjustment at its feet.
        alpha*=1-smooth(.45,.90,h)*(1-smooth(.65,1.30,np.hypot((x+2516)/18.,(z+2440)/15.)))
    # Clamp target displacement relative to the baseline signed distance.
    filtered=local+np.clip(filtered-local,-3.8,3.8)
    gradient={'banaperros':.102,'rosamunda':.105,'somo':.08}[name]
    target=np.clip(gradient*filtered,-1.8,1.65)
    N=H.copy(); N[inside]=h+alpha*(target-h)
    N=np.where(np.isfinite(H)&(abs(N-H)>.008),N,H).astype('<f4')
    change=np.isfinite(H)&(N!=H)
    assert change.any() and not any(np.any(q) for q in (change[0],change[-1],change[:,0],change[:,-1]))
    print(f'{name}: {change.sum()} nodes, height extrema {np.nanmin(N-H):.2f} / {np.nanmax(N-H):.2f} m')
    return N


def metrics(name,X,Z,H,N,step):
    import contourpy
    a,b,c,d=SITES[name][0]
    u,v=np.arange(a,b+.01,.25),np.arange(c,d+.01,.25)
    U,V=np.meshgrid(u,v)
    selector=np.s_[::step,::step]
    grids=[sample(X[selector],Z[selector],h[selector],U,V) for h in (H,N)]
    lines=[contourpy.contour_generator(x=u,y=v,z=g).lines(0) for g in grids]
    comps=[(label(g>=0)[1],label(g<0)[1]) for g in grids]
    assert comps[0]==comps[1],(name,step,comps)
    dims=np.array(SITES[name][1]); points=[]; rough=[]; total_length=[]
    for ls in lines:
        pts=[]; angs=[]; full_len=0.
        for path in ls:
            delta=np.diff(path,axis=0)
            t=np.r_[0,np.linalg.norm(delta,axis=1).cumsum()]; full_len+=t[-1]
            s=np.arange(0,t[-1],.5); pp=np.c_[np.interp(s,t,path[:,0]),np.interp(s,t,path[:,1])]
            pts.extend(pp)
            if len(pp)<13: continue
            dd=pp[6:]-pp[:-6]; angles=np.arctan2(dd[:,1],dd[:,0]); dq=np.diff(angles,n=1)
            # Compare bearings across a 6 m window, counting only inside the edited sector.
            a,b,c,d=dims; x,z=pp[4:-3].T
            active=(x>a+9)&(x<b-9)&(z>c+9)&(z<d-9)
            angs.extend(np.abs(np.arctan2(np.sin(dq),np.cos(dq)))[active])
        points.append(np.array(pts)); rough.append(float(np.degrees(np.mean(angs)))); total_length.append(full_len)
    distances=np.concatenate([cKDTree(points[i]).query(points[1-i])[0] for i in (0,1)])
    area=.25**2*np.sum((grids[1]>=0).astype(int)-(grids[0]>=0))
    print(f'{name} {step*5}m: turn {rough[0]:.2f}→{rough[1]:.2f}°; shoreline length {total_length[0]:.1f}→{total_length[1]:.1f} m; shift p95/max {np.quantile(distances,.95):.2f}/{max(distances):.2f} m, net dry area {area:+.1f} m², topology {comps[0]}')
    return rough, max(distances)


def collect_tiles(changes,tiles,H,N):
    touched=np.isfinite(H)&(N!=H)
    zone=touched.copy()
    zone[1:]|=touched[:-1]; zone[:-1]|=touched[1:]
    zone[:,1:]|=touched[:,:-1]; zone[:,:-1]|=touched[:,1:]
    dz,dx=np.gradient(N,5.,5.)
    norm=np.stack((-dx,np.ones(dx.shape),-dz),axis=-1)
    norm/=np.linalg.norm(norm,axis=-1,keepdims=True)
    for path,header,sl,arr in tiles:
        if not zone[sl].any(): continue
        if path not in changes:
            changes[path]=(header,arr.copy(),arr.copy(),np.zeros((101,101),bool))
        _, source, out, edited=changes[path]
        assert np.array_equal(source,arr) and not np.any(zone[sl]&edited)
        assert np.isfinite(norm[sl][zone[sl]]).all()
        out[0,:,:,1][touched[sl]]=N[sl][touched[sl]]
        out[1][zone[sl]]=norm[sl][zone[sl]]
        edited|=zone[sl]


def plot(name,X,Z,H,N,folder):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    a,b,c,d = SITES[name][0]
    xd,zd=np.meshgrid(np.arange(a,b+1,.5),np.arange(c,d+1,.5))
    before=sample(X,Z,H,xd,zd); after=sample(X,Z,N,xd,zd)
    fig,ax=plt.subplots(figsize=(11,8)); ax.set_aspect('equal'); ax.invert_yaxis(); ax.set_title(name)
    ax.pcolormesh(xd,zd,before,cmap='terrain',vmin=-5,vmax=8)
    ax.contour(xd,zd,before,[0],colors='white',linewidths=2)
    ax.contour(xd,zd,after,[0],colors='magenta',linestyles='dashed')
    ax.contour(xd,zd,before,[-1,1,2],colors='black',linewidths=.3)
    ax.grid(alpha=.3); fig.savefig(folder/f'{name}-map.png',dpi=130); plt.close(fig)


def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--base',default=BASE)
    p.add_argument('--plot-dir',type=Path); p.add_argument('--apply',action='store_true'); a=p.parse_args()
    changes={}
    for names in (('banaperros','rosamunda'),('somo',)):
        X,Z,H,tiles=inputs(names,a.base)
        candidates={}
        combined=H.copy()
        for name in names:
            N=repair(name,X,Z,H)
            candidates[name]=N
        combined=candidates[names[0]]
        if len(names)==2:
            other=candidates[names[1]]
            both=np.isfinite(H)&(combined!=H)&(other!=H)
            only_other=np.isfinite(H)&(combined==H)&(other!=H)
            combined[only_other]=other[only_other]
            # Same continuous shoreline at the join. Crossfade in world Z
            # instead of adding the edits to the shared seabed and cliff foot.
            w=smooth(-2350,-2330,Z[both]); combined[both]=w*combined[both]+(1-w)*other[both]
        for name in names:
            if a.plot_dir: plot(name,X,Z,H,combined,a.plot_dir)
            for step in (1,2):
                rough,shift=metrics(name,X,Z,H,combined,step)
                assert rough[1]<rough[0] and shift<(4.5 if step==1 else 7.0),(name,step,rough,shift)
        collect_tiles(changes,tiles,H,combined)
    for path,(header,source,out,_) in changes.items():
        payload=header+out.tobytes()
        assert path.read_bytes() in (header+source.tobytes(),payload),path
        heights=path.with_name('terrain_heightmap.bin')
        revised=out[0,:,:,1].tobytes()
        assert heights.read_bytes() in (source[0,:,:,1].tobytes(),revised),heights
        print(path.parent.name)
        if a.apply:
            path.write_bytes(payload)
            heights.write_bytes(revised)


if __name__=='__main__': main()
