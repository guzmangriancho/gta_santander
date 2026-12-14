"""Monumento al Incendio y su Reconstrucción, Jardines de Pereda (José Cobo, 1989).

PNOA gives the oval, axis and scatter on the existing grass. Interpret the
sculpted poses at game scale from the archive's street photos, not a scan.
"""
from __future__ import annotations

import json
import math

import numpy as np
from PIL import Image

from los_reginas import save
from mortera_iglesia import MATS, Mesh, glb, norm
from naves_gamazo import ROOT

ASSET = 'monumento_incendio'
ZONE = 'centro/' + ASSET
ORIGIN = (-369.35, 198.45)
Y = 4.13
STONE, PLINTH, JOINT, BRONZE, PATINA = 'mi_marble', 'mi_base', 'mi_joint', 'mi_bronze', 'mi_patina'
MATS.update({
    STONE: ('ebe7de', .88, 0, 'mi_stone'), PLINTH: ('dcd8ce', .95, 0, 'mi_stone'),
    JOINT: ('bbb8ad', .96, 0, None), BRONZE: ('4d554d', .63, .37, 'mi_bz'),
    PATINA: ('56635b', .72, .29, 'mi_bz'),
})
# Offsets measured at the bases (not the shadows), heights and poses approximate.
FIGURES = (
    (4.3, -2.28, 1.73, 116, 'coat', 'open'), (6.51, -3.75, 1.82, -12, 'plain', 'waist'),
    (5.92, -1.06, 1.69, -68, 'plain', 'side'), (5.67, 1.31, 1.75, 167, 'plain', 'still'),
    (9.19, -3.25, 1.76, 77, 'coat', 'side'), (9.59, -1.96, 1.66, -101, 'plain', 'still'),
    (11.05, -3.21, 1.79, -147, 'plain', 'open'),
)


def texture(base, sigma, waves, seed):
    rng = np.random.default_rng(seed)
    v, u = np.indices((256, 256)) / 256
    a = sigma*rng.normal(0, .55, u.shape) + waves*(.6*np.sin(2*np.pi*(4*u + v + .22*np.sin(2*np.pi*v))) + .4*np.sin(2*np.pi*(2*v-3*u)))
    return Image.fromarray(np.clip(np.array(base) + a[..., None], 0, 255).astype('uint8'))


def spin(p, angle):
    x, y, z = p
    co, si = math.cos(angle), math.sin(angle)
    return (x*co+z*si, y, z*co-x*si)


def skin(m, mat, rings, xf, n=12, ripple=.035, phase=0.):
    """Loft rings along a curved spine with varying elliptic cross-sections."""
    pts = []
    for i, (x, y, z, rx, rz) in enumerate(rings):
        axis = norm(np.subtract(rings[min(i+1, len(rings)-1)][:3], rings[max(i-1, 0)][:3]))
        u = norm(np.cross(axis, (0, 0, 1) if abs(axis[2]) < .9 else (1, 0, 0)))
        v = norm(np.cross(u, axis))
        row = []
        for j in range(n):
            a = 2*math.pi*j/n
            f = 1 + ripple*(math.sin(3*a + phase + i*.46) + .38*math.sin(7*a - i*.57))
            p = (x,y,z)+f*(math.cos(a)*rx*u+math.sin(a)*rz*v)
            row.append(xf(tuple(p)))
        pts.append(row)
    for i, (a, b) in enumerate(zip(pts, pts[1:])):
        ca, cb = np.mean(a, axis=0), np.mean(b, axis=0)
        for j in range(n):
            k = (j+1) % n
            normal = .25*np.add(np.add(a[j],a[k]),np.add(b[j],b[k]))-.5*(ca+cb)
            m.face(mat, [a[j],a[k],b[k]], normal=normal)
            m.face(mat, [a[j],b[k],b[j]], normal=normal)
    for r, other in ((pts[0], pts[1]), (pts[-1], pts[-2])):
        center = np.mean(r, axis=0)
        for j in range(n):
            m.face(mat, [center,r[j],r[(j+1)%n]], normal=center-np.mean(other,axis=0))


def limb(m, mat, way, xf, n=10, ripple=.04):
    skin(m, mat, [(*p,r,r*.88) for p,r in way], xf, n=n, ripple=ripple)


