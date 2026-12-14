"""Local recreation of the extant Aldama mill dam, not the former mill machinery.

IGN imagery sets the dam line. Field photographs set masonry, plank deck and
cross-braced rails. Access was reported closed on 11–12 Dec 2026. Barriers
represent that closure, not a survey of the precise temporary fencing.
"""
from __future__ import annotations
import json, math, struct
import numpy as np
from shapely.geometry import LineString
from shapely.ops import transform
from los_reginas import save
from mortera_iglesia import MATS, Mesh, glb
from monumento_incendio import texture
from naves_gamazo import ROOT, reference, patch, raw_group

BASE='bdfa7e4eebeb89594547d38d96a56ae8fbd3148c'
ASSET='molino_aldama'; ZONE='costa/'+ASSET
A=np.array([-3144.65,-1688.43]); B=np.array([-3204.52,-1695.40])
L=float(np.linalg.norm(B-A)); U=(B-A)/L; N=np.array([U[1],-U[0]])
MATS.update({k:(rgb,r,0,tx) for k,rgb,r,tx in (
 ('ma_stone','c7c2b6',.98,'stone'),('ma_dark','777471',.98,'stone'),
 ('ma_brick','a16f5c',.98,'brick'),('ma_deck','9f947a',.96,'timber'),
 ('ma_rail','c8c6b8',.95,'timber'),('ma_bar','8d9296',.75,None),
 ('ma_red','a73331',.93,None),('ma_white','f4eee2',.95,None),('ma_joint','76756a',.98,None),
)})

def spot(t,y,n=0.):
    x,z=U*t+N*n
    return (x,y,z)

def grade(t):
    return 4.39-.016*t

def prism(m,mat,t,w,y0,y1,n0,n1):
    v=[spot(t+s*w/2,y,n) for y in (y0,y1) for s,n in ((-1,n0),(1,n0),(1,n1),(-1,n1))]
    normal=((-0.,-1.,0.),(0.,1.,0.),(-N[0],0,-N[1]),(U[0],0,U[1]),(N[0],0,N[1]),(-U[0],0,-U[1]))
    for ids,d in zip(((0,1,2,3),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)),normal):
        m.face(mat,[v[i] for i in ids],normal=d)

def build():
    m,c=Mesh(),Mesh(); rng=np.random.default_rng(159)
    # Low rectangular water passages and one shallow brick arch at the east end.
    holes=[(1.1,3.5,1.54,3.13),(6.0,7.85,.98,2.56),(11.0,12.65,1.03,2.48),
           (16.,17.5,1.05,2.50),(21.2,22.55,1.10,2.40)]
    def htop(a,b,z,t):
        return z-.28+.28*math.sqrt(max(0.,1.-((2*t-a-b)/(b-a))**2)) if a<2 else z
    for lo,hi in zip([0]+[h[1] for h in holes],[h[0] for h in holes]+[L]):
        prism(c,'physics',(lo+hi)/2,hi-lo,-1.7,grade(hi)-.18,-1.48,1.48)
    keys=sorted({0.,L,*[s for a,b,_,_ in holes for s in (a,b)],*np.linspace(0,L,36)})
    for a,b in zip(keys,keys[1:]):
        t=(a+b)/2; h=next((r for r in holes if r[0]<t<r[1]),None)
        for j,y in enumerate(np.arange(-1.65,4.4,.42)):
            roof=min(grade(a),grade(b))-.16
            for low,high in ([(y,min(y+.405,roof))] if not h else
                             [(y,min(y+.405,h[2],roof)),(max(y,h[3]),min(y+.405,roof))]):
                if high-low>.014:
                    mat='ma_dark' if high<.8 else 'ma_stone'
                    edge=float(rng.uniform(1.45,1.495)); prism(m,mat,t,b-a-.014,low,high,-edge,edge)
        if h:
            a0,b0,bot,top=h; bot2=htop(a0,b0,top,t)
            prism(m,'ma_brick' if a0<2 else 'ma_dark',t,b-a,bot2,top+.085,-1.50,1.50)
    for a,b,bot,top in holes:
        prism(c,'physics',(a+b)/2,b-a,top,grade(b)-.16,-1.48,1.48)
        prism(m,'ma_dark',(a+b)/2,b-a,bot-.10,bot,-1.47,1.47)
    # Continuous coping, planks and deck collider, independent of the original footway profile.
    for i in range(math.ceil(L/.24)):
        a=i*.24; b=min(L,a+.24); t=(a+b)/2; top=grade(t)
        prism(m,'ma_deck',t,b-a-.006,top-.12,top,-1.16,1.16)
    for i in range(math.ceil(L/1.13)):
        a=i*1.13; b=min(L,a+1.13); t=(a+b)/2; top=grade(t)
        for side in (-1,1):
            prism(m,'ma_stone',t,b-a-.012,top-.25,top+.05,*sorted((side*1.12,side*1.51)))
    c.face('physics',[spot(0,grade(0),-1.48),spot(L,grade(L),-1.48),spot(L,grade(L),1.48),spot(0,grade(0),1.48)],normal=(0,1,0))
    for side in (-1,1):
        n=side*1.19
        for a,b in zip(np.linspace(.08,L-.08,32),np.linspace(.08,L-.08,32)[1:]):
            for y,w in ((.16,.076),(1.03,.113)):
                m.beam('ma_rail',spot(a,grade(a)+y,n),spot(b,grade(b)+y,n),w)
            for ya,yb in ((.18,.98),(.98,.18)):
                m.beam('ma_rail',spot(a+.06,grade(a)+ya,n),spot(b-.06,grade(b)+yb,n),.055)
            prism(m,'ma_rail',a,.10,grade(a),grade(a)+1.05,n-.061,n+.061)
        ns=sorted((n-.052,n+.052));
        for a,b in ((0.,L/2),(L/2,L)):
            prism(c,'physics',(a+b)/2,b-a,grade(b)-.075,grade(a)+1.05,*ns)
    # Short stone landing on the east bank, visible in IGN before the mill wall.
    # Follow it back to the existing approach instead of projecting the deck into the channel.
    for a,b,y0,y1 in ((-11.6,-9.1,4.28,4.35),(-9.1,-5.1,4.35,4.38),(-5.1,0.,4.38,grade(0))):
        n=1.40
        q=[spot(a,y0,-n),spot(b,y1,-n),spot(b,y1,n),spot(a,y0,n)]
        m.face('ma_stone',q,normal=(0,1,0)); c.face('physics',q,normal=(0,1,0))
        for side in (-1,1):
            x=side*n; h=2.0 if a>=-5.1 else 2.95
            for obj,mat in ((m,'ma_stone'),(c,'physics')):
                obj.face(mat,[spot(a,h,x),spot(b,h,x),spot(b,y1,x),spot(a,y0,x)],normal=(side*N[0],0,side*N[1]))
    # Temporary gate across each mouth. Not an open route in either direction.
    for t in (.48,L-.48):
        top=grade(t)
        for n in (-1.22,1.22):
            prism(m,'ma_bar',t,.14,top-.31,top+1.32,n-.065,n+.065)
        for y in (.24,1.15):
            prism(m,'ma_bar',t,.068,top+y-.035,top+y+.035,-1.245,1.245)
        for n in np.linspace(-1.12,1.12,15):
            prism(m,'ma_bar',t,.028,top+.25,top+1.14,n-.013,n+.013)
        for i in range(9):
            a=-1.17+.26*i
            prism(m,'ma_white' if i%2 else 'ma_red',t,.071,top+.79,top+.87,a,a+.26)
        # Contrasting no-entry disk on both faces of each barrier.
        for s in (-1,1):
            normal=(s*U[0],0,s*U[1]); m.disc('ma_red',spot(t+s*.045,top+.96),.205,normal,28)
            prism(m,'ma_white',t+s*.051,.006,top+.93,top+.99,-.145,.145)
        prism(c,'physics',t,.17,top-.48,top+1.32,-1.28,1.28)
    return m,c

