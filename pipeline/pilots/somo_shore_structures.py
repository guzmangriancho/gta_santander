"""Build Pedreña's photographed harbour, Somo's low bank access and road caps.

Structures are locally authored game geometry, not a survey of heights or
berths. Run after the CA-141 bridge on a fresh scoped bake, never twice.
"""
from __future__ import annotations
import argparse
from collections import defaultdict
import json
from pathlib import Path
import sys
import numpy as np
from shapely.affinity import translate
from shapely.geometry import Point, Polygon
from shapely.ops import triangulate
from shapely.strtree import STRtree

ROOT=Path(__file__).resolve().parents[2]; sys.path.insert(0,str(ROOT))
from pipeline.tunnels.mesh_io import read_chunks, encode_chunks, clip_triangles

PALETTE={ 'concrete':(.48,.46,.41,1.),'coping':(.59,.57,.51,1.),'wetstone':(.35,.35,.31,1.),'dark_concrete':(.37,.37,.34,1.),'tidal':(.265,.29,.25,1.),'rubber':(.15,.16,.17,1.),'metal':(.29,.31,.30,1.),'board':(.42,.36,.25,1.),'stripe':(.80,.81,.76,1.),'orange':(.77,.46,.19,1.),'sand_gravel':(.45,.45,.40,1.),'timber':(.34,.29,.205,1.),'reflector':(.76,.735,.543,1.),'white':(.86,.85,.80,1.),'water_blue':(.17,.32,.45,1.),'roof':(.27,.35,.37,1.)}

