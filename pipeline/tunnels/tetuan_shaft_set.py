"""Build the standalone modern Sardinero shaft for Santander Stories.

Interior pile tangent diameter 10.80 m. Shaft floor-to-rim 11.00 m.
The shaft model is in editable LOCAL metres around the measured-size ring;
site position, grade, wing geometry and set join lengths are not a survey.
"""
import argparse
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from shapely.geometry import Polygon

from .build import Model, save
from .geometry import triangles
from .mesh_io import GLB
from .tetuan_identity import UV_STONE, arch_details, box, texture

R = 5.4
HEIGHT = 11.
PILE_R = .248
FILM = Path('fuentes_assets/santander_stories/tetuan')
STONE = (.55,.49,.38)
UP = np.array([0.,1.,0.])


def theta_v(angle, r, y):
    return np.array([r*np.sin(angle),y,r*np.cos(angle)])


def tube(m,name,a,b,r,col,n=9):
    axis=b-a; axis/=np.linalg.norm(axis); maybe=np.array([1.,0,0]) if abs(axis[0])<.7 else UP
    u=np.cross(axis,maybe);u/=np.linalg.norm(u);v=np.cross(axis,u)
    ring=[r*(u*np.cos(t)+v*np.sin(t)) for t in np.linspace(0,2*np.pi,n+1)]
    for i,j in zip(ring,ring[1:]):
        m.quad(name,a+i,b+i,b+j,a+j,(i+j)*.5,col)
        m.face(name,[a,a+i,a+j],-axis,col);m.face(name,[b,b+i,b+j],axis,col)


def open_zone(p):
    return abs(p[0])< (2.24 if p[2]<0 else 2.52)


def plane(m, name, a, b, c, d, rgb):
    m.quad(name,np.array(a),np.array(b),np.array(c),np.array(d),UP,rgb)


