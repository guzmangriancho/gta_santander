"""Whole Adif / Renfe passenger pavilion, excluding the separate service wing and track sheds.

Cadastral 4422001VP3131H parts 20 and 30; adjoining part 18 is untouched.
COACAN photo archive for entrance and trim, IGN PNOA for the two hipped roofs.
"""
import json, math, struct
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from shapely import Polygon, box, constrained_delaunay_triangles, intersects_xy, union_all
from shapely.geometry.polygon import orient
from torre_estaciones import AX, ROT, ORIGIN, DATA, CH, ROOT, raw_group, reference, Mesh, MATS, glb, save, textures

BASE='1deb5b5849b6329b4de5d447c1e8b60cf0b9f6ab'
ASSET='pabellon_renfe_santander'; ZONE='centro/'+ASSET
B=next(b for b in DATA['buildings'] if b['ref_catastro']=='4422001VP3131H')
RAW=union_all([Polygon(B['parts'][i]['outer_ring_local']) for i in (19,29)])
P=orient(Polygon((np.asarray(RAW.exterior.coords)-ORIGIN)@ROT.T),1)
MATS.update({'rn_'+k:(v,.91,0,t) for k,v,t in [
 ('stucco','e0c2ac','te_stone'),('trim','ddd4be','te_stone'),('tile','b36c50','te_tiles'),
 ('glass','424646',None),('recess','8f8173',None),('steel','b9b2a7',None),('sill','9c9081','te_stone'),
 ('sign','ffffff','rn_sign'),('frieze','ffffff','rn_frieze'),('physics','ffffff',None)]})


def materials():
    out=textures()
    for name,text,col,bg,size in [
        ('sign','SANTANDER  ·  adif','#353c36','#ddd9c7',105),
        ('frieze','RED NACIONAL DE LOS FERROCARRILES ESPAÑOLES','#746f60','#c4b7a0',38)]:
        im=Image.new('RGB',(1440,150),bg);d=ImageDraw.Draw(im)
        d.text((720,74),text,font=ImageFont.truetype('DejaVuSansCondensed-Bold.ttf',size),fill=col,anchor='mm');out['rn_'+name]=im
    return out


def model():
    m,c=Mesh(),Mesh()
    def face(obj,k,pts,n,uv=None):obj.face('rn_'+k,pts,uv,n)
    for p,q in zip(P.exterior.coords,list(P.exterior.coords)[1:]):
        a,b=np.asarray(p),np.asarray(q); L=np.linalg.norm(b-a);u=(b-a)/L;n=np.array([u[1],-u[0]])
        def xyz(s,y,t=0):
            x,z=a+s*u+t*n;return float(x),float(y),float(z)
        def panel(obj,k,area,t=0,uv=None):
            for tri in constrained_delaunay_triangles(area).geoms:
                pts=list(tri.exterior.coords)[:3]
                face(obj,k,[xyz(s,y,t) for s,y in pts],(n[0],0,n[1]),[uv(s,y) if uv else (s/3.9,-y/3.9) for s,y in pts])
        shapes=[]
        front=n[0]>.95 and L>6
        hall=front and abs(a[1]-b[1])>18 and -58<((a[1]+b[1])/2)<-33
        def window(s,y,w,h,recess=.12,cols=2,rows=3):
            rect=box(s-w/2,y,s+w/2,y+h);shapes.append(rect)
            panel(m,'glass',rect,-recess)
            panel(m,'trim',rect.buffer(.13,join_style=2).difference(rect),.026)
            for j in range(1,cols+1):
                x=s+w*(j/(cols+1)-.5);m.beam('rn_steel',xyz(x,y,-recess+.018),xyz(x,y+h,-recess+.018),.033)
            for j in range(1,rows+1):
                yy=y+h*j/(rows+1);m.beam('rn_steel',xyz(s-w/2,yy,-recess+.02),xyz(s+w/2,yy,-recess+.02),.033)
            if recess>.3:
                for x,d in ((s-w/2,1),(s+w/2,-1)):
                    v=np.array([u[0]*d,0,u[1]*d]);face(m,'recess',[xyz(x,y),xyz(x,y+h),xyz(x,y+h,-recess),xyz(x,y,-recess)],v)
        if hall:
            for s in np.linspace(1.67,L-1.67,6):
                window(s,7.48,2.10,3.57,.65,2,3)
                window(s,4.05,1.99,2.78,.52,1,1)
        elif L>4.1:
            for s in np.linspace(L/max(4,2*round(L/3.25)),L-L/max(4,2*round(L/3.25)),max(2,round(L/3.25))):
                window(s,8.51,1.04,1.46,cols=1,rows=1)
                if front:window(s,4.56,1.10,1.75,cols=2,rows=2)
        wall=box(0,1.0,L,11.75)
        panel(m,'stucco',wall.difference(union_all(shapes)));panel(c,'physics',wall)
        for y,h,t in [(3.72,.48,.055),(11.12,.36,.17),(11.53,.20,.25)]:
            panel(m,'trim',box(0,y,L,y+h),t)
        if hall:
            for s in np.linspace(.1,L-.1,7):
                m.beam('rn_trim',xyz(s,4.02,.16),xyz(s,11.21,.16),.34,.33)
            for y,h,k in [(11.23,.22,'frieze')]:
                panel(m,k,box(.25,y,L-.25,y+h),.39,lambda s,yy:(1-(s-.25)/(L-.50),1-(yy-y)/h))
            top=[xyz(.2,7.48,-.15),xyz(L-.2,7.48,-.15),xyz(L-.2,7.48,.84),xyz(.2,7.48,.84)]
            face(m,'trim',top,(0,1,0));face(m,'trim',[xyz(.2,6.88,.8),xyz(L-.2,6.88,.8),xyz(L-.2,7.48,.8),xyz(.2,7.48,.8)],(n[0],0,n[1]))
            s0,s1=L*.50-4.4,L*.50+4.4
            panel(m,'sign',box(s0,6.91,s1,7.46),.812,lambda s,y:(1-(s-s0)/(s1-s0),1-(y-6.91)/.55))
    # Two contiguous hipped bays. Clip facets to the full surveyed perimeter at the step.
    for lo,hi,bx,tx in [(-74.66,-54.8,1.50,19.05),(-54.8,-22.17,1.46,19.03)]:
        extent=P.intersection(box(bx-.3,lo,tx+.3,hi)); cx=(bx+tx)*.5
        zs=min((hi-lo)*.48,(tx-bx)*.43); a=lo+zs; b=hi-zs
        r0=(cx,14.24,a);r1=(cx,14.24,b);y=11.72
        d=[(bx-.32,y,lo),(tx+.32,y,lo),(tx+.32,y,hi),(bx-.32,y,hi)]
        for pts in ([d[0],d[1],r0],[d[1],d[2],r1,r0],[d[2],d[3],r1],[d[3],d[0],r0,r1]):
            poly=Polygon([(x,z) for x,_,z in pts]).intersection(extent); o=np.array(pts[0]); n=np.cross(np.subtract(pts[1],o),np.subtract(pts[2],o));n*=1 if n[1]>0 else -1
            for t in constrained_delaunay_triangles(poly).geoms:
                arr=[(x,o[1]-(n[0]*(x-o[0])+n[2]*(z-o[2]))/n[1],z) for x,z in list(t.exterior.coords)[:3]]
                face(m,'tile',arr,n,[(x/2.1,z/2.0) for x,_,z in arr]);face(c,'physics',arr,n)
        m.beam('rn_tile',r0,r1,.13,.14)
    for x,z in [(17.9,-23.4),(17.9,-60.3),(11.,-73.5),(2.6,-23.45)]:
        m.box_outward('rn_trim',(x,12.1,z),(.49,.85,.49));m.lathe('rn_trim',(x,12.52,z),.31,.99,[(0,1),(.17,1),(.19,.81),(.72,.39),(1,.062)],8)
    return m,c