class Bake:
    def __init__(self,world):
        self.world=world;self.faces=defaultdict(lambda: defaultdict(list));self.h={};self.clips=defaultdict(list)
    def chunk(self,x,z):return int((x+14692.)//500.),int((5940.-z)//500.)
    @staticmethod
    def pos(e,n,y):return np.array([e-435192.,y,4812440.-n])
    def directory(self,u,v):return self.world/'chunks'/f'c_{u:02d}_{v:02d}'
    def ground(self,e,n):
        x,_,z=self.pos(e,n,0);u,v=self.chunk(x,z);k=(u,v)
        if k not in self.h:self.h[k]=np.fromfile(self.directory(u,v)/'terrain_heightmap.bin','<f4').reshape(101,101)
        xx=(x-(u*500.-14692.))/5; zz=(z-(5940.-(v+1)*500.))/5
        i,j=np.floor([zz,xx]).astype(int).clip(0,99);a,b=xx-j,zz-i; h=self.h[k]
        return float(h[i,j]*(1-a)*(1-b)+h[i,j+1]*a*(1-b)+h[i+1,j]*(1-a)*b+h[i+1,j+1]*a*b)
    def tri(self,a,b,c,mat,g,up):
        n=-np.cross(b-a,c-a);ln=np.linalg.norm(n)
        if ln<1.e-8:return
        if n@up<0:b,c=c,b;n=-n
        x,_,z=(a+b+c)/3; self.faces[self.chunk(x,z)][g].append(np.array([np.r_[p,n/ln,PALETTE[mat]] for p in (a,b,c)]))
    def quad(self,a,b,c,d,mat,g,up):self.tri(a,b,c,mat,g,up);self.tri(a,c,d,mat,g,up)
    def box(self,ea,na,eb,nb,width,ya,yb,thick,top,side=None, group=1,raise_=False):
        a=self.pos(ea,na,ya); b=self.pos(eb,nb,yb); v=b-a; v[1]=0
        d=np.array([-v[2],0.,v[0]])*width/(2.*np.linalg.norm(v)); u=np.array([0.,thick if raise_ else -thick,0.]);
        A,B,C,D=a-d,a+d,b+d,b-d
        self.quad(A,B,C,D,top,group,[0.,1.,0.]); self.quad(A+u,B+u,C+u,D+u,side or top,group,[0.,-1.,0.]);
        for k,p,q in [(0,A,B),(1,B,C),(2,C,D),(3,D,A)]:self.quad(p,q,q+u,p+u,side or top,group,[-v,d,v,-d][k])
    def ribbon(self,xy,width,t,top,side):
        for a,b in zip(xy,xy[1:]):self.box(*a[:2],*b[:2],width,a[2],b[2],t,top,side)
    def pad(self,xy,mat,height):
        poly=Polygon(xy)
        for t in triangulate(poly):
            if poly.covers(t):self.tri(*(self.pos(e,n,height(e,n)) for e,n in list(t.exterior.coords)[:3]),mat,1,np.array([0.,1.,0.]))
    def apply(self):
        for (u,v),sources in sorted(self.faces.items()):
            directory=self.directory(u,v); path=directory/'roads_mesh.bin'; cx,cz=u*500.-14442.,5940.-(v+.5)*500.; base=np.array([cx,0.,cz]);
            groups=read_chunks(path,b'GTAR') if path.exists() else [np.empty((0,3,10)) for _ in range(4)]
            for polygon in self.clips[(u,v)]:
                local=translate(polygon,-cx,-cz)
                for g in (0,1,2):groups[g]=clip_triangles(groups[g],lambda _:local,local)
            for g,arr in sources.items():
                vals=np.asarray(arr);vals[:,:,:3]-=base;groups[g]=np.concatenate([groups[g],vals]);
            encode_chunks(path,groups,b'GTAR',3,np.zeros(3));print(directory.name,sum(map(len,sources.values())),'new shore/terminal faces')

def pedrena(b):
    # Main harbour: both arms, sea-facing walls, piles and finger piers.
    # A separate narrow gangway leaves the paved ferry approach, with rails.
    b.ribbon([(437479,4810946,2.36),(437490,4810953,2.36),(437553,4810960,2.42),(437614,4810966,2.42),(437639,4810966,2.42)],7.2,4.8,'coping','wetstone')
    b.ribbon([(437660,4810968,3.02),(437698,4810974,3.07),(437728,4810977,3.07),(437749,4810968,3.20),(437779,4810957,3.15),(437819,4810935,2.73)],6.9,5.1,'concrete','wetstone')
    b.ribbon([(437660,4810971,3.18),(437698,4810977,3.23),(437728,4810980,3.23),(437751,4810971,3.36),(437781,4810960,3.31),(437820,4810938,2.89)],.57,1.6,'coping','wetstone')
    b.ribbon([(437499,4810919,2.91),(437529,4810922,3.19),(437562,4810927,3.46),(437596,4810930,3.58),(437642,4810938,3.68),(437690,4810949,3.50),(437726,4810955,3.33)],3.1,4.3,'coping','wetstone')
    for p,q in [((437514,4810925),(437518,4810945)),((437532,4810927),(437537,4810948)),((437553,4810930),(437558,4810950)),((437576,4810933),(437580,4810955)),((437597,4810935),(437602,4810956)),((437683,4810950),(437686,4810967)),((437698,4810953),(437702,4810969)),((437714,4810956),(437716,4810971))]:
        b.box(*p,*q,1.35,.48,.48,.30,'board','rubber')
        for e,n in (p,q):b.box(e-.115,n,e+.115,n,.24,1.29,1.29,4.4,'metal','metal')
    deck=[(437758,4810955,3.21),(437760,4810962,2.97),(437766,4810974,.70)]
    b.ribbon(deck,2.1,.22,'metal','rubber'); b.ribbon([(437758,4810955,4.11),(437760,4810962,3.87),(437766,4810974,1.60)],.045,.045,'metal','metal')
    for sg in [-1,1]:
        dx=sg*.97
        b.ribbon([(x+dx,n-.32*sg,y+.90) for x,n,y in deck],.05,.05,'metal','metal')
        for a,q in zip(deck,deck[1:]):
            for t in np.linspace(0,1,6):
                e=(a[0]*(1-t)+q[0]*t)+dx;n=(a[1]*(1-t)+q[1]*t)-.32*sg;y=(a[2]*(1-t)+q[2]*t);b.box(e-.03,n,e+.03,n,.06,y+.91,y+.91,.93,'metal','metal')
    b.box(437751,4810973,437783,4810974,4.05,.69,.69,.53,'board','rubber')
    for e in (437752,437765,437781):b.box(e-.15,4810974,e+.15,4810974,.32,1.32,1.32,4.8,'metal','metal')
    # Low-back harbour fencing, bollards and one weather shelter on the dry quay.
    for e,n,y in [(437508,4810924,3.03),(437533,4810924,3.32),(437557,4810928,3.53),(437581,4810930,3.6),(437606,4810932,3.67),(437632,4810938,3.76),(437653,4810942,3.71),(437675,4810947,3.67),(437698,4810950,3.54),(437721,4810953,3.41),(437800,4810945,3.08)]:b.box(e-.24,n,e+.24,n,.35,y+.63,y+.63,.72,'rubber')
    for e in (437745.5,437752.9):
        for n in (4810946.4,4810948.2):
            b.box(e-.07,n,e+.07,n,.14,6.22,6.22,2.95,'metal')
    b.box(437745,4810947.3,437754,4810947.3,2.85,6.26,6.18,.17,'roof','metal')
    # Marina east of the ferry dock has a separate pale, enclosed breakwater.
    b.ribbon([(438016,4810782,2.32),(438060,4810776,2.32),(438152,4810788,2.56),(438169,4810739,2.48)],5.5,4.0,'coping','wetstone')
    for e,n in [(438045,4810717),(438073,4810723),(438099,4810731),(438125,4810739)]:
        b.box(e,n,e-12,n+43,1.37,.65,.65,.37,'board','rubber')
    # Low access on Somo is a real approach in PNOA, not a second carriageway.
    # Give its small seaward head a visible concrete lip and seated stone face.
    b.ribbon([(439071.5,4810921.4,.75),(439087.4,4810929.0,1.24),(439110.0,4810940.0,1.68),(439136.,4810950.7,2.24)],6.6,2.76,'dark_concrete','wetstone')
    b.ribbon([(439067.3,4810924.4,.76),(439090.1,4810936.0,1.31),(439109.8,4810945.8,1.77)],.8,2.7,'coping','wetstone')

def terminals(b):
    cfg=json.loads((ROOT/'datos_reales/road_terminals.json').read_text()); B=[]
    for f in json.loads((ROOT/'datos_reales/vectorial/edificios_catastro.geojson').read_text())['features']:
        if not f['geometry']:continue
        from shapely.geometry import shape
        g=shape(f['geometry']);x,y,_,_=g.bounds
        if 436900<x<442600 and 4809070<y<4813660:B.append(g)
    st=STRtree(B)
    for term in cfg['surface_ends']:
        p=np.array(term['terminal_e_n']); d=np.array(term['outward_e_n']); d/=np.linalg.norm(d);side=np.array([-d[1],d[0]])
        w={'primary':10.,'tertiary':8.4,'residential':6.8,'track':4.,'unclassified':6.4}[term['road']];track=term['road']=='track';
        # A tapered gravel turnaround only where it clears mapped roofs. It
        # sits beyond the traffic graph; the route shown on the map stops here.
        setback=term['setback_along_m']; radius=min(w*.78,5.8,setback*.26); e=p-1.4*d
        pad=[tuple(p-d*w*.75+side*-w*.46),tuple(p-d*w*.75+side*w*.46)]
        pad.extend(tuple(e+radius*np.cos(t)*d+radius*np.sin(t)*side) for t in np.linspace(np.pi/2,-np.pi/2,7))
        if not len(st.query(Polygon(pad).buffer(.6),predicate='intersects')):
            poly=Polygon(pad);b.pad(pad,'sand_gravel',lambda x,y:b.ground(x,y)+.045)
        # A closed gate in field tracks and road-end bollards across vehicle
        # lanes. Local accesses behind the blocker stay accessible from town.
        q=p+d*max(1.6,radius*.61)
        for u in np.linspace(-w*.47,w*.47,3 if track else 5):
            a=q+u*side; g=b.ground(*a); start=a-.10*side; end=a+.10*side
            b.box(*start,*end,.20,g+.83,g+.83,1.01,'timber' if track else 'metal');
            if not track:b.box(*start,*end,.206,g+.73,g+.73,.12,'white')
        if track:
            s=q-w*.47*side;t=q+w*.47*side
            for h in (.48,.75):b.box(*s,*t,.11,b.ground(*s)+h,b.ground(*t)+h,.115,'timber')
        else:
            e=q+side*(w*.41);f=e+side*.30;y=b.ground(*e)
            b.box(*e,*f,.062,y+1.59,y+1.59,1.70,'metal')
            b.box(*(e-side*.15),*(f+side*.15),.082,y+1.67,y+1.67,.31,'water_blue')
            b.box(*(e-side*.12-d*.044),*(e+side*.42-d*.044),.015,y+1.61,y+1.61,.073,'white',group=3)

if __name__=='__main__':
    cli=argparse.ArgumentParser();cli.add_argument('world',type=Path);args=cli.parse_args();b=Bake(args.world);pedrena(b);terminals(b);b.apply()
