"""Hand traced Liencres sand and dune surfaces. PNOA is reference, not texture."""
from pathlib import Path
import argparse
import struct
import subprocess
import json
import numpy as np
from PIL import Image
from shapely import contains_xy, distance, points
from shapely.geometry import Polygon
from scipy.ndimage import gaussian_filter

ROOT = Path(__file__).resolve().parents[2]
WORLD = ROOT / 'data/processed/world'
MATERIALS = ROOT / 'game/pilot_coastal_materials'
INDEX = json.loads((WORLD / 'world_index.json').read_text())
GX, GZ, _, _ = INDEX['world_bounds_xz']
BASE = 'e8c1ed5c2cc2cd5991d1a21ad44233c2126aa9b4'
FALSE_ESTUARY_SPUR = [(158,514),(172,511),(200,509),(205,528),(225,583),(232,635),
                     (150,635),(140,598),(148,552),(158,530)]

def baseline(path):
    return subprocess.check_output(['git','show',f'{BASE}:{path.relative_to(ROOT)}'],cwd=ROOT)


# The coordinates are on the measured, north-up 750 px PNOA reference cuts.
SITES = {
    'valdearenas': (-13742., 1790., 1800.),
    'canallave': (-12967., 860., 950.),
}
VALDEARENAS_SAND = [(0,480),(130,360),(240,290),(340,220),(440,134),(482,91),(533,40),(553,63),
                    (543,104),(504,150),(518,181),(490,219),(459,249),(402,294),(341,329),
                    (289,366),(263,391),(214,427),(178,466),(130,514),(65,561),(27,608),(0,590)]
VALDEARENAS_DUNES = [(225,393),(257,368),(304,341),(356,302),(420,264),(463,225),(514,206),
                     (520,180),(566,176),(618,181),(629,205),(615,230),(602,264),(571,284),
                     (552,312),(523,338),(500,381),(482,400),(462,384),(435,395),(427,412),
                     (386,425),(356,410),(327,386),(297,392),(258,402)]
CANALLAVE_SAND = [(3,563),(64,514),(103,465),(123,436),(143,447),(182,427),(223,392),(265,371),
                  (313,350),(372,328),(424,275),(482,226),(527,187),(584,142),(643,97),
                  (698,51),(742,17),(747,50),(708,92),(671,139),(636,187),(590,232),
                  (547,287),(536,330),(496,367),(453,392),(409,429),(394,470),(386,500),
                  (344,539),(297,553),(265,553),(207,566),(155,562),(144,585),(102,589),
                  (89,548),(71,559),(49,580),(3,601)]
PENUESCAS = [(72,550),(94,516),(106,491),(111,461),(122,447),(133,457),(132,482),(124,511),
             (111,535),(118,552),(144,568),(137,587),(106,577),(83,570)]


def smooth(a,b,v):
    t=np.clip((v-a)/(b-a),0.,1.)
    return t*t*(3.-2.*t)


def distance_to(ring,u,v):
    g=Polygon(ring)
    assert g.is_valid
    return np.where(contains_xy(g,u,v),1.,-1.)*distance(g.boundary,points(u,v))


def material(site):
    x,z,s=SITES[site]
    # Zero-filled RGB stores dry sand, open dune and rock. A fixed fade ensures
    # no hard cutoff if a hand-drawn contour runs to the margin.
    dim=round(s/1.5)
    u,v=np.meshgrid((np.arange(dim)+.5)*750/dim,(np.arange(dim)+.5)*750/dim)
    edge=smooth(3,15,np.minimum.reduce([u,v,750-u,750-v]))
    if site=='valdearenas':
        sand=smooth(-3,10,distance_to(VALDEARENAS_SAND,u,v))
        dune=smooth(-6,16,distance_to(VALDEARENAS_DUNES,u,v))
        rock=np.zeros(sand.shape)
    else:
        rock=smooth(-2,6,distance_to(PENUESCAS,u,v))
        sand=smooth(-4,8,distance_to(CANALLAVE_SAND,u,v))*(1.-rock)
        dune=np.zeros(sand.shape)
    out=np.rint(np.stack((sand,dune,rock),axis=-1)*edge[...,None]*255.).astype(np.uint8)
    Image.fromarray(out).save(MATERIALS/f'atlas-{site}.png',optimize=True)
    print(site,'dry sand, open dune and limestone pixels:',tuple((out>127).sum(axis=(0,1))))


def coast(site):
    # Use one 5 m lattice even across chunk boundaries. Smooth only the
    # narrow photographed beach approach; never level the dune ridge or
    # the coast around the rocky Peñuescas promontory.
    if site=='valdearenas':
        axis=[(36,500),(97,448),(166,387),(228,330),(291,272),(350,229),
              (407,184),(469,131),(501,86),(530,47)]
        apron=None  # low-tide estuary banks are not bathymetric evidence
    else:
        axis=[(29,565),(76,530),(111,495),(139,456),(173,439),(222,400),
              (270,379),(321,354),(372,336),(411,296),(467,248),(518,213),
              (564,184),(617,143),(674,90),(724,49)]
        apron=PENUESCAS
    patch(site,axis,apron)