def trim():
    chroot=ROOT/'data/processed/world/chunks'
    # Confine the binary cut to the 2.2 m original crossing corridor. Approaches
    # outside this corridor, all roads, terrain and water stay untouched.
    crossing=LineString([(-3133.965,-1684.384),(-3194.269,-1691.057)])
    cut=crossing.buffer(1.115,cap_style=2)
    edits=[]
    for cid in ('c_22_15','c_23_15'):
        chunk=chroot/cid; p=chunk/'pedestrian_mesh.bin'
        x,z=json.loads((chunk/'pedestrian_zones.json').read_text())['chunk_center_world_xz']
        from shapely.affinity import translate
        raw=reference(p,BASE); assert struct.unpack_from('<4sII',raw)==(b'GTAP',2,1)
        new,end,removed,added=patch(raw,12,(3,3,4),translate(cut,-x,-z))
        assert end==len(raw) and 0<removed<220,(cid,removed,added)
        orig,inds,_=raw_group(raw,12,(3,3,4)); regen,nids,newend=raw_group(new,0,(3,3,4))
        assert newend==len(new) and all(a.tobytes()==b[:len(a)].tobytes() for a,b in zip(orig,regen))
        print(cid,'original vertices retained',len(orig[0]),'faces trimmed',removed,'remnant triangles',added)
        edits.append((p,raw[:12]+new))
    return edits

def main():
    edits=trim(); m,c=build()
    d=ROOT/'assets/biblioteca/local'/ZONE/'modelos'; d.mkdir(parents=True,exist_ok=True)
    textures={k:texture(rgb,g,j,seed) for k,rgb,g,j,seed in (('stone',(172,165,151),55,16,1795),('brick',(170,111,86),36,12,1796),('timber',(171,163,137),24,9,1797))}
    cp=ROOT/'assets/biblioteca/catalogo/indice.json'; cat=json.loads(cp.read_text())
    for k,obj,tex in ((ASSET,m,textures),(ASSET+'_col',c,{})):
        p=d/(k+'.glb'); glb(p,obj,tex,k); cat['recursos']['modelos'][k]=str(p.relative_to(ROOT))
    save(cp,cat,1)
    ip=ROOT/'assets/mapa/indice_zonas.json'; idx=json.loads(ip.read_text())
    if ZONE not in idx['zonas']:idx['zonas'].append(ZONE);save(ip,idx)
    d=ROOT/'assets/mapa/zonas'/ZONE; d.mkdir(parents=True,exist_ok=True)
    save(d/'zona.json',dict(id=ZONE,nombre='Dique del Molino de Aldama',activa=True,version=1))
    save(d/'objetos.json',dict(items=[dict(id=ASSET,asset_id=ASSET,pos_xz=A.tolist(),snap_to_ground=False,is_building=True,collision_asset_id=ASSET+'_col',collision_layer=4)]))
    for p,data in edits:p.write_bytes(data)

if __name__=='__main__':main()
