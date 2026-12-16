"""Author the real Puente de Somo structure over the already baked CA-141.

The road profile and endpoints come from the scoped terrain bake. The 320 m
by 11 m envelope, seven piers, box soffit, split pier heads, footways and
parapets are from road authority documents and site photos. Pier stationing,
underside section and dry clearance are game approximations, not survey.
Re-run only on a fresh bake: do not overlay additional copies.
"""
from __future__ import annotations
import argparse
from collections import defaultdict
import json
from pathlib import Path
import sys
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from pipeline.tunnels.mesh_io import read_chunks, encode_chunks, clip_triangles
from shapely.affinity import translate
from shapely.geometry import Polygon

EPOCH = np.array([435192., 0., -4812440.])
P = np.array([[438846.296,4810856.822],[438997.24,4810912.521],[439034.024,4810925.727],
              [439070.832,4810938.889],[439145.055,4810965.33]])
P = (P - [435192., 4812440.]) * [1.,-1.]
S = np.r_[0., np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
U = (P[-1]-P[0])/np.linalg.norm(P[-1]-P[0]); SPAN = np.linalg.norm(P[-1]-P[0]); UP=np.array([0.,1.,0.])
T = np.diff(P, axis=0) / np.diff(S)[:,None]
N = np.c_[-T[:,1],T[:,0]]
MIT = np.r_[N[:1], (N[:-1] + N[1:]) / (1. + (N[:-1]*N[1:]).sum(axis=1))[:,None], N[-1:]]
C={'walk':(.57,.55,.51,1.), 'curb':(.52,.51,.49,1.),'soffit':(.43,.43,.41,1.),
   'parapet':(.57,.56,.53,1.),'rail':(.28,.31,.31,1.),'pier':(.53,.52,.47,1.),
   'tide':(.41,.40,.31,1.),'white':(.85,.86,.82,1.),'light':(.79,.75,.61,1.),'joint':(.21,.22,.22,1.), 'asphalt':(.20,.21,.24,1.)}


def bake(world: Path, qa: Path) -> None:
    mesh=defaultdict(lambda: defaultdict(list));
    def position(s,l=0.,dy=0.):
        i=int(np.clip(np.searchsorted(S,s,side='right')-1,0,len(T)-1)); f=(s-S[i])/(S[i+1]-S[i]); xz=P[i]*(1-f)+P[i+1]*f+l*(MIT[i]*(1-f)+MIT[i+1]*f)
        axis_station=(P[i]*(1-f)+P[i+1]*f-P[0])@U
        y=np.interp(axis_station,[0.,64.,124.,208.,258.,SPAN],[3.98,4.86,5.58,6.31,6.56,6.58]);
        if s < 0.:
            y=np.interp(s,[-27.,-23.,-16.,-9.,-4.,0.], [3.45,3.47,3.57,3.73,3.91,3.98])
        elif s > S[-1]:
            y=np.interp(s-S[-1],[0.,5.,11.,19.,23.], [6.58,6.58,6.53,6.50,6.48])
        return np.array([xz[0],y+dy,xz[1]])
    def tri(a,b,c,k,g,N0):
        norm=-np.cross(b-a,c-a);nn=np.linalg.norm(norm)
        if nn<1e-8:return
        if norm@N0<0:b,c=c,b;norm=-norm
        m=(a+b+c)/3; cx=int(np.floor((m[0]+14692.)/500)); cy=int(np.floor((5940.-m[2])/500)); fid=f"c_{cx:02d}_{cy:02d}"
        mesh[fid][g].append(np.array([np.r_[v,norm/nn,C[k]] for v in (a,b,c)]))
    def quad(a,b,c,d,k,g,n):tri(a,b,c,k,g,n);tri(a,c,d,k,g,n)
    def strip(a,b,l,h,m,n,k,g,normal):quad(position(a,l,h),position(a,m,n),position(b,m,n),position(b,l,h),k,g,normal)
    def box(a,b,l,m,h,k,c,g=1):
        across=position(a,1)-position(a,0);along=position(b)-position(a);strip(a,b,l,h,m,h,c,g,-UP);strip(a,b,l,k,m,k,c,g,UP);strip(a,b,l,h,l,k,c,g,-across);strip(a,b,m,h,m,k,c,g,across)
        for q,d in [(a,-along),(b,along)]:quad(position(q,l,h),position(q,m,h),position(q,m,k),position(q,l,k),c,g,d)
    def leg(s,zmin,zmax,lmin,lmax,w0,w1,mat):
        a=[position(s+u,lmin+v,zmin) for u,v in [(-w0,-.43),(w0,-.43),(w0,.43),(-w0,.43)]]
        b=[position(s+u,lmax+v,zmax) for u,v in [(-w1,-.53),(w1,-.53),(w1,.53),(-w1,.53)]]
        center=np.mean(a+b,axis=0)
        for i in range(4):
            j=(i+1)%4; quad(a[i],a[j],b[j],b[i],mat,1,(a[i]+a[j]+b[i]+b[j])*.25-center)
        quad(*b,mat,1,UP)
    cuts=np.unique(np.r_[0.,S,np.arange(0.,S[-1],1.4),np.arange(4.,S[-1]-5.,4.)]);
    for a,b in zip(cuts,cuts[1:]):
        d=position(a,1)-position(a,0)
        strip(a,b,-2.43,-1.06,2.43,-1.06,'soffit',1,-UP)
        for sg in [-1,1]:
            strip(a,b,sg*2.43,-1.06,sg*5.50,-.29,'soffit',1,-UP+sg*d*.27)
            strip(a,b,sg*5.50,-.29,sg*5.50,.12,'parapet',1,sg*d)
            strip(a,b,sg*3.80,.0,sg*3.80,.12,'curb',1,-sg*d)
            strip(a,b,sg*3.80,.12,sg*5.50,.12,'walk',1,UP)
            strip(a,b,sg*3.40,.022,sg*3.47,.022,'white',3,UP)
            if (a+b)/2>1.0 and (a+b)/2<S[-1]-1.0:
                strip(a,b,sg*5.4,.12,sg*5.4,.50,'parapet',1,-sg*d)
                strip(a,b,sg*5.5,.12,sg*5.5,.50,'parapet',1,sg*d)
                strip(a,b,sg*5.4,.50,sg*5.5,.50,'parapet',1,UP)
                strip(a,b,sg*5.4,1.05,sg*5.4,1.10,'rail',1,-sg*d)
                strip(a,b,sg*5.5,1.05,sg*5.5,1.10,'rail',1,sg*d)
                strip(a,b,sg*5.4,1.10,sg*5.5,1.10,'rail',1,UP)
    for s in np.arange(3.,S[-1]-2.,7.6):strip(s,s+2.4,-.055,.020,.055,.020,'white',3,UP)
    for s in np.arange(1.5,S[-1]-1.,1.7):
        for sg in [-1,1]:box(s-.023,s+.023,*sorted([sg*5.40,sg*5.49]),.50,1.06,'rail')
    for s in np.arange(9.0,S[-1]-8.,19.3):
        box(s-.055,s+.055,5.28,5.40,.12,5.0,'rail')
        box(s-.067,s+.067,4.46,5.40,4.92,5.02,'rail')
        box(s-.13,s+.13,4.38,4.66,4.86,5.01,'light')
    piers=[32.,72.,113.,155.,197.,239.,280.]
    for s in piers:
        deck=position(s)[1]; sea=-deck; box(s-1.,s+1.,-1.02,1.02,sea-6.4,sea+.56,'tide')
        bottom=sea+.56;box(s-.89,s+.89,-.94,.94,bottom,-2.42,'pier');
        for sg in [-1,1]:leg(s,-2.55,-1.04,.42*sg,1.67*sg,.86,1.13,'pier')
    # Recess the abutment faces under the pavement; do not fill the navigable opening.
    for s in (0.,S[-1]):
        a,b=(s,s+1.7) if s==0 else (s-1.7,s)
        box(a,b,-4.87,4.87,-6.9,-.99,'pier')
    # The generic ground bake drapes to the low-tide bank in the last metres
    # of the west approach. Replace that asphalt, not the estuary ground.
    # Both ramps get a flush joint with the upper deck and a retaining apron.
    patches=[]
    for start,end in [(-27.,.5),(S[-1]-.5,S[-1]+23.)]:
        stations=np.linspace(start,end,int((end-start)/.75)+1)
        L=[position(s,-4.03)[[0,2]] for s in stations]
        R=[position(s,4.03)[[0,2]] for s in stations[::-1]]
        patches.append(Polygon(L+R))
        for a,b in zip(stations,stations[1:]):
            d=position(a,1)-position(a,0)
            strip(a,b,-4.03,0.,4.03,0.,'asphalt',0,UP)
            for sign in (-1,1):
                strip(a,b,sign*4.03,0.,sign*4.03,-.51,'soffit',1,sign*d)
                strip(a,b,sign*3.42,.021,sign*3.49,.021,'white',3,UP)
        for a in np.arange(start+.8,end-1.6,7.7):
            strip(a,min(a+2.,end-.1),-.056,.023,.056,.023,'white',3,UP)
    for k,groups in sorted(mesh.items()):
        cd=world/'chunks'/k; info=json.loads((cd/'road_graph.json').read_text()); cx,cz=info['chunk_center_world_xz']; p=cd/'roads_mesh.bin'; src=read_chunks(p,b'GTAR');
        for j in (0,3):
            for patch in patches:
                local=translate(patch,-cx,-cz)
                src[j]=clip_triangles(src[j],lambda _: local,local)
        for key,faces in groups.items():
            values=np.array(faces); values[:,:,:3]-=[cx,0.,cz]; src[key]=np.concatenate([src[key],values]);
        encode_chunks(p,src,b'GTAR',3,np.zeros(3));print(k,'bridge structure added',sum(map(len,groups.values())),'faces')
    qa.parent.mkdir(parents=True,exist_ok=True)
    qa.write_text(json.dumps({'deck':[[position(float(s),l,0.12 if abs(l)>3.8 else 0.).tolist() for l in (-4.9,-3.2,-1.8,0.,1.8,3.2,4.9)] for s in np.linspace(2.0,S[-1]-2.,156)],'piers':[position(s).tolist() for s in piers],'free_bays':[position((a+b)/2).tolist() for a,b in zip([0.,*piers],[*piers,S[-1]])]}))


if __name__=='__main__':
    cmd=argparse.ArgumentParser();cmd.add_argument('world',type=Path);cmd.add_argument('qa',type=Path);args=cmd.parse_args();bake(args.world,args.qa)
