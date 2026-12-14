"""Exterior of the clock tower between Santander's historic rail terminals.

Built from cadastral part 38 (4422001VP3131H), PNOA and COACAN photography.
Other parts of the same cadastral record, including train sheds, are not edited.
"""
import json, math, struct
import numpy as np
from PIL import Image, ImageDraw
from shapely import Polygon, Point, box, constrained_delaunay_triangles, intersects_xy, union_all
from shapely.geometry.polygon import orient
from los_reginas import save
from mortera_iglesia import Mesh, MATS, glb
from naves_gamazo import ROOT, raw_group, reference

BASE='20a0143482c953fcda80f3fca9bf9b82d0b75a87'
ASSET='torre_estaciones'; ZONE='centro/'+ASSET
CH=ROOT/'data/processed/world/chunks/c_27_11'
DATA=json.loads((CH/'buildings_and_pois.json').read_text())
PART=next(b for b in DATA['buildings'] if b['ref_catastro']=='4422001VP3131H')['parts'][37]
assert PART['part_id'].endswith('_part38')
RAW=Polygon(PART['outer_ring_local']); ORIGIN=np.asarray(RAW.centroid.coords[0]); AX=np.array([.940214,-.340583]); AX/=np.linalg.norm(AX)
AZ=np.array([-AX[1],AX[0]]); ROT=np.array([AX,AZ]); P=orient(Polygon((np.asarray(RAW.exterior.coords)-ORIGIN)@ROT.T),1)
PREFIX='te_'; MATS.update({PREFIX+k:(v,.90,0,tex) for k,v,tex in [
 ('ashlar','c1b9aa','te_stone'),('trim','e5dfcf','te_stone'),('panel','aaa99d','te_stone'),
 ('tile','c38165','te_tiles'),('glass','3c4645',None),('metal','655d54',None),
 ('clock','ffffff','te_clock'),('finial','858778','te_stone'),('physics','ffffff',None)]})