def model(root):
    m=Model([0.,0.]); bottom=0.
    ang=np.linspace(-np.pi,np.pi,257)
    for k,(a,b) in enumerate(zip(ang,ang[1:])):
        m.face('plaza_de_hormigon',[np.array([0,bottom,0]),theta_v(a,R+.08,bottom),theta_v(b,R+.08,bottom)],UP,(.45,.43,.39))
        m.quad('anillo_superior',theta_v(a,R-.025,HEIGHT),theta_v(b,R-.025,HEIGHT),theta_v(b,R+.51,HEIGHT),theta_v(a,R+.51,HEIGHT),UP,(.53,.49,.42))
        m.quad('anillo_superior',theta_v(a,R-.025,HEIGHT-.19),theta_v(b,R-.025,HEIGHT-.19),theta_v(b,R-.025,HEIGHT),theta_v(a,R-.025,HEIGHT),-theta_v((a+b)*.5,1.,0),(.53,.49,.42))
        # The already-modern circular opening has a slim vertical railing.
        if k%2==0:
            g=theta_v(a,R+.22,HEIGHT+.025);t=g+UP*1.10;tube(m,'barandilla',g,t,.013,(.10,.112,.119),6)
            rail=g+UP*1.10;end=theta_v(ang[k+2],R+.22,HEIGHT+1.125);tube(m,'pasamanos',rail,end,.024,(.12,.13,.14),7)
    # A circular nest of secant piles. The inset visible pile face is tangent
    # to R=5.40 m at each centre; the valleys between pile faces sit farther out.
    piles=76; angles=np.linspace(-np.pi,np.pi,piles,endpoint=False)
    for k,angle in enumerate(angles):
        p=theta_v(angle,R+PILE_R,0.)
        keep_above=(4.25 if p[2]<0 else 3.42) if open_zone(p) else .06
        seed=(k*37)%97; gray=.34+seed*.0017
        n=16; span=np.linspace(0,2*np.pi,n+1)
        for j,(aa,bb) in enumerate(zip(span,span[1:])):
            t=theta_v(aa+angle,PILE_R,0.); q=theta_v(bb+angle,PILE_R,0.); dt=(t+q)*.5
            lo=p+t+UP*keep_above; lq=p+q+UP*keep_above
            # Each long rib keeps large-scale concrete tones subtle, with a
            # darker base and broken rings rather than painted stripes.
            stops=np.unique([keep_above,*[i for i in (1.25,3.05,5.6,8.2) if i>keep_above],HEIGHT+.005])
            for y0,y1 in zip(stops,stops[1:]):
                gray2=gray*(.83 if y0<1.3 else .96 if y0<3.1 else 1.0)+(j*7%9)*.0032
                m.quad(f'pilotes_{(k+j)%9}_{int(y0<1.3)}',lo+UP*(y0-keep_above),lq+UP*(y0-keep_above),lq+UP*(y1-keep_above),lo+UP*(y1-keep_above),dt,(gray2,gray2*.94,gray2*.81))
    # Modern retaining apron/gabion base: two short curved side walls, with
    # interrupted buttresses where the photographed fronts meet the shaft.
    for a,b in zip(ang,ang[1:]):
        mid=theta_v((a+b)*.5,R,0.);
        if abs(mid[0])<2.45:continue
        lo,hi=theta_v(a,R-.17,.02),theta_v(b,R-.17,.02)
        m.quad('zocalo_piedra',lo,hi,hi+UP*.69,lo+UP*.69,-mid,(.30,.28,.24))
        m.quad('remate_zocalo',lo+UP*.69,hi+UP*.69,theta_v(b,R,.71),theta_v(a,R,.71),UP,(.35,.33,.28))
    # Historic portal at one end of the cylinder. Placed on the set axis, not
    # on a surveyed geographic coordinate. Original segment continues behind.
    z=-4.95; width=1.90; spring=1.90; rise=1.55
    facade_pts=np.c_[width*np.cos(np.linspace(np.pi,0,45)),spring+rise*np.sin(np.linspace(np.pi,0,45))]
    ring=[(-2.82,.016),(-width,.016),*map(tuple,facade_pts),(width,.016),(2.82,.016),(2.82,4.46),(-2.82,4.46)]
    for tri in triangles(Polygon(ring)):
        m.face('frente_original',[(x,y,z) for x,y in tri],[0,0,1],STONE)
    # Close door jambs, intrados and floor into the original route.
    for xx in (-width,width):
        m.quad('hastial_original',[xx,.013,z],[xx,.013,-13.6],[xx,spring,-13.6],[xx,spring,z],[-np.sign(xx),0,0],STONE)
    for j,k in zip(facade_pts,facade_pts[1:]):
        A=np.r_[j,z];B=np.r_[j,-13.6];C=np.r_[k,-13.6];D=np.r_[k,z]
        m.quad('boveda_original',A,B,C,D,[0,-1,0],STONE)
    plane(m,'suelo_original',[-width,.013,z],[width,.013,z],[width,.013,-13.62],[-width,.013,-13.62],(.40,.375,.335))
    m.quad('negro_fondo_original',[-width,.01,-13.62],[width,.01,-13.62],[width,3.48,-13.62],[-width,3.48,-13.62],[0,0,1],(.047,.040,.034))
    class LocalAxis:
        width=1.90; height=3.45
        @staticmethod
        def center(_):return np.array([0.,.013,z])
        @staticmethod
        def basis(_):return np.array([0.,0.,1.]),np.array([1.,0.,0.])
    arch_details(m,LocalAxis(),0.,1, radius=width)
    for y in [3.70,4.40]:
        A=np.array([-2.86,y,z+.05]);B=np.array([2.86,y,z+.05]); extension=np.array([0,0,-.21]);box(m,'imposta_original',A,B,B+extension,A+extension,.10,(.62,.56,.45))
    for sign in [-1,1]:
        fr=np.array([2.77*sign,.016,z+.015]); ex=np.array([3.20*sign,.016,z+.32]); b=np.array([3.20*sign,.016,z+.08]);a=np.array([2.77*sign,.016,z-.23]);box(m,'contrafuertes',fr,ex,b,a,4.44,STONE)
    # Opposite opening: the concrete visitor gallery, never used to represent
    # 1900. Only 12 m beyond the threshold are built as an in-shot return.
    z=4.87; end=16.9; half=2.39; head=3.28; rgb=(.45,.43,.38)
    plane(m,'plaza_de_hormigon',[-half,0,z],[half,0,z],[half,0,end],[-half,0,end],(.45,.43,.39))
    m.quad('galeria_cubierta',[-half,head,z],[-half,head,end],[half,head,end],[half,head,z],[0,-1,0],rgb)
    for side in [-1,1]:
        x=side*half
        A=np.array([x,.014,z-.16]); B=np.array([side*2.83,.014,z-.16]); C=B+[0,0,.38]; D=A+[0,0,.38]
        box(m,'jambas_galeria',A,B,C,D,3.8,rgb)
        m.quad('galeria_costado',[x,.013,z],[x,.013,end],[x,head,end],[x,head,z],[-side,0,0],rgb)
        m.quad('galeria_zocalo',[x-side*.025,.015,z],[x-side*.025,.015,end],[x-side*.025,.82,end],[x-side*.025,.82,z],[-side,0,0],(.18,.19,.18))
        for k in np.arange(z+.25,end,2.1):
            xx=x-side*.048
            m.quad('galeria_pilotos',[xx,2.70,k],[xx,2.70,k+.25],[xx,2.79,k+.25],[xx,2.79,k],[-side,0,0],(.65,.54,.33),[.31,.25,.14])
    m.quad('galeria_dintel',[-2.71,head,z],[2.71,head,z],[2.71,3.82,z],[-2.71,3.82,z],[0,0,-1],rgb)
    m.quad('galeria_fondo',[-half,0,end],[half,0,end],[half,head,end],[-half,head,end],[0,0,-1],(.085,.079,.071))
    # Surround to keep the outer rim readable in an aerial frame. This is a
    # stage border, not any parcel, building or street from the real map.
    for a,b in zip(ang,ang[1:]):
        m.quad('borde_decorado',theta_v(a,R+.51,HEIGHT-.13),theta_v(b,R+.51,HEIGHT-.13),theta_v(b,17.,HEIGHT-.14),theta_v(a,17.,HEIGHT-.14),UP,(.26,.29,.22))
    g=GLB();g.mesh(m.rows)
    tex=(texture(g,root,UV_STONE),texture(g,root,UV_STONE,True)); textured={'frente_original','hastial_original','boveda_original','zocalo_piedra','galeria_zocalo','contrafuertes'}
    for p in g.d['meshes'][0]['primitives']:
        mt=g.d['materials'][p['material']];name=mt['name'];
        if name not in textured:continue
        v=g.read_attr(p['attributes']['POSITION']); nvec=g.read_attr(p['attributes']['NORMAL']); axis=0 if np.abs(nvec[:,2]).mean()>.55 else 2
        h=v[:,1]
        if name=='boveda_original':h=np.arctan2(np.maximum(0,v[:,1]-spring),v[:,0])
        u=v[:,axis]
        if name=='zocalo_piedra':u=np.arctan2(v[:,0],v[:,2])*R
        uv=np.stack([u/2.25,-h/1.5],axis=-1).astype('<f4');p['attributes']['TEXCOORD_0']=g.attr(uv,5126,'VEC2',34962)
        mt['pbrMetallicRoughness']['baseColorTexture']=dict(index=tex[0]);mt['normalTexture']=dict(index=tex[1],scale=.61)
    out=root/FILM/'pozo_sardinero.glb';out.parent.mkdir(parents=True,exist_ok=True);g.save(out)
    save(out.with_suffix('.json'),dict(shaft_inner_diameter_m=2*R,shaft_height_m=HEIGHT,origin='Local film stage, not surveyed',old_portal=[0,0,-4.95],old_portal_width_m=3.8,modern_gallery_extent_m=12.03,geometry='One unit is one metre; deck y=0; shaft centred at x=z=0. Removable, no play-world binding.'))


def main():
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,default=Path.cwd());a=p.parse_args();model(a.root.resolve())


if __name__=='__main__':main()
