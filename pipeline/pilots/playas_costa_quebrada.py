"""Site-specific changes to native coastal terrain, for the 5 m mesh and collision."""
import argparse
import json
import struct
import subprocess

import numpy as np
import rasterio
from PIL import Image

from madero import ROOT, WORLD, signed
from playas_liencres import smooth, write_terrain


def baseline(base,p):
    return subprocess.check_output(['git','show',f'{base}:{p.relative_to(ROOT)}'],cwd=ROOT)


def terrain(base,origin,size,transform):
    index=json.loads((WORLD/'world_index.json').read_text())
    rows=[r for r in index['chunks'] if all(a+size+18>=c-250 and a-18<=c+250 for a,c in zip(origin,r['center_world_xz']))]
    lo=np.min([r['center_world_xz'] for r in rows],axis=0)-250
    hi=np.max([r['center_world_xz'] for r in rows],axis=0)+250
    X,Z=np.meshgrid(np.arange(lo[0],hi[0]+5,5),np.arange(lo[1],hi[1]+5,5));H=np.full(X.shape,np.nan,dtype='<f4');tiles=[]
    for row in rows:
        p=WORLD/row['dir']/'terrain_mesh.bin';raw=baseline(base,p)
        assert struct.unpack_from('<4sIII',raw)==(b'GTAT',1,101,101)
        a=np.frombuffer(raw,'<f4',offset=16).reshape(2,101,101,3).copy();x,z=(np.asarray(row['center_world_xz'])-250-lo).astype(int)//5
        sl=np.s_[z:z+101,x:x+101];shared=np.isfinite(H[sl]);assert np.allclose(a[0,:,:,1][shared],H[sl][shared],atol=.001)
        H[sl]=a[0,:,:,1];tiles.append((p,raw[:16],sl,a))
    new=transform(X,Z,H.copy())
    change=np.isfinite(H)&(abs(new-H)>.009);new[~change]=H[~change]
    assert change.any() and not np.any(change[[0,-1]]) and not np.any(change[:,[0,-1]])
    write_terrain(tiles,H,new)
    print('Native terrain nodes adjusted:',change.sum())


def restore_outcrop(X,Z,H,sd,fade=1.):
    """Restore exposed rock only where a traced ortho polygon agrees with MDT05."""
    keep=(sd>-8.)&np.isfinite(H); idx=np.where(keep)
    with rasterio.open(ROOT/'datos_reales/comun/mdt05_continuo.tif') as dtm:
        dtm_heights=np.array([r[0] for r in dtm.sample(zip(435192.+X[idx],4812440.-Z[idx]))])
    toe=np.where(dtm_heights>0,dtm_heights,-.3-np.abs(sd[idx])*.33)
    H[idx]+=np.maximum(0.,toe-H[idx])*(fade if np.isscalar(fade) else fade[idx])


def canopy(base,origin,size,polys):
    index=json.loads((WORLD/'world_index.json').read_text());removed=0
    for row in index['chunks']:
        cx,cz=row['center_world_xz']
        if not all(k+size>=c-250 and k<=c+250 for k,c in zip(origin,(cx,cz))):continue
        p=WORLD/row['dir']/'terrain_canopy.bin'
        if not p.is_file():continue
        raw=baseline(base,p);magic,n=struct.unpack_from('<4sI',raw);assert magic==b'GTAV'
        old=np.frombuffer(raw,'<f4',offset=8).reshape(n,6); u=(cx+old[:,0]-origin[0])*700/size;v=(cz+old[:,2]-origin[1])*700/size
        gone=np.maximum.reduce([signed(r,u,v) for r in polys])>0
        if gone.any():
            p.write_bytes(struct.pack('<4sI',magic,n-int(gone.sum()))+old[~gone].tobytes());removed+=int(gone.sum())
    print('Removed unsubstantiated canopy records:',removed)


