"""Local Mataleñas coastal pilot. Run once on the materials-only parent checkout."""
from pathlib import Path
import struct
import subprocess

import numpy as np
import rasterio
from PIL import Image
from scipy.ndimage import label, map_coordinates
from shapely import contains_xy, distance, points, union_all
from shapely.geometry import Polygon, box

ROOT = Path(__file__).resolve().parents[2]
CHUNKS = ROOT / 'data/processed/world/chunks'
MATERIALS = ROOT / 'game/pilot_coastal_materials'
# One output pixel per metre in the reference crop, UTM 30N.
E0, N0 = 435755, 4815700
# Approximate exposed rock at the photographed water level. Anchor points on
# the rock, not the outer edge of white foam. Inlet between the two outcrops is open.
NORTH = Polygon([(615,410),(634,383),(649,360),(665,339),(654,319),(644,307),
    (632,291),(639,274),(646,257),(656,237),(707,209),(693,233),(678,246),
    (667,260),(662,277),(658,288),(662,296),(672,292),(689,294),(702,292),
    (718,285),(735,279),(755,276),(767,274),(775,279),(769,287),(756,294),
    (752,302),(744,313),(732,322),(730,332),(724,346),(711,357),(704,368),
    (696,381),(678,397),(666,415),(636,435),(610,435)])
# Shore-cliff study area, away from the walkway, sands and custom stair.
ROI = box(636,231,812,390)
# Colour-only exposures. Do not use the wet/dry edge to colour grass atop the cliffs.
ROCK = [Polygon(q) for q in [
 [(644,266),(654,243),(677,229),(693,219),(690,244),(672,279),(665,295),(652,297),(644,286)],
 [(661,299),(675,289),(708,288),(740,276),(771,270),(783,276),(782,291),(751,314),(733,350),(710,379),(682,402),(654,415),(666,396),(689,375),(705,351),(701,336),(689,339),(677,330),(673,321),(664,323)],
 [(903,602),(930,587),(962,578),(1001,577),(1035,578),(1074,581),(1101,585),(1115,611),(1128,615),(1153,610),(1160,631),(1154,654),(1145,665),(1120,669),(1112,647),(1100,631),(1077,634),(1047,630),(1027,618),(994,623),(966,625),(941,620),(917,622)],
 [(1129,675),(1157,662),(1184,647),(1205,641),(1225,625),(1261,635),(1275,631),(1290,639),(1262,658),(1247,677),(1267,671),(1293,647),(1312,655),(1311,670),(1287,685),(1257,700),(1230,717),(1198,731),(1161,745),(1125,760),(1090,771),(1058,779),(1052,765),(1094,751),(1119,735),(1147,710),(1166,685),(1152,686),(1145,697)]
]]

def smooth(lo, hi, x):
    t = np.clip((x - lo) / (hi - lo), 0, 1)
    return t*t*(3-2*t)


def make_mask():
    im = Image.open(MATERIALS / 'atlas-mat.png').convert('RGB')
    a = np.asarray(im).copy()
    for p in ROCK:
        x0,y0,x1,y1 = map(int,p.bounds)
        x0-=6; y0-=6; x1+=6; y1+=6
        xx,yy = np.meshgrid(np.arange(x0,x1)+.5,np.arange(y0,y1)+.5)
        d = distance(p.boundary,points(xx,yy))
        signed = np.where(contains_xy(p,xx,yy),d,-d)
        rr = smooth(-2,4,signed)
        sub = a[y0:y1,x0:x1]
        sub[:,:,1] = np.maximum(sub[:,:,1],np.rint(255*rr).astype('u1'))
        sub[:,:,2] = np.rint(sub[:,:,2]*(1-rr)).astype('u1')
    Image.fromarray(a).save(MATERIALS/'atlas-mat-coast.png', optimize=True)


