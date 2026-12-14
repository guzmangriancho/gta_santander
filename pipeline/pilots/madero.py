"""El Madero: mapped native terrain, thin intertidal sand and tilted rocky ribs."""
from pathlib import Path
import json
import struct
import subprocess

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter
from shapely import contains_xy,distance,points
from shapely.geometry import Polygon
from playas_liencres import smooth,write_terrain

ROOT=Path(__file__).resolve().parents[2]
WORLD=ROOT/'data/processed/world'
BASE='24def425199b45b81328519727b5290d64e901d9'
BOUND=(-12288.,-630.,560.)
RIB_SW=[(150,447),(176,419),(197,386),(242,368),(263,373),(272,388),(264,419),(236,450),(199,470),(166,475),(149,463)]
RIB_NE=[(274,380),(283,354),(316,328),(344,318),(366,329),(352,350),(328,371),(298,387)]
SHORE_NE=[(358,339),(372,284),(405,234),(449,202),(485,155),(503,110),(549,87),(576,70),(616,24),(640,8),(652,22),(617,63),(583,113),(552,129),(507,153),(485,199),(452,236),(438,270),(416,287),(397,312),(380,351)]
SHORE_SW=[(87,697),(104,640),(145,627),(170,600),(195,582),(220,565),(242,532),(221,511),(252,495),(284,495),(291,518),(270,555),(252,574),(242,610),(213,625),(207,646),(175,658),(174,696)]
SAND=[(172,462),(202,450),(235,438),(266,416),(293,390),(321,385),(353,364),(363,342),(367,318),(394,298),(424,285),(446,278),(447,308),(425,354),(386,382),(350,421),(328,460),(306,489),(286,516),(263,520),(248,512),(221,510),(207,495),(204,482),(177,479)]
OFFSHORE_KNOB=[(59,534),(71,518),(91,514),(107,527),(104,539),(90,550),(69,548)]


def signed(ring,u,v):
    p=Polygon(ring); assert p.is_valid
    return distance(p.boundary,points(u,v))*np.where(contains_xy(p,u,v),1.,-1.)


def field(u,v):
    a=signed(RIB_SW,u,v);b=signed(RIB_NE,u,v);c=signed(SHORE_NE,u,v);d=signed(SHORE_SW,u,v); e=signed(OFFSHORE_KNOB,u,v)
    return a,b,c,d,e,signed(SAND,u,v)


def geo():
    index=json.loads((WORLD/'world_index.json').read_text())
    picked=[t for t in index['chunks'] if abs(t['center_world_xz'][0]+12008)<650 and abs(t['center_world_xz'][1]+350)<650]
    lo_x=min(t['center_world_xz'][0] for t in picked)-250.; lo_z=min(t['center_world_xz'][1] for t in picked)-250.
    hi_x=max(t['center_world_xz'][0] for t in picked)+250.; hi_z=max(t['center_world_xz'][1] for t in picked)+250.
    X,Z=np.meshgrid(np.arange(lo_x,hi_x+5.,5.),np.arange(lo_z,hi_z+5.,5.)); H=np.full(X.shape,np.nan,dtype='<f4'); tiles=[]
    for t in picked:
        p=WORLD/t['dir']/'terrain_mesh.bin'; raw=subprocess.check_output(['git','show',f'{BASE}:{p.relative_to(ROOT)}'],cwd=ROOT)
        assert struct.unpack_from('<4sIII',raw)==(b'GTAT',1,101,101)
        f=np.frombuffer(raw,'<f4',offset=16).reshape(2,101,101,3).copy(); ox,oz=(np.asarray(t['center_world_xz'])-250-[lo_x,lo_z]).astype(int)//5
        sl=np.s_[oz:oz+101,ox:ox+101];H[sl]=f[0,:,:,1];tiles.append((p,raw[:16],sl,f,t))
    old=H.copy(); u=(X-BOUND[0])*700/560;v=(Z-BOUND[1])*700/560
    a,b,c,d,e,s=field(u,v)
    # Smooth only the dry pocket and water toe. The diagonally tilted beds
    # are part of the headland and aren't turned into a single sand plane.
    good=np.isfinite(H); blur=gaussian_filter(np.where(good,H,0.),1.)/np.maximum(gaussian_filter(good.astype(float),1.),1e-6)
    f=smooth(-9,9,s)*(1.-smooth(-7,6,np.maximum(a,b)))*(1.-smooth(1.3,3.9,H)); H[good]+=np.clip((blur-H)*f,-.85,.85)[good];
    # Distinct exposed offshore block visible in PNOA and at ground level.
    support=e>-9.; rise=np.where(e>=0,.13+e*.39,-.16+e*.48)
    H[good&support]=np.maximum(H,rise)[good&support]
    changed=good&(abs(H-old)>.006); H[good&~changed]=old[good&~changed]
    assert changed.sum()>40 and not np.any(changed[[0,-1]]) and not np.any(changed[:,[0,-1]])
    write_terrain([t[:4] for t in tiles],old,H)
    print('local shore edited vertices',int(changed.sum()))
    # Remove inferred trees on exposed rock and sand only, using the native
    # canopy records. Far/near forest outside the outlined cove stays intact.
    count=0
    for _,_,_,_,t in tiles:
        p=WORLD/t['dir']/'terrain_canopy.bin'
        if not p.exists(): continue
        raw=subprocess.check_output(['git','show',f'{BASE}:{p.relative_to(ROOT)}'],cwd=ROOT)
        magic,n=struct.unpack_from('<4sI',raw); assert magic==b'GTAV'
        v=np.frombuffer(raw,'<f4',offset=8).reshape(n,6)
        x,z=t['center_world_xz']; ds=field((x+v[:,0]-BOUND[0])*1.25,(z+v[:,2]-BOUND[1])*1.25)
        keep=np.maximum.reduce(ds)<-7.
        if not np.all(keep):
            count+=int((~keep).sum()); p.write_bytes(struct.pack('<4sI',magic,int(keep.sum()))+v[keep].tobytes())
    print('Unsubstantiated coastal trees removed:',count)


def material():
    u,v=np.meshgrid((np.arange(420)+.5)*700/420,(np.arange(420)+.5)*700/420)
    a,b,c,d,e,s=field(u,v)
    limestone=smooth(-5.,5.,np.maximum.reduce([a,b,c,d,e]));sand=smooth(-8.,9.,s)*(1.-limestone)
    cobbles=smooth(-2.,15.,np.maximum(15.-abs(a),16.-abs(b)))*sand
    raw=np.rint(255*np.stack((sand,cobbles,limestone),axis=-1)).astype('uint8')
    Image.fromarray(raw).save(ROOT/'game/pilot_coastal_materials/atlas-madero.png',optimize=True)

if __name__=='__main__':
    geo(); material()