def paint(base,origin,size,masks):
    """Add local sand/rock/foam to the existing shared atlas. Preserve untouched texels."""
    path=ROOT/'game/pilot_coastal_materials/costa-mapa'; origin_x,origin_z=origin
    for row in range(int((origin_z+4060-6)//500),int((origin_z+size+4066)//500)+1):
        for col in range(int((origin_x+14692-6)//500),int((origin_x+size+14698)//500)+1):
            x=-14692+col*500+np.arange(512)-5.5;z=-4060+row*500+np.arange(512)-5.5
            u,v=np.meshgrid((x-origin_x)*700/size,(z-origin_z)*700/size)
            rock,sand,foam=masks(u,v)
            changed=np.maximum.reduce([rock,sand,foam])>.002
            if not changed.any(): continue
            file=path/f'{col:02d}_{row:02d}.png'
            if file.is_file():
                from io import BytesIO
                old=np.array(Image.open(BytesIO(baseline(base,file))).convert('RGBA'))
            else:
                old=np.zeros((512,512,4),dtype='uint8')
            add=np.rint(np.stack([rock,foam,sand],axis=-1)*255).astype('uint8')
            old[:,:,1:]=np.maximum(old[:,:,1:],add)
            Image.fromarray(old).save(file,optimize=True)


def cerrias(base):
    o=(-11302.,-1300.); w=785.
    uv=lambda rings:[(u*740/785,(v*740+31500)/785) for u,v in rings]
    west=uv([(93,2),(104,-8),(123,-12),(134,-3),(137,15),(131,27),(112,33),(98,25)])
    east=uv([(164,76),(176,69),(189,71),(199,79),(202,92),(194,103),(180,110),(172,99)])
    def changes(x,z,h):
        u=(x-o[0])*700/w;v=(z-o[1])*700/w
        restore_outcrop(x,z,h,np.maximum(signed(west,u,v),signed(east,u,v)))
        return h
    terrain(base,o,w,changes)
    def masks(u,v):
        sd=np.maximum(signed(west,u,v),signed(east,u,v))
        return smooth(-6,5,sd),np.zeros_like(u),smooth(-10,-4,sd)*(1-smooth(1,5,sd))*.66
    paint(base,o,w,masks)
    canopy(base,o,w,[uv([(334,240),(366,234),(377,254),(371,282),(341,285),(328,265)])])


def portio(base):
    """Restore the Urros de Liencres offshore rock groups; the beach already matches MDT05."""
    o=(-10769.,-1500.); w=760.
    mayor=[(37,150),(44,128),(60,122),(85,124),(100,132),(112,150),(112,175),(105,192),(88,202),(65,205),(48,196),(38,178)]
    menor=[(128,150),(135,133),(150,128),(168,132),(182,142),(186,155),(180,170),(165,180),(145,182),(130,172)]
    ne=[(580,55),(588,38),(605,30),(625,30),(645,40),(650,58),(645,75),(630,88),(610,92),(592,85),(582,72)]
    def changes(x,z,h):
        u=(x-o[0])*700/w;v=(z-o[1])*700/w
        sd=np.maximum(np.maximum(signed(mayor,u,v),signed(menor,u,v)),signed(ne,u,v))
        restore_outcrop(x,z,h,sd)
        return h
    terrain(base,o,w,changes)
    def masks(u,v):
        sd=np.maximum(np.maximum(signed(mayor,u,v),signed(menor,u,v)),signed(ne,u,v))
        return smooth(-6,5,sd),np.zeros_like(u),smooth(-10,-4,sd)*(1-smooth(1,5,sd))*.66
    paint(base,o,w,masks)


def arnia(base):
    """Restore the offshore island and raised west abrasion platform; the beach already matches MDT05."""
    o=(-9873.,-2055.); w=1000.
    island=[(306,215),(312,202),(325,196),(340,200),(348,212),(344,226),(332,236),(318,234),(308,226)]
    platform=[(135,470),(150,455),(180,448),(220,446),(260,438),(300,425),(350,408),(395,398),(408,415),(405,445),(395,468),(350,460),(300,455),(260,462),(220,468),(180,478),(150,485),(135,480)]
    ne_foam=[(530,250),(540,244),(552,248),(556,258),(548,266),(535,264)]
    def changes(x,z,h):
        u=(x-o[0])*700/w;v=(z-o[1])*700/w
        sd=np.maximum(signed(island,u,v),signed(platform,u,v))
        restore_outcrop(x,z,h,sd)
        return h
    terrain(base,o,w,changes)
    def masks(u,v):
        sd=np.maximum(signed(island,u,v),signed(platform,u,v))
        foam=smooth(-10,-4,sd)*(1-smooth(1,5,sd))*.66
        sd_ne=signed(ne_foam,u,v)
        foam=np.maximum(foam,smooth(-4,0,sd_ne)*(1-smooth(0,5,sd_ne))*.6)
        return smooth(-6,5,sd),np.zeros_like(u),foam
    paint(base,o,w,masks)


OSM_APRON=[(356.3, 295.6), (374.5, 295.3), (390.8, 290.7), (390.7, 291.0), (390.6, 291.2), (390.5, 291.5), (390.4, 291.9), (390.4, 292.2), (390.3, 293.5), (390.5, 294.9), (391.0, 296.1), (391.5, 297.4), (392.1, 298.6), (392.5, 299.6), (393.0, 300.5), (393.5, 301.5), (394.0, 302.4), (394.5, 303.3), (395.0, 304.0), (395.5, 304.7), (396.0, 305.5), (396.4, 306.2), (396.8, 307.0), (397.1, 307.7), (397.4, 308.5), (397.6, 309.3), (397.8, 310.1), (397.8, 310.9), (397.8, 311.3), (397.8, 311.7), (397.7, 312.2), (397.6, 312.6), (397.6, 313.0), (397.6, 313.4), (397.5, 313.8), (397.5, 314.3), (397.5, 314.7), (397.6, 315.1), (397.7, 315.4), (397.8, 315.8), (398.0, 316.2), (398.2, 316.5), (398.5, 316.7), (398.7, 316.8), (399.0, 316.9), (399.3, 316.9), (399.6, 317.0), (399.9, 316.9), (400.2, 316.8), (400.4, 316.6), (400.7, 316.4), (400.9, 316.2), (401.2, 316.0), (401.6, 315.7), (402.1, 315.4), (402.6, 315.1), (403.1, 314.8), (403.6, 314.6), (404.6, 314.3), (405.7, 314.2), (406.8, 314.2), (407.8, 314.2), (408.8, 314.4), (410.0, 314.8), (411.1, 315.4), (412.2, 316.1), (413.3, 316.8), (414.2, 317.7), (415.0, 318.3), (415.8, 319.0), (416.5, 319.7), (417.1, 320.5), (417.6, 321.4), (417.9, 322.1), (418.0, 323.0), (418.1, 323.9), (418.1, 324.7), (418.0, 325.5), (417.7, 326.6), (417.2, 327.5), (416.5, 328.4), (415.7, 329.3), (414.9, 330.0), (413.9, 330.5), (412.8, 330.9), (411.6, 331.2), (410.5, 331.5), (409.5, 332.1), (408.6, 332.8), (407.8, 333.6), (407.1, 334.5), (406.4, 335.5), (405.7, 336.4), (404.8, 338.0), (404.0, 339.6), (403.4, 341.3), (402.8, 343.0), (402.3, 344.8), (402.1, 345.5), (401.9, 346.2), (401.7, 347.0), (401.6, 347.7), (401.4, 348.5), (401.2, 349.8), (400.9, 351.1), (400.6, 352.5), (400.4, 353.8), (400.3, 355.2), (400.1, 357.0), (400.1, 358.8), (400.1, 360.6), (400.3, 362.4), (400.5, 364.2), (401.1, 367.5), (401.9, 370.7), (403.0, 373.9), (404.4, 376.9), (406.2, 379.7), (407.0, 381.1), (407.8, 382.7), (408.7, 384.2), (409.8, 385.2), (411.2, 385.5), (398.2, 395.7), (396.2, 398.5), (393.4, 398.9), (392.2, 399.9), (390.7, 400.6), (388.5, 400.7), (385.3, 402.2), (384.4, 405.0), (382.7, 407.5), (380.6, 408.1), (378.1, 407.8), (377.4, 407.8), (374.7, 409.0), (371.5, 410.1), (368.2, 410.4), (364.4, 407.6), (362.9, 405.4), (360.2, 406.2), (359.1, 406.6), (357.3, 407.3), (356.2, 407.9), (355.0, 408.7), (353.8, 410.2), (351.6, 411.2), (349.3, 411.3), (347.6, 411.7), (344.7, 411.7), (342.6, 411.9), (340.8, 412.2), (337.9, 411.8), (334.5, 411.0), (331.1, 411.7), (330.2, 410.3), (329.6, 410.4), (329.1, 410.6), (328.5, 410.7), (328.0, 410.8), (327.4, 410.9), (325.6, 411.2), (323.3, 411.4), (321.0, 411.0), (317.9, 409.3), (315.7, 407.0), (314.2, 404.1), (313.4, 401.2), (313.5, 397.6), (314.9, 394.4), (316.8, 391.9), (318.4, 390.7), (319.5, 389.9), (319.6, 389.6), (319.7, 389.4), (319.7, 389.1), (319.8, 388.9), (319.8, 388.7), (319.8, 387.7), (319.5, 386.8), (319.1, 385.9), (318.7, 385.1), (318.4, 384.2), (318.5, 382.9), (318.9, 381.6), (319.1, 381.1), (319.3, 380.3), (319.8, 379.1), (320.1, 377.8), (320.2, 377.3), (320.3, 376.9), (320.4, 376.5), (320.4, 376.1), (320.4, 375.7), (320.3, 375.0), (320.0, 374.3), (319.6, 373.7), (319.2, 373.0), (318.8, 372.4), (318.0, 371.5), (317.2, 370.7), (316.3, 369.9), (315.3, 369.2), (314.3, 368.6), (312.9, 368.1), (311.3, 367.9), (309.6, 367.8), (308.0, 367.8), (306.4, 367.5), (304.7, 367.1), (303.1, 366.6), (301.4, 366.1), (299.8, 365.4), (299.1, 365.1), (298.2, 364.8), (296.8, 364.2), (295.5, 363.5), (294.1, 362.8), (293.4, 362.4), (292.8, 362.0), (291.5, 361.3), (290.5, 360.8), (289.5, 360.3), (289.0, 360.1), (288.5, 359.8), (287.6, 359.3), (286.7, 358.7), (285.9, 358.1), (285.1, 357.6), (284.4, 357.0), (283.7, 356.3), (283.1, 355.6), (282.7, 355.0), (282.4, 354.3), (282.1, 353.6), (281.9, 352.9), (281.7, 352.2), (281.7, 351.9), (281.7, 351.6), (281.7, 351.2), (281.7, 350.9), (281.8, 350.6), (282.0, 349.9), (291.0, 342.7), (290.0, 334.3), (292.7, 327.4), (295.2, 323.1), (292.8, 317.4), (294.4, 310.4), (296.5, 305.1), (300.4, 302.0), (303.8, 299.8), (310.3, 296.3), (320.8, 299.6), (331.5, 300.2), (335.6, 294.2), (341.7, 291.1), (350.1, 288.5), (356.3, 288.6), (357.3, 290.4), (356.3, 295.6)]

def sjdc(base):
    """San Juan de la Canal: terrain already matches MDT05; restore the sand apron texture."""
    o=(-7894.,-1835.); w=900.
    apron=OSM_APRON
    def masks(u,v):
        sd=signed(apron,u,v)
        return np.zeros_like(u),smooth(-4,6,sd),np.zeros_like(u)
    paint(base,o,w,masks)


def fortin(base):
    """El Fortín: restore the intertidal flat at the cove head; keep the outer inlet under water."""
    o=(-7894.,-1835.); w=900.
    flat=[(450,295),(470,292),(488,305),(490,330),(480,355),(462,365),(448,350),(444,320)]
    def changes(x,z,h):
        u=(x-o[0])*700/w;v=(z-o[1])*700/w
        restore_outcrop(x,z,h,signed(flat,u,v))
        return h
    terrain(base,o,w,changes)
    def masks(u,v):
        sd=signed(flat,u,v)
        return smooth(-6,5,sd),np.zeros_like(u),smooth(-10,-4,sd)*(1-smooth(1,5,sd))*.66
    paint(base,o,w,masks)


def pescador(base):
    """El Pescador: restore the rocky NW edge of the cove; cove sand and heights already match MDT05."""
    o=(-3200.,-2180.); w=700.
    rock=[(136,228),(142,208),(158,196),(180,193),(196,206),(192,228),(178,246),(156,252),(140,244)]
    def changes(x,z,h):
        u=(x-o[0])*700/w;v=(z-o[1])*700/w
        restore_outcrop(x,z,h,signed(rock,u,v))
        return h
    terrain(base,o,w,changes)
    def masks(u,v):
        sd=signed(rock,u,v)
        return smooth(-6,5,sd),np.zeros_like(u),smooth(-10,-4,sd)*(1-smooth(1,5,sd))*.66
    paint(base,o,w,masks)


def maruca(base):
    """La Maruca: restore the rock reef off the point; the beach strip already matches MDT05."""
    o=(-3200.,-2180.); w=700.
    reef=[(383,10),(400,5),(420,15),(435,18),(455,25),(460,45),(450,68),(435,70),(420,48),(400,32),(383,25)]
    def changes(x,z,h):
        u=(x-o[0])*700/w;v=(z-o[1])*700/w
        restore_outcrop(x,z,h,signed(reef,u,v))
        return h
    terrain(base,o,w,changes)
    def masks(u,v):
        sd=signed(reef,u,v)
        return smooth(-6,5,sd),np.zeros_like(u),smooth(-10,-4,sd)*(1-smooth(1,5,sd))*.66
    paint(base,o,w,masks)


def carabineros(base):
    """Recover the exposed ledge on the seaward side without filling the inlet."""
    o=(-2935.,-2400.); w=320.
    ledge=[(341,291),(356,279),(373,281),(381,301),(386,328),(379,348),(363,343),(355,327),(348,315)]
    def changes(x,z,h):
        restore_outcrop(x,z,h,signed(ledge,(x-o[0])*700/w,(z-o[1])*700/w))
        return h
    def masks(u,v):
        sd=signed(ledge,u,v)
        return smooth(-3,6,sd),np.zeros_like(u),smooth(-8,-2,sd)*(1-smooth(0,5,sd))*.48
    terrain(base,o,w,changes)
    paint(base,o,w,masks)


def banaperros(base):
    """Retain the shape of the pocket beach and break up its blanket sand."""
    o=(-2870.,-2360.); w=300.
    gravel=[(318,318),(314,329),(315,346),(320,360),(326,370),(341,373),(369,359),(374,346),(376,325),(369,330),(351,335),(337,328)]
    def masks(u,v):
        sd=signed(gravel,u,v)
        return smooth(-3,9,sd)*.87,np.zeros_like(u),np.zeros_like(u)
    paint(base,o,w,masks)


def rosamunda(base):
    """Recover the MDT-positive southern tongue and keep the sandy pocket."""
    o=(-2620.,-2575.); w=260.
    tongue=[(237,398),(251,381),(275,372),(292,368),(304,354),(313,361),(304,383),(283,404),(260,411),(232,409)]
    def changes(x,z,h):
        restore_outcrop(x,z,h,signed(tongue,(x-o[0])*700/w,(z-o[1])*700/w),fade=.86)
        return h
    def masks(u,v):
        sd=signed(tongue,u,v)
        return smooth(-2,7,sd),np.zeros_like(u),smooth(-9,-3,sd)*(1-smooth(-1,5,sd))*.37
    terrain(base,o,w,changes)
    paint(base,o,w,masks)


def bocal(base):
    """Draw rock flanks around the gravel pocket without raising the surf zone."""
    o=(-2180.,-3140.); w=450.
    north=[(221,148),(248,150),(251,182),(270,213),(292,251),(309,281),(293,299),(269,282),(248,264),(226,239),(218,209)]
    south=[(211,413),(233,409),(272,421),(291,438),(270,464),(240,466),(210,490),(155,507),(128,504),(151,471),(176,442)]
    gravel=[(261,306),(280,280),(304,296),(298,340),(317,348),(337,349),(346,369),(317,389),(285,414),(240,422),(256,386),(274,352),(280,331)]
    def masks(u,v):
        flanks=np.maximum(signed(north,u,v),signed(south,u,v))
        g=signed(gravel,u,v)
        return np.maximum(smooth(-6,9,flanks),smooth(-2,11,g)*.76),np.zeros_like(u),np.zeros_like(u)
    paint(base,o,w,masks)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('site',choices=['cerrias','portio','arnia','sjdc','fortin','pescador','maruca','carabineros','banaperros','rosamunda','bocal']);p.add_argument('--base',required=True);a=p.parse_args()
    globals()[a.site](a.base)
