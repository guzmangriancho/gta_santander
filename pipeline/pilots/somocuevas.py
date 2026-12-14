"""Two separate beaches, mapped against IGN PNOA and 5 m MDT05 in world metres."""
import argparse
import json
import struct
import subprocess

import numpy as np
import rasterio
from PIL import Image
from scipy.ndimage import gaussian_filter

from madero import ROOT, WORLD, signed
from playas_liencres import smooth, write_terrain

O=(-11913.,-1316.); W=640.
# 700 px north-up control frame. East/west refer to the actual bay, not the POI pin.
FORMS={
 'occidental':{
  'sand':[(263,406),(281,399),(301,396),(323,405),(341,424),(352,449),(351,471),(340,485),(320,493),(302,486),(292,455),(282,436)],
  'stone':[(44,437),(91,392),(117,380),(161,397),(172,360),(217,357),(230,337),(265,300),(311,302),(321,334),(306,356),(268,380),(238,394),(202,405),(170,439),(122,464),(71,490),(41,478)],
  'toe':[(111,487),(164,451),(195,430),(217,414),(251,404),(276,414),(291,441),(311,474),(309,500),(282,530),(241,559),(215,615),(186,695),(169,699),(199,583),(225,543),(256,503),(246,468),(229,432),(198,455),(157,478)],
  'islet':[(176,272),(187,250),(205,247),(215,258),(210,281),(192,293),(179,282)],
 },
 'oriental':{
  'sand':[(374,353),(397,347),(413,357),(423,378),(440,393),(481,404),(525,409),(582,403),(635,400),(699,393),(699,409),(653,416),(596,421),(549,433),(493,449),(449,450),(423,435),(405,407),(393,382)],
  'stone':[(276,201),(315,195),(351,202),(359,220),(362,244),(396,246),(429,255),(452,273),(468,302),(464,322),(448,341),(424,347),(403,356),(373,352),(358,340),(339,332),(326,316),(321,289),(325,269),(320,250),(294,248),(273,234)],
  'toe':[(416,439),(445,447),(490,440),(537,430),(589,418),(644,413),(699,407),(699,425),(653,430),(615,443),(565,450),(517,464),(476,472),(442,458)],
  'islet':[(468,257),(490,238),(525,238),(546,245),(554,263),(548,288),(521,302),(503,294),(490,280),(476,273)],
 }
}

def fields(key,u,v):
    return tuple(signed(poly,u,v) for poly in FORMS[key].values())


def terrain(key,base):
    index=json.loads((WORLD/'world_index.json').read_text())
    picked=[t for t in index['chunks'] if abs(t["center_world_xz"][0]+11593)<510. and abs(t['center_world_xz'][1]+996)<455.]
    lo=np.min([t['center_world_xz'] for t in picked],axis=0)-250
    hi=np.max([t['center_world_xz'] for t in picked],axis=0)+250
    X,Z=np.meshgrid(np.arange(lo[0],hi[0]+5.,5.),np.arange(lo[1],hi[1]+5.,5.))
    H=np.full(X.shape,np.nan,dtype='<f4'); tiles=[]
    for t in picked:
        p=WORLD/t['dir']/'terrain_mesh.bin';raw=subprocess.check_output(['git','show',f'{base}:{p.relative_to(ROOT)}'],cwd=ROOT)
        assert struct.unpack_from('<4sIII',raw)==(b'GTAT',1,101,101)
        f=np.frombuffer(raw,'<f4',offset=16).reshape(2,101,101,3).copy();ox,oz=(np.asarray(t['center_world_xz'])-250-lo).astype(int)//5
        sl=np.s_[oz:oz+101,ox:ox+101];H[sl]=f[0,:,:,1];tiles.append((p,raw[:16],sl,f))
    u=(X-O[0])*700/W;v=(Z-O[1])*700/W
    sand,rock,toe,islet=fields(key,u,v)
    good=np.isfinite(H);old=H.copy(); blur=gaussian_filter(np.where(good,H,0.),1.05)/np.maximum(gaussian_filter(good.astype(float),1.05),1e-6)
    fade=(1-smooth(660.,695.,u)); scrape=smooth(-7.,12.,sand)*(1-smooth(2.4,7.2,H))*(1-smooth(-6.,5.,rock))*fade
    H[good]+=np.clip((blur-H)*scrape,-1.35,1.35)[good]
    # Local brow, not a second terrain plane. The eastern bank alone has sand-backed dunes.
    if key=='oriental':
        brow=np.exp(-(((u-468)/34)**2+((v-438)/15)**2))*.95+np.exp(-(((u-552)/46)**2+((v-425)/12)**2))*.8
        H[good]+=np.where(good,brow*smooth(-9.,9.,sand)*smooth(.24,1.3,H)*fade,0.)[good]
    else:
        H[good]+=np.where(good, np.sin(u*.258+v*.155)*.35*smooth(-8,6,toe)*smooth(.15,1.1,H)*(1-smooth(3.2,7.2,H)),0.)[good]
    # MDT05 holds elevations on both detached rocks. Never interpolate over the channels.
    ix=np.argwhere((islet>-8.)&good)
    with rasterio.open(ROOT/'datos_reales/comun/mdt05_continuo.tif') as dtm:
        raw=np.asarray([r[0] for r in dtm.sample([(435192+x,4812440-z) for x,z in zip(X[tuple(ix.T)],Z[tuple(ix.T)])])]);
    island=tuple(ix.T); rim=islet[island]
    target=np.where(raw>0.,raw,-1.1+rim*.25)
    H[island]=np.maximum(H[island],target)
    changed=good&(abs(H-old)>.012)
    H[good&~changed]=old[good&~changed]
    assert 15<changed.sum()<1250 and not np.any(changed[[0,-1]]) and not np.any(changed[:,[0,-1]])
    write_terrain(tiles,old,H)
    print(key, 'local samples edited:',int(changed.sum()))


def material(key):
    u,v=np.meshgrid((np.arange(512)+.5)*700/512,(np.arange(512)+.5)*700/512)
    sand,rock,toe,islet=fields(key,u,v); fade=smooth(0.,23.,u)*smooth(0.,30.,v)*(1-smooth(658.,697.,u))*(1-smooth(668.,697.,v))
    solid=smooth(-5,5,np.maximum(rock,islet)); foot=smooth(-7,6,toe)*(1-solid)
    sand=smooth(-7,7,sand)*(1-solid)
    out=np.rint(255*np.stack((sand*fade,foot*fade,solid*fade),axis=-1)).astype('uint8')
    Image.fromarray(out).save(ROOT/f'game/pilot_coastal_materials/atlas-somocuevas-{key}.png',optimize=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('site',choices=FORMS);p.add_argument('--base',required=True,help='The parent commit of the chosen terrain pass');a=p.parse_args()
    terrain(a.site,a.base);material(a.site)