def patch(site,axis,rock):
    cx0,cz0,width=SITES[site]
    ix0=max(0,int(np.floor((cx0-width/2-GX)/500))-1)
    iz0=max(0,int(np.floor((cz0-width/2-GZ)/500))-1)
    ix1=min(INDEX['grid_size_x_y'][0],int(np.ceil((cx0+width/2-GX)/500))+1)
    iz1=min(INDEX['grid_size_x_y'][1],int(np.ceil((cz0+width/2-GZ)/500))+1)
    nx=(ix1-ix0)*100+1; nz=(iz1-iz0)*100+1
    native=np.full((nz,nx),np.nan,dtype='<f4'); tiles=[]
    for row in INDEX['chunks']:
        i,j=row['cx'],INDEX['grid_size_x_y'][1]-1-row['cy']
        name=WORLD/row['dir']/'terrain_mesh.bin'
        if not (ix0<=i<ix1 and iz0<=j<iz1 and name.is_file()): continue
        raw=baseline(name)
        assert struct.unpack_from('<4sIII',raw)==(b'GTAT',1,101,101)
        arr=np.frombuffer(raw,'<f4',offset=16).reshape(2,101,101,3).copy()
        ix=(i-ix0)*100; iz=(j-iz0)*100
        sl=np.s_[iz:iz+101,ix:ix+101]
        region=native[sl]; shared=np.isfinite(region)
        # Verify continuity on the area we use before changing any shared edge.
        assert np.allclose(region[shared],arr[0,:,:,1][shared],atol=.001)
        native[sl]=arr[0,:,:,1]; tiles.append((name,raw[:16],sl,arr))
    x,z=np.meshgrid(GX+ix0*500+5*np.arange(nx),GZ+iz0*500+5*np.arange(nz))
    u=(x-cx0+width/2)*750/width; v=(z-cz0+width/2)*750/width
    coords=np.array(axis)
    diff=(v-np.interp(u,*coords.T))*width/750.
    strength=(1.-smooth(15,40,np.abs(diff)))*smooth(coords[0,0],coords[0,0]+35,u)
    strength*=1.-smooth(coords[-1,0]-35,coords[-1,0],u)
    if rock is not None:
        strength*=1.-smooth(-12,0,distance_to(rock,u,v))
    valid=np.isfinite(native)
    dry_filter=(1.-smooth(2.25,4.3,native))
    # Blur the quantised shore only; do not draw the reference's tide line.
    blurred=gaussian_filter(np.where(valid,native,0.),1.2)/np.maximum(gaussian_filter(valid.astype(float),1.2),1e-6)
    delta=np.where(valid,np.clip((blurred-native)*strength*dry_filter,-1.12,1.12),0.)
    delta[np.abs(delta)<.012]=0.
    new=np.where(valid,native+delta,native).astype('<f4')
    if site == 'valdearenas':
        new = kill_spur(u,v,new)
        edit_overview_spur(cx0,cz0,width)
    write_terrain(tiles,native,new)
    print(site,'changed terrain vertices',int(np.count_nonzero(valid & (new!=native))), 'largest change',round(float(np.nanmax(abs(new-native))),3))


def kill_spur(u,v,height):
    # The flat rectangular strip is absent from the ortho and OSM. Keep
    # both banks as they are and only remove this protruding game strip.
    weight=smooth(-3,5,distance_to(FALSE_ESTUARY_SPUR,u,v))
    weight*=1.-smooth(1.25,2.3,height)
    return (height+weight*(np.minimum(height,-1.8)-height)).astype('<f4')


def edit_overview_spur(x,z,s):
    file=WORLD/'overview_terrain.bin'; raw=file.read_bytes()
    _,_,w,h=struct.unpack_from('<4sIII',raw)
    arr=np.frombuffer(raw,'<f4',offset=16).reshape(2,h,w,3).copy()
    p=arr[0]; u=(p[:,:,0]-x+s/2)*750/s; v=(p[:,:,2]-z+s/2)*750/s
    local=(u>125)&(u<243)&(v>495)&(v<650)
    new=kill_spur(u[local],v[local],p[:,:,1][local]); mask=local.copy(); mask[local]=p[:,:,1][local]!=new
    if not mask.any(): return
    p[:,:,1][local]=new
    dz,dx=np.gradient(p[:,:,1],50.,50.); dirs=np.stack((-dx,np.ones(dx.shape),-dz),-1)
    dirs/=np.linalg.norm(dirs,axis=-1,keepdims=True)
    zone=mask.copy(); zone[1:]|=mask[:-1];zone[:-1]|=mask[1:];zone[:,1:]|=mask[:,:-1];zone[:,:-1]|=mask[:,1:]
    arr[1][zone]=dirs[zone]; file.write_bytes(raw[:16]+arr.tobytes())


def write_terrain(tiles,native,new):
    touched=np.isfinite(native)&(native!=new)
    zone=touched.copy()
    zone[1:] |= touched[:-1]; zone[:-1] |= touched[1:]; zone[:,1:] |= touched[:,:-1]; zone[:,:-1] |= touched[:,1:]
    dz,dx=np.gradient(new,5.,5.)
    dirs=np.stack((-dx,np.ones(new.shape),-dz),-1)
    dirs/=np.linalg.norm(dirs,axis=-1,keepdims=True)
    for file,header,sl,arr in tiles:
        if not zone[sl].any():continue
        edit=zone[sl]&np.isfinite(dirs[sl]).all(axis=-1)
        arr[0,:,:,1]=new[sl]; arr[1][edit]=dirs[sl][edit]
        file.write_bytes(header+arr.tobytes())
        file.with_name('terrain_heightmap.bin').write_bytes(arr[0,:,:,1].tobytes())

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('site',choices=SITES); p.add_argument('--geometry',action='store_true')
    a=p.parse_args(); material(a.site)
    if a.geometry: coast(a.site)
