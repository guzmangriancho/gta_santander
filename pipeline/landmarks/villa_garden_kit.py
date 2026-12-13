"""Shared boundary masonry, ironwork, balustrades and garden props for villas."""
import numpy as np
from shapely.geometry import Point

from mortera_iglesia import MATS
from bolo_palma_kit import block

MATS.update({
    'vg_pale':('c5b598',.92,0,None), 'vg_iron':('333b35',.66,.24,None),
    'vg_hedge':('495532',.96,0,None), 'vg_soil':('776c51',.96,0,None),
})


def fence(m,c,points,ground,*,plinth=.35, height=.93, gate_after=(), stone='vg_pale'):
    """Slope-following wall and fence. Segment indexes in gate_after stay open."""
    for k,(a,b) in enumerate(zip(points,points[1:])):
        a,b=np.asarray(a),np.asarray(b); d=b-a; length=np.linalg.norm(d)
        if length<.01:continue
        top=[ground(*q)+plinth for q in (a,b)]
        for q,y in zip((a,b),top):
            x,z=q;cap=y+height+.16
            block(m,stone,x-.24,x+.24,y-plinth-.23,cap,z-.24,z+.24)
            block(c,'physics',x-.24,x+.24,y-plinth-.23,cap,z-.24,z+.24)
            block(m,stone,x-.29,x+.29,cap,cap+.10,z-.29,z+.29)
            m.lathe(stone,(x,cap+.10,z),.17,.28,[(0,.72),(.36,.74),(.60,1),(.84,.58),(1,.12)],10)
        if k in gate_after:continue
        vn=np.array([-d[1],d[0]])/length
        for layer,width,yb,yt,mat in ((0,.32,-plinth-.14,0,stone),(1,.038,0,height,'vg_iron')):
            for sign in (-1,1):
                p,q=a+sign*vn*width/2,b+sign*vn*width/2
                pts=[(p[0],top[0]+yb,p[1]),(q[0],top[1]+yb,q[1]),(q[0],top[1]+yt,q[1]),(p[0],top[0]+yt,p[1])]; n=(vn[0]*sign,0,vn[1]*sign)
                if not layer:m.face(mat,pts,normal=n)
                c.face('physics',pts,normal=n)
            if layer:
                for t in np.linspace(.05,.95,max(2,round(length/.16))):
                    x,z=a+d*t;y=top[0]+(top[1]-top[0])*t
                    m.beam(mat,(x,y,z),(x,y+height,z),.026)
                for h in (.08,height-.10):m.beam(mat,(a[0],top[0]+h,a[1]),(b[0],top[1]+h,b[1]),.038)
            else:m.beam(mat,(a[0],top[0],a[1]),(b[0],top[1],b[1]),.34,.09)


def stone_rail(m,c,a,b,y,*,mat='vg_pale',height=.93):
    a,b=np.asarray(a),np.asarray(b);d=b-a; L=np.linalg.norm(d)
    m.beam(mat,(a[0],y+.05,a[1]),(b[0],y+.05,b[1]),.37,.15)
    m.beam(mat,(a[0],y+height,a[1]),(b[0],y+height,b[1]),.33,.11)
    for t in np.linspace(.03,.97,max(2,round(L/.43))):
        x,z=a+d*t;m.lathe(mat,(x,y+.11,z),.105,height-.16,[(0,.95),(.16,.83),(.35,1),(.60,.58),(.80,.68),(1,.9)],8)
    for sign in (-1,1):
        normal=(-sign*d[1],0,sign*d[0]);
        c.face('physics',[(a[0],y,a[1]),(b[0],y,b[1]),(b[0],y+height+.06,b[1]),(a[0],y+height+.06,a[1])],normal=normal)


def planting(prefix, locations, place, forbidden):
    rows=[]
    for i,(x,z,scale) in enumerate(locations):
        q=place(x,z)
        if forbidden.distance(Point(q))<1.8:continue
        rows.append(dict(id=f'{prefix}_arbol_{i:02}', asset_id=['roble_prado_abierto','castano_copa_extensa'][i%2],pos_xz=q.tolist(),scale=scale,rot_deg=float(71*i%360),snap_to_ground=True,is_building=True))
    return rows
