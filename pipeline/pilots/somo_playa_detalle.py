"""Restore a conservative slice of the PNOA/MDT05 sand apron at Somo.

Keep the backshore and access grades; do not take PNOA's water line as sea
level, or MDT05 zero fill as bathymetry. Local masks follow the new relief.
"""
import argparse
import json
from io import BytesIO
from pathlib import Path
import struct
import subprocess

import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt, gaussian_filter1d, median_filter, uniform_filter1d
from magdalena_foam import surface
from scipy.spatial import cKDTree

from costa_procedural import BOUNDS, INDEX, MATERIALS, ROOT, WORLD, Raster, native_samples

BASE = '248c4031e43a4a1655cf2fe88b8fd22d64524682'
WINDOW = (4400., -195., 6300., 850.)


def baseline(path):
    return subprocess.check_output(['git', 'show', f'{BASE}:{path.relative_to(ROOT)}'], cwd=ROOT)


def smooth(low, high, q):
    t = np.clip((q-low)/(high-low), 0., 1.)
    return t*t*(3.-2.*t)


def base_coast():
    # Use immutable input chunks, including on a second run of this generator.
    import contourpy
    xx = BOUNDS[0] + 5*np.arange(3800,4301)
    zz = BOUNDS[1] + 5*np.arange(700,1101)
    y = np.full((len(zz),len(xx)),np.nan,dtype='<f4')
    _, nz = INDEX['grid_size_x_y']
    for row in INDEX['chunks']:
        ix,iz = 100*(row['cx']-38),100*(nz-1-row['cy']-7)
        if 0<=ix<=400 and 0<=iz<=300:
            a = WORLD/row['dir']/'terrain_heightmap.bin'
            y[iz:iz+101,ix:ix+101] = np.frombuffer(baseline(a),'<f4').reshape(101,101)
    return contourpy.contour_generator(x=xx,y=zz,z=y,corner_mask=False).lines(.035)


def profile():
    lines = []
    for line in base_coast():
        x,z = line.T
        cut = line[(x > 4640) & (x < 6050) & (z > -30) & (z < 690)]
        if len(cut) > 115:
            lines.append(cut)
    assert len(lines) == 1
    line = lines[0]
    line = line[np.argsort(line[:,0], kind='stable')]
    line = line[np.r_[True, np.diff(line[:,0]) > .01]]
    x = np.arange(4670., 6005., 5.)
    z = gaussian_filter1d(np.interp(x, *line.T), 1.6)
    site = np.c_[x,z]
    normal = np.c_[-np.gradient(z,x), np.ones(len(z))]
    normal /= np.linalg.norm(normal, axis=1)[:,None]
    offsets = np.arange(-125.,45.,2.)
    probes = site[:,None,:] + normal[:,None,:]*offsets[None,:,None]
    dem = Raster('mdt05_continuo.tif')
    height = dem.read(probes)[...,0]
    r,g,b = Raster('ortofoto_ref_continuo.tif').read(probes).transpose(2,0,1)
    pale = (r>=94)&(g>=80)&(r-b>=8)&(r-b<67)&(r-g<29)&(r-g>-1)
    indicated = (uniform_filter1d(pale.astype(float),5,axis=1,mode='nearest')>=.8)&(height>=.28)&(height<6.5)&np.isfinite(native_samples(probes))
    boundary = np.zeros(x.shape)
    inland = np.searchsorted(offsets,-3.)+1
    for i,row in enumerate(indicated):
        for j in np.flatnonzero(row & (offsets<=-5)):
            if row[j:inland].mean()>.9:
                boundary[i]=offsets[j]
                break
    # Rounded confidence changes, with long unedited margins at either end.
    boundary = np.clip(gaussian_filter1d(median_filter(boundary,size=9),7.),-82.,0.)
    boundary *= smooth(4670.,4820.,x) * (1.-smooth(5845.,6000.,x))
    return site,normal,boundary,dem