def textures():
    rng=np.random.default_rng(707)
    h,w=np.indices((256,256)); stone=np.clip(235+rng.normal(0,4,(256,256))-(h%28==0)*10-(((w+(h//28%2)*32)%65==0))*8,0,255).astype('uint8')
    h,w=np.indices((256,256)); tile=np.clip(211+22*np.sin((w%16)*math.pi/16)-25*(h%26==0)+rng.normal(0,5,(256,256)),0,255).astype('uint8')
    clock=Image.new('RGB',(256,256),'#d4cbb6'); d=ImageDraw.Draw(clock)
    d.ellipse((12,12,244,244),fill='#f5ecd6',outline='#827965',width=9)
    for j in range(60):
        a=math.tau*j/60; r=84 if j%5==0 else 98
        d.line((128+104*math.sin(a),128-104*math.cos(a),128+r*math.sin(a),128-r*math.cos(a)),fill='#453c34',width=5 if j%5==0 else 2)
    d.line((73,94,128,128,183,69),fill='#3e3932',width=7);d.ellipse((122,122,134,134),fill='#3e3932')
    return {'te_stone':Image.fromarray(stone).convert('RGB'),'te_tiles':Image.fromarray(tile).convert('RGB'),'te_clock':clock}


def model():
    m,c=Mesh(),Mesh(); ring=list(P.exterior.coords)
    def face(mesh,k,pts,n):mesh.face(PREFIX+k,pts,normal=n)
    for p,q in zip(ring,ring[1:]):
        a,b=np.asarray(p),np.asarray(q); L=np.linalg.norm(b-a); u=(b-a)/L; n=np.array([u[1],-u[0]])
        def xyz(s,y,t=0):
            x,z=a+u*s+n*t;return float(x),float(y),float(z)
        def panel(mesh,k,sh,t=0,uv=None):
            for tri in constrained_delaunay_triangles(sh).geoms:
                pts=list(tri.exterior.coords)[:3]
                mesh.face(PREFIX+k,[xyz(s,y,t) for s,y in pts],[uv(s,y) if uv else ((float((a+u*s)@u))/3.1,-y/3.55) for s,y in pts],normal=(n[0],0,n[1]))
        main=L>8.0; holes=[]
        def window(s,y,w,h,solid=False):
            rect=box(s-w/2,y,s+w/2,y+h); holes.append(rect)
            panel(m,'panel' if solid else 'glass',rect,-.075)
            panel(m,'trim',rect.buffer(.115,join_style=2).difference(rect),.027)
            if not solid:
                for t in (-.21,.21):m.beam('te_metal',xyz(s+t*w,y,-.047),xyz(s+t*w,y+h,-.047),.027)
                m.beam('te_trim',xyz(s-w*.54,y-.02,.06),xyz(s+w*.54,y-.02,.06),.104,.15)
        if main:
            for j,y in enumerate((6.22,9.21,12.21,15.22,18.21,21.21)):
                for i,f in enumerate((.20,.50,.80)):
                    window(f*L,y,1.18,1.54, n[0]<.8 and i==1 and j>0)
            for i,f in enumerate((.15,.34,.66,.85)):
                window(f*L,24.15,.81,1.71,i in (1,2))
            if n[0]>.95:
                s=L*.50;y=25.0;r=.85
                clock=Point(s,y).buffer(r,quad_segs=16)
                panel(m,'trim',clock.buffer(.13).difference(clock),.115)
                panel(m,'clock',clock,.12,lambda x,h:(.5-(x-s)/(2*r),.5-(h-y)/(2*r)))
                for shift in (-1,1):
                    m.beam('te_trim',xyz(s+.72*shift,25.6,.13),xyz(s+1.11*shift,26.58,.13),.22)
        if abs(n[1])>.95:
            # Each short elevation is split into contiguous cadastral edges.
            # Place the three axes in tower coordinates, not per small edge.
            for i,x in enumerate((-3.31,-.05,3.39)):
                dist=(x-a[0])/u[0]
                if not (.76<dist<L-.76):continue
                for j,y in enumerate((6.22,9.21,12.21,15.22,18.21,21.21)):
                    window(dist,y,1.00,1.54,i==1 and j>0)
                window(dist,24.15,.81,1.71,i==1)
        envelope=box(0,1.0,L,26.20)
        panel(c,'physics',envelope)
        panel(m,'ashlar' if main else 'trim',envelope.difference(union_all(holes)))
        for y,h,t in [(4.37,.49,.059),(23.67,.24,.135),(26.05,.26,.25),(26.35,.22,.33)]:
            panel(m,'trim',box(0,y,L,y+h),t)
        # Wrap the projecting cornice so it reads correctly from street and roof.
        for y,t in ((26.05,.25),(26.57,.33)):
            face(m,'trim',[xyz(0,y),xyz(L,y),xyz(L,y,t),xyz(0,y,t)],(0,1 if y>26.4 else -1,0))
    # PNOA shows a hipped tile roof with a central rectangular plant enclosure.
    corners=[(-6.89,26.55,-8.0),(6.51,26.55,-8.0),(6.51,26.55,8.),(-6.89,26.55,8.)]
    S=(0,28.68,-2.28); N=(0,28.68,2.28)
    for pts in ([corners[0],corners[1],S],[corners[1],corners[2],N,S],
                [corners[2],corners[3],N],[corners[3],corners[0],S,N]):
        normal=np.cross(np.subtract(pts[1],pts[0]),np.subtract(pts[2],pts[0]));normal*=1 if normal[1]>0 else -1
        m.face('te_tile',pts,[(x/2.35,z/2.65) for x,_,z in pts],normal=normal);face(c,'physics',pts,normal)
    m.beam('te_tile',S,N,.22,.23)
    m.box_outward('te_panel',(0,28.42,.26),(5.7,2.12,3.6))
    m.box_outward('te_trim',(0,29.49,.26),(5.85,.13,3.76))
    for x in (-5.35,5.25):
        for z in (-6.7,6.7):
            m.box_outward('te_trim',(x,27.04,z),(.83,.78,.79))
            m.lathe('te_finial',(x,27.39,z),.46,1.9,[(0,.76),(.15,1),(.31,.79),(.72,.39),(1,.055)],12)
    return m,c


def native():
    dest=CH/'buildings_mesh.bin'; raw=reference(dest,BASE);off=12; out=bytearray(raw[:12]); checked=0
    rem={0:(4540,4590),9:(22378,22428),10:(4652,4675)}
    for j in range(struct.unpack_from('<I',raw,8)[0]):
        arrays,ix,stop=raw_group(raw,off,(3,3))
        if j not in rem:out+=raw[off:stop]
        else:
            l,r=rem[j];selected=arrays[0][ix[l:r]]; x,y,z=selected.transpose(2,0,1)
            assert intersects_xy(RAW.buffer(.025),x,z).all() and abs(y.max()-(4.47 if j==9 else 27.82))<.01
            keep=np.concatenate([ix[:l],ix[r:]]);checked+=r-l
            out+=struct.pack('<II',len(arrays[0]),keep.size)+b''.join(a.tobytes() for a in arrays)+keep.tobytes()
        off=stop
    assert checked==123 and off==len(raw) and dest.read_bytes() in (raw,out)
    return dest,out


def main():
    dest,out=native(); a,b=model(); tex=textures(); p=ROOT/'assets/biblioteca/local'/ZONE/'modelos';p.mkdir(parents=True,exist_ok=True)
    cp=ROOT/'assets/biblioteca/catalogo/indice.json'; cat=json.loads(cp.read_text())
    for k,mesh,tx in [(ASSET,a,tex),(ASSET+'_col',b,{})]:
        f=p/(k+'.glb');glb(f,mesh,tx,k);cat['recursos']['modelos'][k]=str(f.relative_to(ROOT))
    save(cp,cat,1); ip=ROOT/'assets/mapa/indice_zonas.json'; idx=json.loads(ip.read_text())
    if ZONE not in idx['zonas']:idx['zonas'].append(ZONE);save(ip,idx)
    zp=ROOT/'assets/mapa/zonas'/ZONE;zp.mkdir(parents=True,exist_ok=True)
    save(zp/'zona.json',dict(id=ZONE,nombre='Torre del reloj de las estaciones de Santander',activa=True,version=1))
    save(zp/'objetos.json',dict(items=[dict(id=ASSET,asset_id=ASSET,pos_xz=(ORIGIN+DATA['chunk_center_world_xz']).tolist(),rot_deg=-math.degrees(math.atan2(AX[1],AX[0])),snap_to_ground=False,is_building=True,collision_asset_id=ASSET+'_col',collision_layer=4)]))
    tmp=dest.with_suffix('.new');tmp.write_bytes(out);tmp.replace(dest)


if __name__=='__main__':main()