def patch_terrain():
    # Read the exact original grids from the materials pilot. Makes the script idempotent.
    source = '55e70f3d73e5d9db383fc9a450fec722880b62fe'
    j_grids={}
    for cx in (31,32):
        f = CHUNKS / f'c_{cx}_17/terrain_mesh.bin'
        raw = subprocess.check_output(['git','show',f'{source}:{f.relative_to(ROOT)}'],cwd=ROOT)
        assert struct.unpack_from('<4sIII',raw) == (b'GTAT',1,101,101)
        a = np.frombuffer(raw,'<f4',101*101*3,16).reshape(101,101,3).copy()
        n = np.frombuffer(raw,'<f4',101*101*3,16+101*101*12).reshape(101,101,3).copy()
        j_grids[cx]=(f,raw[:16],a,n)
    a0,a1=(j_grids[k][2] for k in (31,32))
    old = np.concatenate((a0[:,:,1],a1[:,1:,1]),axis=1)
    assert np.array_equal(a0[:,-1,1],a1[:,0,1])
    x,y = np.meshgrid(245 + 5*np.arange(201), 200 + 5*np.arange(101))
    p = points(x,y)
    coverage = smooth(0,22,distance(ROI.boundary,p))*contains_xy(ROI,x,y)
    # Freeze every terrain triangle under existing paths, then feather farther out.
    # The projections are read from the game's existing meshes, not from the WCS.
    for cx in (31,32):
        raw = (CHUNKS/f'c_{cx}_17/pedestrian_mesh.bin').read_bytes()
        magic,version,_,nv,ni = struct.unpack_from('<4sIIII',raw)
        assert magic == b'GTAP' and version >= 2
        v = np.frombuffer(raw,'<f4',nv*3,20).reshape(-1,3)[:,[0,2]].copy()
        v += [495+(cx-31)*500,450]
        ix = np.frombuffer(raw,'<i4',ni,20+40*nv).reshape(-1,3)
        ped = union_all([q for tri in v[ix] if (q:=Polygon(tri)).area>1.e-7])
        m = coverage > 0
        coverage[m] *= smooth(8,16,distance(ped,p[m]))
    s = np.where(contains_xy(NORTH,x,y),1.,-1.)*distance(NORTH.boundary,p)
    with rasterio.open(ROOT/'datos_reales/comun/mdt05_continuo.tif') as d:
        window = rasterio.windows.from_bounds(436350,4815300,436600,4815500,d.transform).round_offsets().round_lengths()
        src = d.read(1,window=window).astype(float)
        xx,yy = ~d.window_transform(window)*(x+E0,N0-y)
        measured = map_coordinates(src,[yy-.5,xx-.5],order=1,mode='constant',cval=np.nan)
    # Recover some of the measured cliff drop lost to the general smoothing.
    # No use of the regional raster. Do not promote an unmeasured intertidal trace to cliff height.
    core = (coverage > 0) & (s >= 6) & (measured >= 2.5)
    target = np.where(core, old + np.clip(measured-old,-3.,3.)*.80, old)
    # In the narrow band around the observed rock edge, adjust the zero crossing
    # gently. The submerged profile outside this band stays exactly as it was.
    edge = (coverage > 0) & (np.abs(s) < 16) & (np.abs(old) < 5)
    w = (1-smooth(7,16,np.abs(s))) * (1-smooth(3.3,5,np.abs(old)))
    shore = np.clip(s*.32,-2.6,2.6)
    target = np.where(edge, target+(shore-target)*w, target)
    alt = (old + np.clip((target-old)*coverage,-3.0,3.0)).astype('f4')
    alt[np.abs(alt-old)<.025] = old[np.abs(alt-old)<.025]
    # Suppress one- or two-cell islets and enclosed holes in the edited footprint.
    # Only affect the signed edge band. Keep the real offshore rocks outside it.
    # Nodes sharing the NW–SE diagonal touch in the actual Godot triangle grid.
    neighbors = np.array([[1,1,0],[1,1,1],[0,1,1]])
    for dry in (True, False):
        groups, n_components = label((alt > 0) == dry, structure=neighbors)
        sizes = np.bincount(groups.ravel(), minlength=n_components+1)
        tiny = (groups > 0) & (sizes[groups] <= 4) & edge & (coverage > .25)
        signs = np.where(dry,-1.,1.)
        alt[tiny] = signs * np.minimum(np.abs(alt[tiny])+.10,.55)
    alt = (old + np.clip(alt-old,-3.,3.)).astype('f4')
    mask = alt != old
    assert np.count_nonzero(mask) > 10 and np.max(np.abs(alt-old)) <= 3.01
    assert np.any((old>0)!=(alt>0))
    assert np.all(~mask[[0,-1],:]) and np.all(~mask[:,[0,-1]])
    dz,dx=np.gradient(alt,5.,5.); n=np.stack((-dx,np.ones_like(dx),-dz),axis=-1)
    n /= np.linalg.norm(n,axis=-1,keepdims=True)
    ext=mask.copy();ext[1:]|=mask[:-1];ext[:-1]|=mask[1:];ext[:,1:]|=mask[:,:-1];ext[:,:-1]|=mask[:,1:]
    for cx,(f,header,a,no) in j_grids.items():
        span=slice((cx-31)*100,(cx-31)*100+101)
        a[:,:,1]=alt[:,span]
        no[ext[:,span]] = n[:,span][ext[:,span]]
        f.write_bytes(header+a.tobytes()+no.tobytes())
        f.with_name('terrain_heightmap.bin').write_bytes(a[:,:,1].tobytes())
    print(f'Vertices: {mask.sum()}; max delta: {np.max(np.abs(alt-old)):.2f} m; changed wet/dry: {((old>0)!=(alt>0)).sum()}')


if __name__=='__main__':
    make_mask()
    patch_terrain()