def person(m, mat, at, yaw, h, style, pose):
    def xf(p):
        q = spin(p, math.radians(yaw))
        return tuple(a+h*b for a,b in zip(at,q))

    cloak = style == 'coat'
    sway = .026 if pose in ('open','side') else -.016
    skin(m,mat,[(sway*.25,.42,0,.092,.058),(0,.49,0,.101,.075),(.012,.58,.005,.091,.060),
        (.022,.69,0,.112,.066),(sway,.79,-.014,.118,.062),(sway,.83,-.016,.072,.051),
        (sway,.866,-.008,.036,.035)],xf,n=14,ripple=.055)
    if cloak:
        skin(m,mat,[(0,.018,0,.124,.079),(-.011,.1,-.013,.113,.076),(-.015,.31,-.008,.113,.062),
             (0,.48,.001,.103,.073),(.016,.65,.001,.107,.066),(sway,.8,-.012,.122,.063)],xf,n=20,ripple=.13,phase=1.)
    else:
        for s in (-1,1):
            foot, knee = (.025,.015) if s==1 else (-.034,-.012)
            limb(m,mat,[((s*.067,.021,foot+.042),.038),((s*.067,.058,foot+.018),.033),((s*.067,.12,foot),.027),
                ((s*.058,.235,knee),.035),((s*.047,.34,0),.047),((s*.048,.48,0),.050)],xf)
    skin(m,mat,[(sway,.846,0,.025,.031),(sway,.884,.012,.042,.041),(sway,.924,.005,.048,.047),
        (sway,.962,-.004,.043,.043),(sway,.986,-.006,.028,.028),(sway,.994,-.006,.007,.006)],xf,n=14)
    # Nose and ears are part of the cast surface, without painted facial detail.
    limb(m,mat,[((sway,.906,.042),.01),((sway,.92,.052),.011),((sway,.942,.042),.007)],xf,n=7)
    for s in (-1,1):
        limb(m,mat,[((sway+s*.044,.905,.001),.008),((sway+s*.048,.927,-.004),.010)],xf,n=7)
    for s in (-1,1):
        elbow, wrist = (s*.127,.614,.016),(s*.123,.488,.047)
        if pose=='waist': elbow,wrist = (s*.141,.619,.087),(s*.037,.638,.132)
        if pose=='open' and s==1: elbow,wrist = (.157,.605,.063),(.168,.535,.156)
        if pose=='side' and s==-1: elbow,wrist = (-.159,.628,-.021),(-.177,.527,.009)
        a=np.array((s*.108+sway,.779,-.002)); b=np.array(elbow); c=np.array(wrist)
        d=c+(c-b)/np.linalg.norm(c-b)*.06
        limb(m,mat,[(a,.039),((a+b)*.51,.033),(b,.027),((b+c)*.5,.024),(c,.016),((c+d)*.5,.020),(d,.012)],xf)