def target(x, z, old, site, normal, boundary, dem):
    dst = old.copy()
    nearby = (x>WINDOW[0])&(z>WINDOW[1])&(x<WINDOW[2])&(z<WINDOW[3])&(old<.20)
    if not nearby.any():
        return dst
    q = np.c_[x[nearby],z[nearby]]
    distance,i = cKDTree(site).query(q)
    cross = np.sum((q-site[i])*normal[i],axis=1)
    swell = cross-boundary[i]
    md = dem.read(q)[:,0]
    # Above the conservative apron boundary, blend the measured positive land
    # profile into a low rising beach. The small underwater tie-in is a game
    # shoulder, not a reconstructed seabed. Never lower native dry terrain.
    positive = np.maximum(.10,md)*smooth(-3.,21.,swell)
    grade = np.where(swell>=0.,positive, -.07 + np.maximum(-6.,swell*.19))
    grade *= .74 + .26*smooth(-20.,2.,cross)
    apply = (distance<123.)&(swell>-35.)&(cross<4.)&(boundary[i]<-5.)
    dst[nearby] = np.where(apply,np.maximum(old[nearby],grade),old[nearby])
    return dst


def rebake_local_masks(site, normal, boundary, save):
    # One common metre grid supplies both sides of every touched page cut.
    x0,z0 = map(int,BOUNDS[:2])
    start_x,start_z = x0+500*38-48,z0+500*7-48
    xx=np.arange(start_x,x0+500*43+48)+.5
    zz=np.arange(start_z,z0+500*10+48)+.5
    h=surface(xx,zz)
    x,z=np.meshgrid(xx,zz)
    q=np.c_[x.ravel(),z.ravel()]
    d,i=cKDTree(site).query(q)
    cross=np.sum((q-site[i])*normal[i],axis=1).reshape(h.shape)
    edge=boundary[i].reshape(h.shape)
    # Restrict changes to the apron and its swash. At the ends, both contours
    # meet before the next untouched portions of the regional pass.
    treatment=smooth(3.,16.,-edge)*smooth(-27.,-13.,cross-edge)*(1.-smooth(20.,38.,cross))
    treatment *= (d.reshape(h.shape)<122.)
    land=np.isfinite(h)&(h>=0.); sea=np.isfinite(h)&(h<0.)
    to_water=distance_transform_edt(land)
    to_dry=distance_transform_edt(sea)
    sand=land*(1.-smooth(4.6,7.2,np.nan_to_num(h,nan=9.)))*(1.-smooth(54.,102.,to_water))
    # Existing limestone is zero in the dry apron. Soft and wide surf fades
    # only from the actual wet front, never from the previous inland line.
    foam=sea*.88*(1.-smooth(5.,11.,to_dry))
    red=np.minimum(1.,to_dry/10.)*(foam>.001)
    new=np.stack((red,np.zeros_like(h),foam,sand),axis=2)
    folder=MATERIALS/'costa-mapa'
    touched=[]
    prior=json.loads(baseline(folder/'procedural.json'))
    prior_names=set(prior['pages'])
    for iz in range(7,10):
        for ix in range(38,43):
            px=x0+500*ix; pz=z0+500*iz
            area=np.s_[pz-start_z-6:pz-start_z+506,px-start_x-6:px-start_x+506]
            mix=treatment[area][:,:,None]
            if not mix.any():continue
            path=folder/f'{ix:02d}_{iz:02d}.png'
            raw=np.asarray(Image.open(BytesIO(baseline(path)))) if path.name in prior_names else np.zeros((512,512,4),dtype=np.uint8)
            result=np.rint(np.clip(raw*(1.-mix)+new[area]*255.*mix,0.,255.)).astype(np.uint8)
            if np.array_equal(raw,result):continue
            assert not np.any(raw[:,:,1]!=result[:,:,1])
            if save:
                Image.fromarray(result).save(path,optimize=True)
            assert path.name in prior_names, 'New page needs a lossless import and a manifest entry'
            quay=(result[:,:,0]>166)&(result[:,:,2]==0)&land[area]
            prior['counts'][path.name]=[int((result[:,:,c]>20).sum()) for c in (1,2,3)]+[int(quay.sum())]
            touched.append(path.name)
    if save:
        (folder/'procedural.json').write_text(json.dumps(prior,indent=2)+'\n')
    return touched


