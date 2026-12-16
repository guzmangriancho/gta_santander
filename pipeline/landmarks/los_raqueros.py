"""Hand-posed bronze monument at the rebedded copings of Paseo Pereda."""
import json
import math
from pathlib import Path

import numpy as np
from skimage.measure import marching_cubes

import muelle_calderon as canon
import pereda_cantil as quay
from mortera_iglesia import MATS, Mesh, glb
from pipeline.tunnels.mesh_io import Terrain, GLB, split_glb

ROOT=canon.ROOT
ZONE='centro/los_raqueros'
CENTER=np.array([238.,0.,20.])
# PNOA shadows are checked against the order photographed from land and bay.
# Local axes: X along the coping to the east, Y up, Z towards the water.
SITES=[('de_pie',230.52,-1.06),('salto',233.3,.17),('sentado_cantil',235.55,-.105),('sentado_noray',238.15,-.72)]
MATS.update(raquero=('769282',.63,.73,None),noray=('64786c',.77,.54,None),placa_raquera=('646051',.82,.38,None))

class Clay:
    def __init__(self):self.blobs=[]
    def oval(self,mid,radii,axis=(0,1,0)):
        up=np.array(axis,dtype=float);up/=np.linalg.norm(up)
        side=np.array([1.,0.,0.]);side-=np.dot(side,up)*up
        if np.linalg.norm(side)<.01:side=np.cross(up,[0.,0.,1.])
        side/=np.linalg.norm(side); fore=np.cross(side,up)
        self.blobs.append((np.array(mid),np.asarray(radii),np.stack([side,up,fore],axis=1)))
    def limb(self,a,b,ra,rb=None):
        a,b=np.array(a),np.array(b); rb=ra if rb is None else rb
        for t in np.linspace(0.,1.,7):
            v=(1-t)*ra+t*rb; self.oval(a+(b-a)*t,(v,v*1.27,v*.95),b-a)
    def body(self,hip,chest,head,lean):
        h,c=np.array(hip),np.array(chest); r=np.array(head)
        self.oval(h,(.13,.112,.095),lean)
        self.oval(h*.49+c*.51,(.114,.217,.093),lean)
        self.oval(c,(.168,.173,.103),lean)
        self.oval(c*.61+r*.39,(.064,.104,.061),lean)
        self.oval(r,(.082,.113,.081),(0,1,lean[2]*.34))
        self.oval(r+[0.,-.042,.025],(.069,.066,.075),(0,1,.18))
        self.oval(r+[0.,-.020,.077],(.023,.033,.026),(0,1,.29))
        for k in (-1,1):self.oval(r+[k*.079,-.014,.004],(.016,.029,.018))
    def arm(self,a,b,c,d):
        self.limb(a,b,.062,.047); self.limb(b,c,.047,.030); self.oval((np.array(c)+d)*.5,(.033,.062,.026),np.subtract(d,c))
    def leg(self,a,b,c,foot=True):
        self.limb(a,b,.090,.052); self.limb(b,c,.053,.034)
        if foot:self.oval(np.array(c)+[0,-.014,.048],(.044,.034,.103),(0,.12,1))
    def bake(self,step=.014):
        bounds=np.stack([q for q,r,rot in self.blobs]);extent=max(max(r) for q,r,rot in self.blobs)+.04
        lo=np.floor((bounds.min(0)-extent)/step)*step; hi=bounds.max(0)+extent
        shape=np.ceil((hi-lo)/step).astype(int)+1
        fld=np.full(shape,3.,dtype=np.float32); k=.052
        def sm(a,b):h=np.maximum(k-np.abs(a-b),0.)/k;return np.minimum(a,b)-h*h*k*.25
        for q,r,rot in self.blobs:
            ex=float(r.max())+.13
            a=np.clip(np.floor((q-ex-lo)/step).astype(int),0,shape-1);b=np.clip(np.ceil((q+ex-lo)/step).astype(int),a+1,shape)
            xyz=(np.mgrid[tuple(slice(i,j) for i,j in zip(a,b))].transpose(1,2,3,0)*step+lo-q)@rot
            ds=(np.linalg.norm(xyz/r,axis=-1)-1)*r.min()
            sl=tuple(slice(i,j) for i,j in zip(a,b));fld[sl]=sm(fld[sl],ds)
        v,f,n,_=marching_cubes(fld,0.,spacing=(step,)*3,gradient_direction='ascent',allow_degenerate=False)
        return v+lo,f,n


def make_pose(tag):
    s=Clay()
    if tag=='de_pie':
        s.body((0,.87,-.09),(0,1.17,-.022),(0,1.432,.025),(0,1,.22))
        for k in (-1,1):
            s.leg([k*.069,.85,-.085],[k*.055,.46,-.006+k*.022],[k*.065,.062,-.058+k*.024]);
            s.arm([k*.145,1.165,-.036],[k*.167,.975,-.160],[k*.176,.751,-.174],[k*.172,.67,-.150]);
    elif tag.startswith('sentado'):
        y=.46 if tag=='sentado_noray' else .091
        s.body((0,y,-.045),(0,y+.264,-.061),(0,y+.505,-.005),(0,1,-.08))
        for k in (-1,1):
            s.leg([k*.067,y+.02,-.025],[k*.097,y-.019,.204],[k*.102,y-.308,.235]);
            if tag=='sentado_noray':
                s.arm([k*.135,y+.276,-.05],[k*.154,y+.095,.008],[k*.104,y+.003,.168],[k*.102,y-.018,.218]);
            else:
                s.arm([k*.132,y+.275,-.049],[k*.144,y+.087,-.028],[k*.143,y-.045,.119],[k*.133,y-.054,.16]);
    else:
        s.body((0,.009,-.047),(0,-.056,.332),(0,-.125,.526),(0,-.13,1))
        for k in (-1,1):
            s.limb([k*.073,.015,-.035],[k*.107,-.171,-.271],.086,.060)
            s.limb([k*.107,-.171,-.271],[k*.074,-.286,-.078],.055,.032)
            s.oval([k*.071,-.294,-.033],(.044,.032,.084),(0,-.13,1))
            s.arm([k*.132,-.054,.33],[k*.152,-.128,.535],[k*.106,-.205,.701],[k*.086,-.239,.785]);
    return s