def model():
    m, c = Mesh(), Mesh()
    ax = math.radians(31)
    def oval(t, y, a, b): return spin((a*math.cos(t),Y+y,b*math.sin(t)),ax)
    for i in range(52):
        a,b = 2*math.pi*i/52,2*math.pi*(i+1)/52
        for mesh,mat,f in ((m,PLINTH,.035),(c,'physics',0)):
            k = JOINT if mesh is m else mat
            for t0,t1,ml,offset in ((a,a+f,k,0),(a+f,b-f,mat,0),(b-f,b,k,0)) if f else ((a,b,mat,0),):
                lower = [oval(t,-.06,2.69+offset,1.53+offset) for t in (t0,t1)]
                upper = [oval(t,2.06,2.63+offset,1.48+offset) for t in (t0,t1)]
                mid = (t0+t1)/2
                mesh.face(ml,[*lower,*upper[::-1]],normal=spin((math.cos(mid),0,math.sin(mid)),ax))
            mesh.face(mat,[(0,Y+2.06,0),oval(a,2.06,2.63,1.48),oval(b,2.06,2.63,1.48)],normal=(0,1,0))
    # The tall back figure and the adjacent intertwined low-relief mass are a single marble composition.
    def marble(p):
        x,y,z=spin(p,ax+math.pi*.28)
        return (x,y+Y+2.06,z)
    skin(m,STONE,[(0,.02,0,1.33,.88),(-.10,.39,.01,1.38,.77),(.10,.75,-.13,1.45,.68),
        (.11,1.01,-.20,1.18,.51),(-.12,1.39,-.29,.96,.46)],marble,n=26,ripple=.125)
    skin(m,STONE,[(-.29,.47,-.28,.50,.45),(-.28,1.13,-.35,.42,.31),(-.47,1.99,-.38,.32,.29),
        (-.54,2.60,-.42,.35,.26),(-.48,3.05,-.39,.32,.23),(-.48,3.24,-.38,.20,.14)],marble,n=17,ripple=.15)
    for s in (-1,1):
        limb(m,STONE,[((-.55+s*.19,2.6,-.38),.16),((-.49+s*.28,3.09,-.39),.138),
             ((-.51+s*.24,3.38,-.37),.11),((-.48+s*.16,3.47,-.36),.062)],marble,n=12,ripple=.16)
    limb(m,STONE,[((-.52,2.96,-.22),.12),((-.50,3.13,-.19),.165),((-.52,3.31,-.21),.11)],marble,n=12)
    def left(p): return marble((p[0]-1.27,p[1]+.025,p[2]+.28))
    skin(m,STONE,[(-.08,0,.06,.27,.31),(-.14,.5,.10,.25,.23),(-.12,.95,.07,.26,.24),(0,1.42,.03,.29,.22),(.03,1.75,.04,.22,.21)],left,n=16,ripple=.12)
    limb(m,STONE,[((.02,1.72,.042),.14),((.08,1.93,.071),.21),((.06,2.09,.043),.15)],left,n=12,ripple=.12)
    limb(m,STONE,[((-.19,1.62,.01),.139),((-.13,1.42,.25),.146),((.15,1.58,.32),.102),((.23,1.71,.19),.089)],left,n=12)
    for ridge in (
        [((-.92,.16,.48),.36),((-.42,.34,.71),.45),((.00,.76,.67),.45),((.18,1.07,.66),.29),((.14,1.28,.62),.24)],
        [((.8,.1,.09),.45),((1.08,.47,.11),.39),((.98,.91,.18),.43),((1.06,1.27,.16),.39),((.91,1.74,.09),.30),((.91,2.02,.14),.24)],
        [((.67,1.75,.06),.24),((.70,2.03,.22),.28),((.70,2.28,.20),.25),((.62,2.51,.08),.12)],
        [((.68,1.63,.18),.27),((1.10,1.67,.34),.23),((1.06,1.87,.41),.16),((.86,2.05,.38),.11)],
        [((-.41,.59,.69),.27),((.02,.53,.90),.29),((.40,.60,.84),.28),((.64,.86,.70),.18)],
    ):
        limb(m,STONE,ridge,marble,n=16,ripple=.15)
    # Low exposed flutes run into the base rather than reading as separate pieces.
    for i in range(9):
        x = (-.96+i*.218)
        limb(m,STONE,[((x,.06,.69),.085),((x+.075,.38,.77),.079),((x+.15,.70,.72),.054)],marble,n=9,ripple=.11)
    # Collision on the plinth and just the occupied volume of each person, leaving the grass walkable.
    for i,(x,z,h,a,style,pose) in enumerate(FIGURES):
        person(m,PATINA if i in (0,4,6) else BRONZE,(x,Y-.012,z),a,h,style,pose)
        c.cylinder('physics',(x,Y-.045,z),.205 if style=='coat' else .181,h*.98,10)
    return m,c


def main():
    m,c = model()
    out = ROOT/'assets/biblioteca/local'/ZONE/'modelos'; out.mkdir(parents=True,exist_ok=True)
    cp = ROOT/'assets/biblioteca/catalogo/indice.json'; cat=json.loads(cp.read_text())
    images={'mi_stone':texture((237,235,230),5,7,1941),'mi_bz':texture((221,228,222),16,12,1989)}
    for key,mesh,t in ((ASSET,m,images),(ASSET+'_col',c,{})):
        assert all(np.isfinite(v).all() for v in mesh.b.values())
        path=out/(key+'.glb'); glb(path,mesh,t,key)
        cat['recursos']['modelos'][key]=str(path.relative_to(ROOT))
    save(cp,cat,1)
    ip=ROOT/'assets/mapa/indice_zonas.json'; idx=json.loads(ip.read_text())
    if ZONE not in idx['zonas']: idx['zonas'].append(ZONE); save(ip,idx)
    zp=ROOT/'assets/mapa/zonas'/ZONE; zp.mkdir(parents=True,exist_ok=True)
    save(zp/'zona.json',dict(id=ZONE,nombre='Monumento al Incendio y su Reconstrucción',activa=True,version=1))
    save(zp/'objetos.json',dict(items=[dict(id=ASSET,asset_id=ASSET,pos_xz=list(ORIGIN),rot_deg=0,
         snap_to_ground=False,collision_asset_id=ASSET+'_col',collision_layer=4)]))
    print('Installed',ASSET,ORIGIN,len(FIGURES),'bronzes')


if __name__ == '__main__':
    main()