def update_overview(site,normal,boundary,dem,save):
    path=WORLD/'overview_terrain.bin'
    raw=baseline(path)
    _,_,width,height=struct.unpack_from('<4sIII',raw)
    v,n=np.frombuffer(raw,'<f4',width*height*6,16).reshape(2,height,width,3).copy()
    x,z=v[:,:,0],v[:,:,2]
    before=v[:,:,1].copy()
    after=target(x,z,before,site,normal,boundary,dem)
    change=before!=after
    around=change.copy()
    around[:-1]|=change[1:]; around[1:]|=change[:-1]; around[:,:-1]|=change[:,1:]; around[:,1:]|=change[:,:-1]
    dz,dx=np.gradient(after,50.,50.); normals=np.stack((-dx,np.ones_like(dx),-dz),axis=-1)
    normals/=np.linalg.norm(normals,axis=-1,keepdims=True)
    if save:
        v[:,:,1]=after; n[around]=normals[around]
        path.write_bytes(raw[:16]+v.tobytes()+n.tobytes())
    return int(change.sum())


def patch(output, save):
    site,normal,boundary,dem = profile()
    x0,z0 = BOUNDS[:2]; _,nz = INDEX['grid_size_x_y']
    gx = x0+5*np.arange(3700,4301); gz = z0+5*np.arange(700,1001)
    old=np.full((len(gz),len(gx)),np.nan,dtype='<f4'); tiles=[]
    for info in INDEX['chunks']:
        cx,cy=info['cx'],info['cy']; x=x0+500*cx; z=z0+500*(nz-1-cy)
        ia,ja=round((x-gx[0])/5),round((z-gz[0])/5)
        if ia<0 or ja<0 or ia+101>len(gx) or ja+101>len(gz):
            continue
        path=WORLD/info['dir']/'terrain_mesh.bin'; raw=baseline(path)
        assert struct.unpack_from('<4sIII',raw)==(b'GTAT',1,101,101)
        v,n=np.frombuffer(raw,'<f4',101*101*6,16).reshape(2,101,101,3).copy()
        ab=np.s_[ja:ja+101,ia:ia+101]; old[ab]=v[:,:,1]
        tiles.append((path,raw[:16],v,n,ab))
    xx,zz=np.meshgrid(gx,gz)
    fresh=target(xx,zz,old,site,normal,boundary,dem)
    changed=np.isfinite(old)&(old!=fresh)
    update=changed.copy(); update[:-1]|=changed[1:]; update[1:]|=changed[:-1]; update[:,:-1]|=changed[:,1:]; update[:,1:]|=changed[:,:-1]
    dz,dx=np.gradient(fresh,5.,5.); normals=np.stack((-dx,np.ones_like(dx),-dz),axis=-1)
    normals/=np.linalg.norm(normals,axis=-1,keepdims=True)
    assert np.all(np.isfinite(normals[update]))
    land=(fresh>=0)&(old<0)&changed
    assert land.sum()>600 and not np.any(changed&(old>=.20))
    for path,head,v,n,ab in tiles:
        if not save or not update[ab].any():continue
        v[:,:,1]=fresh[ab]; n[update[ab]]=normals[ab][update[ab]]
        path.write_bytes(head+v.tobytes()+n.tobytes())
        path.with_name('terrain_heightmap.bin').write_bytes(v[:,:,1].tobytes())
    overview=update_overview(site,normal,boundary,dem,save)
    pages=rebake_local_masks(site,normal,boundary,save) if save else []
    report=dict(overview_vertices_changed=overview, mask_pages=pages, vertices_changed=int(changed.sum()), newly_dry_vertex_samples=int(land.sum()),
                longest_sampled_offset_m=float(-boundary.min()), span_x_m=float(np.ptp(site[:,0])))
    (output/'result.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report));np.savez_compressed(output/'terrain-draft.npz',old=old,new=fresh,x=gx,z=gz,sites=site,normal=normal,offset=boundary)


if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('--audit',required=True,type=Path);a.add_argument('--apply-draft',action='store_true')
    args=a.parse_args();args.audit.mkdir(exist_ok=True,parents=True);patch(args.audit,args.apply_draft)