def world(site):
    tag,x,off=site;z=quay.ez(x)+off
    return tag,x,round(z,4),quay.grade((x,z))


def install():
    quay.TERRAINS={k:Terrain(quay.WORLD/k/'terrain_mesh.bin',c) for k,c in quay.CENTERS.items()}
    graphic=Mesh(); collider=Mesh(); vertices=[]
    folder=ROOT/f'assets/biblioteca/local/{ZONE}/modelos';folder.mkdir(parents=True,exist_ok=True)
    ang=math.atan2(21.78-38.93,242.76-101.08);along=np.array([math.cos(ang),0,math.sin(ang)]); out=np.array([-along[2],0,along[0]])
    for site in SITES:
        tag,x,z,y=world(site);delta=np.array([x,y,z])-CENTER
        v,f,n=make_pose(tag).bake()
        def tf(a):return a[:,0,None]*along+a[:,1,None]*[0,1,0]+a[:,2,None]*out
        vertices.append((tf(v)+delta, f, tf(n)))
        if tag=='de_pie':
            graphic.box_outward('placa_raquera',delta+[0,.003,0],(.37,.025,.31))
            collider.box_outward('physics',delta+[0,.55,-.04],(.33,1.10,.26))
        if tag=='sentado_noray':
            graphic.lathe('noray',delta,.37,.45,[(0.,.95),(.03,1.),(.13,1.),(.18,.64),(.42,.58),(.61,.67),(.79,.90),(.92,.95),(1.,.84),(1.,.0)],n=28)
            collider.cylinder('physics',delta,.31,.40,n=12)
        if tag=='sentado_cantil':collider.box_outward('physics',delta+[0,.25,-.03],(.32,.49,.26))
    model=folder/'los_raqueros.glb'; glb(model,graphic,{},'Los Raqueros · bronce')
    g=GLB(*split_glb(model.read_bytes()));ms=g.d['meshes'][0]['primitives']; mat=len(g.d['materials']);g.d['materials'].append({'name':'bronce con patina','pbrMetallicRoughness':{'baseColorFactor':[.79,.82,.77,1.],'roughnessFactor':.63,'metallicFactor':.31}})
    for a,faces,normals in vertices:
        fv=np.cross(a[faces[:,1]]-a[faces[:,0]],a[faces[:,2]]-a[faces[:,0]])
        if np.sum(fv*normals[faces[:,0]])<0:faces=faces[:,[0,2,1]]
        pos=g.attr(a.astype('<f4'),5126,'VEC3',34962); n=g.attr(normals.astype('<f4'),5126,'VEC3',34962)
        i=g.attr(faces.astype('<u4').ravel(),5125,'SCALAR',34963)
        lo,hi=a.min(0),a.max(0);g.d['accessors'][pos].update(min=lo.tolist(),max=hi.tolist())
        color=np.clip(.59+.15*np.sin(a[:,0]*64+a[:,2]*20)+.08*np.sin(a[:,1]*33+a[:,2]*85),.21,.84)
        colors=np.c_[color*.38,color*.55,color*.47,np.ones(len(a))].astype('<f4'); c=g.attr(colors,5126,'VEC4',34962)
        ms.append(dict(attributes={'POSITION':pos,'NORMAL':n,'COLOR_0':c},indices=i,material=mat))
    g.save(model)
    col=folder/'los_raqueros_col.glb';glb(col,collider,{},'Los Raqueros · colisión')
    # The original automatic row put a working bollard in the monument group.
    # Move only that one to the next clear stretch, leaving the others alone.
    p=ROOT/'assets/mapa/zonas/centro/puerto_chico/objetos.json'
    j=json.loads(p.read_text())
    for obj in j['items']:
        if obj['id'].startswith('norays_muelle_cantil_') and 230.<obj['pos_xz'][0]<239.:
            x=241.2; z=round(quay.ez(x)-1.,3)
            obj.update(pos_xz=[x,z],y_offset=round(quay.grade((x,z))-.015,4))
    canon.save(p,j,1)
    p=ROOT/'assets/biblioteca/catalogo/indice.json'; j=json.loads(p.read_text());j['recursos']['modelos'].update({q.stem:q.relative_to(ROOT).as_posix() for q in [model,col]});canon.save(p,j,1)
    p=ROOT/'assets/mapa/indice_zonas.json';j=json.loads(p.read_text());
    if ZONE not in j['zonas']:j['zonas'].append(ZONE);canon.save(p,j)
    p=ROOT/'assets/mapa/zonas'/ZONE;p.mkdir(parents=True,exist_ok=True)
    canon.save(p/'zona.json',dict(id=ZONE,nombre='Los Raqueros',activa=True,version=1));
    canon.save(p/'objetos.json',dict(items=[dict(id='los_raqueros_bronces',story_group='raqueros_bronces',asset_id=model.stem,collision_asset_id=col.stem,collision_layer=4,pos_xz=CENTER[[0,2]].tolist(),snap_to_ground=False)]))


if __name__=='__main__':install()
