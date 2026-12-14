"""Reinstate the lost Peña Horadada span, preserving both rocks and today's beacon.

The profile is estimated from the 1958 regatta photograph and pre-2005 views.
The surviving outcrops fix position and bearing; no historic survey is assumed.
"""
import numpy as np
from shapely import Point

from pena_horadada import MAIN, NORTH, MODEL, ROOT, ZONE, Mesh, at, beacon, cliff, glb, rock_texture, save

CENTER=np.array([2653.55,-239.9])
SPAN=np.array([.684,-.729]); ACROSS=np.array([.729,.684])
# Longitudinal sections: distance, underside, crest, half thickness at the
# underside, half thickness at the crest, offset across the channel.
SECTIONS=[(-3.05,-1.05,1.46,1.05,.49,-.09),(-2.53,-1.05,1.88,1.22,.78,-.13),
          (-2.01,-1.05,2.51,1.19,.79,-.14),(-1.50,-1.05,2.42,1.07,.77,-.04),
          (-1.24,.38,2.27,.87,.77,.03),(-.94,.91,2.20,.78,.82,.04),
          (-.64,1.24,2.33,.74,.86,-.04),(-.28,1.44,2.36,.67,.87,-.08),
          (.14,1.47,2.25,.69,.82,-.13),(.53,1.37,2.32,.76,.81,-.10),
          (.86,1.15,2.28,.79,.77,.02),(1.14,.85,2.69,.86,.83,.03),
          (1.44,.30,2.53,1.04,.76,.06),(1.66,-1.05,2.12,1.12,.77,.15),
          (2.10,-1.05,1.86,1.21,.66,.08),(2.65,-1.05,1.24,.84,.37,0.),
          (3.0,-1.05,.65,.74,.21,-.02)]


def arch(m,c):
    def vertex(s,y,w):return np.array(at(CENTER+SPAN*s+ACROSS*w,y))
    rings=[]
    assert MAIN.covers(Point(*(CENTER+SPAN*SECTIONS[0][0])))
    assert NORTH.covers(Point(*(CENTER+SPAN*SECTIONS[-1][0])))
    for i,(s,lo,hi,base,top,drift) in enumerate(SECTIONS):
        w=(base+top)*.5
        ripple=.07*np.sin(i*2.19)
        ring=[(lo,-base),(lo+(hi-lo)*.31,-w-.10+ripple),(lo+(hi-lo)*.64,-w-.17-ripple),
              (hi-.18,-top),(hi,-top*.35),(hi-.09,top*.35),
              (hi-.28,top),(lo+(hi-lo)*.60,w+.09+ripple),(lo+(hi-lo)*.27,w+.06-ripple),(lo,base)]
        rings.append([vertex(s,y,v+drift) for y,v in ring])
    def face(pts,out,fracture=False):
        normal=np.cross(pts[1]-pts[0],pts[2]-pts[0]); normal*=1 if np.dot(normal,out)>=0 else -1
        uv=[(.39*x+.28*z,.61*y-.10*x+.19*z) for x,y,z in pts]
        m.face('ph_fracture' if fracture else 'ph_limestone',pts,uv,normal)
        c.face('physics',pts,normal=normal)
    for i,(a,b) in enumerate(zip(rings,rings[1:])):
        middle=(np.mean(a,axis=0)+np.mean(b,axis=0))*.5
        for j in range(len(a)):
            k=(j+1)%len(a)
            for tri in ([a[j],a[k],b[k]],[a[j],b[k],b[j]]):
                face(tri,np.mean(tri,axis=0)-middle,(j*5+i*7)%13<3)
    for ring,sign in ((rings[0],-1),(rings[-1],1)):
        center=np.mean(ring,axis=0)
        for j in range(len(ring)):
            face([center,ring[j],ring[(j+1)%len(ring)]],sign*np.array([SPAN[0],0,SPAN[1]]))


def install():
    vis,col=Mesh(),Mesh()
    cliff(vis,col,MAIN,2.04)
    cliff(vis,col,NORTH,1.18,True)
    beacon(vis,col)
    arch(vis,col)
    out=ROOT/'assets/biblioteca/local'/ZONE/'modelos'
    for k,m in ((MODEL,vis),(MODEL+'_col',col)):
        # Replace rather than truncate, to protect any hardlinked copies.
        dest=out/(k+'.glb'); tmp=out/(k+'.tmp.glb')
        glb(tmp,m,rock_texture(),k);tmp.replace(dest)
    save(ROOT/'assets/mapa/zonas'/ZONE/'zona.json',dict(id=ZONE,nombre='Peña Horadada con su arco histórico',activa=True,version=1))


if __name__=='__main__':install()