def native():
    dest=CH/'buildings_mesh.bin';raw=reference(dest,BASE);off=12;out=bytearray(raw[:12]); checked=0
    ranges={0:[(4254,4264),(4308,4316),(4402,4424)],9:[(22092,22102),(22146,22154),(22240,22262)],10:[(4572,4574),(4599,4608)]}
    for j in range(struct.unpack_from('<I',raw,8)[0]):
        arrays,ix,stop=raw_group(raw,off,(3,3))
        if j not in ranges:out+=raw[off:stop]
        else:
            keep=np.ones(len(ix),dtype=bool)
            for l,r in ranges[j]:
                x,y,z=arrays[0][ix[l:r]].transpose(2,0,1)
                assert intersects_xy(RAW.buffer(.022),x,z).all() and y.max()<11.91
                keep[l:r]=False;checked+=r-l
            out+=struct.pack('<II',len(arrays[0]),ix[keep].size)+b''.join(a.tobytes() for a in arrays)+ix[keep].tobytes()
        off=stop
    assert checked==91 and off==len(raw) and dest.read_bytes() in (raw,out)
    return dest,out


def install():
    dest,changed=native();m,c=model(); p=ROOT/'assets/biblioteca/local'/ZONE/'modelos';p.mkdir(parents=True,exist_ok=True)
    cp=ROOT/'assets/biblioteca/catalogo/indice.json';cat=json.loads(cp.read_text())
    for name,mesh,tx in [(ASSET,m,materials()),(ASSET+'_col',c,{})]:
        f=p/(name+'.glb');glb(f,mesh,tx,name);cat['recursos']['modelos'][name]=str(f.relative_to(ROOT))
    save(cp,cat,1);ip=ROOT/'assets/mapa/indice_zonas.json';idx=json.loads(ip.read_text())
    if ZONE not in idx['zonas']:idx['zonas'].append(ZONE);save(ip,idx)
    z=ROOT/'assets/mapa/zonas'/ZONE;z.mkdir(parents=True,exist_ok=True)
    save(z/'zona.json',dict(id=ZONE,nombre='Pabellón norte de la estación de Santander',activa=True,version=1))
    save(z/'objetos.json',dict(items=[dict(id=ASSET,asset_id=ASSET,pos_xz=(ORIGIN+DATA['chunk_center_world_xz']).tolist(),rot_deg=-math.degrees(math.atan2(AX[1],AX[0])),snap_to_ground=False,is_building=True,collision_asset_id=ASSET+'_col',collision_layer=4)]))
    tmp=dest.with_suffix('.new');tmp.write_bytes(changed);tmp.replace(dest)


if __name__=='__main__':install()
