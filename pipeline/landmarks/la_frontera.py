"""Exterior of La Frontera (Cueto). Sources, bounds and QA in docs/LA_FRONTERA.md."""
import math
import struct
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw
from shapely import intersects_xy, union_all
from shapely.geometry import LineString, Point, Polygon, box
from shapely.affinity import translate

from bolera_mateo import save
from club_maritimo import block, casement, panel, ring, xyz
from hernan_cortes import ROOT, WORLD, center, ground, read
from mortera_iglesia import MATS, Mesh, glb
from parque_vaca import ell, forms, native, surface, triangles

CH='c_27_14'; REF='4439203VP3143G'; O=np.array([-824.,-1353.]); ZONE='centro/la_frontera'
ASSET=f'assets/biblioteca/local/{ZONE}/modelos'
ROW=next(b for b in read(WORLD/CH/'buildings_and_pois.json')['buildings'] if b['ref_catastro']==REF)
PARTS=[Polygon(np.array(p['outer_ring_local'])+center(CH)-O) for p in ROW['parts']]
MATS.update({f'lf_{k}':(v,.93,.0,t) for k,v,t in (
 ('plaster','79706d','plaster'),('skirt','5f5550',None),('roof','867e75','tar'),('coping','9b9289',None),
 ('glass','2b393b',None),('trim','554039',None),('metal','343438',None),('wood','735044','plaster'),
 ('brick','ad674b','tile'),('fabric','923e39',None),('awning','bd544a',None),('roofpane','61717a','roofpane'),
 ('patio','aaa092','slabs'),('sett','757171','sett'),('lawn','617a40','plaster'),('board','53443d',None),
 ('cream','c9c0a0',None),('grape','57516b',None),('cyan','38b7c0',None),('green','9ab839',None),
 ('red','a73531',None),('orange','dd742e',None),('gray','6a686b',None),('leaf','506438','plaster'),
 ('leaf2','647841','plaster'),('hedge','4b6334','foliage'),('hedge2','526a3b','foliage'),('wall','857c69','plaster'),('cap','a1947e','plaster'),('silver','a2a49a',None))})


def textures():
    rng=np.random.default_rng(4439); ims={}
    for mat,base,jitter in [('plaster',224,3),('tar',213,6),('slabs',238,4),('sett',213,5),('tile',226,4),('roofpane',204,3),('foliage',199,26)]:
        im=Image.fromarray(np.uint8(np.clip(base+rng.normal(0,jitter,(256,256)),0,255))).convert('RGB');d=ImageDraw.Draw(im)
        if mat=='slabs':
            for px in range(0,256,64):d.line((px,0,px,255),fill=(130,141,114),width=2);d.line((0,px,255,px),fill=(130,141,114),width=2)
        elif mat=='sett':
            for x in (0,128,256):
                for y in (0,128,256):
                    for r in (12,23,35,47,60):
                        d.ellipse((x-r,y-r,x+r,y+r),outline='#8b8984');
        elif mat=='tile':
            for y in range(0,256,18):
                d.line((0,y,255,y),fill='#aeaca6',width=2)
                for x in range((y//18%2)*6,256,12):d.line((x,y,x,y+17),fill='#beb9ad')
        elif mat=='roofpane':
            for x in range(0,256,18):d.line((x,0,x,255),fill='#b2c0c1',width=2)
        ims[mat]=im
    return ims


def p(x,z):return np.array([x,z])-O

def area(q):return Polygon([p(x,z) for x,z in q])

def g(q):return ground(*(np.asarray(q)+O))


@lru_cache(maxsize=1)
def pedestrian_faces():
    src=(WORLD/CH/'pedestrian_mesh.bin').read_bytes()
    magic,version,_,n,k=struct.unpack_from('<4sIIII',src)
    assert magic==b'GTAP' and version>=2
    v=np.frombuffer(src,'<f4',3*n,20).reshape(-1,3).astype(float)
    v[:,[0,2]]+=center(CH)-O
    ix=np.frombuffer(src,'<i4',k,20+40*n).reshape(-1,3); result=[]
    for t in v[ix]:
        q=Polygon(t[:,[0,2]])
        if q.area<1.e-6 or not q.intersects(box(-16,-10,9,23)):continue
        y=np.linalg.solve(np.column_stack((t[:,[0,2]],np.ones(3))),t[:,1]);result.append((q,y))
    return result


def paved_y(q):
    pt=Point(q)
    return max([g(q)]+[float(y@[*q,1]) for f,y in pedestrian_faces() if f.covers(pt)])+.032


def ground_finish(m,c,poly,mat):
    # Drape finishes over the existing collinear GTAP faces, preserving their curb/grade.
    faces=[]
    for outline,y in pedestrian_faces():
        patch=poly.intersection(outline)
        if patch.area<1.e-7:continue
        surface(m,None,patch,lambda q:float(y@[*q,1])+.025,mat,.85)
        faces.append(outline)
    surface(m,c,poly.difference(union_all(faces)),lambda q:g(q)+.038,mat,.70)


def closure(m,c,vertices,height,width,ground_y,hedge=False,smooth=False):
    rng=np.random.default_rng(531)
    edges=np.diff(vertices,axis=0)
    normals=edges[:,[1,0]]*np.array([1.,-1.])/np.linalg.norm(edges,axis=1)[:,None]
    joints=[normals[0],*((n+k)/max(.55,1+float(n@k)) for n,k in zip(normals,normals[1:])),normals[-1]]
    for seg,(a,b) in enumerate(zip(vertices,vertices[1:])):
        edge=b-a; length=np.linalg.norm(edge);t=edge/length;n=np.array([t[1],-t[0]])
        samples=max(1,math.ceil(length/(.48 if hedge else .76)))
        for i in range(samples):
            q,r=a+edge*i/samples,a+edge*(i+1)/samples
            nq,nr=n,n
            if smooth:
                if i==0:nq=joints[seg]
                if i==samples-1:nr=joints[seg+1]
            y,k=ground_y(q),ground_y(r)
            h,j=height,height
            if hedge:
                h+=.073*math.sin(9*i+7*a[0]);j+=.073*math.sin(9*(i+1)+7*a[0])
            if smooth:h,j=height+.06*math.sin(7*q[0]+4*q[1]),height+.06*math.sin(7*r[0]+4*r[1])
            for mesh,mat in ((m,('lf_hedge','lf_hedge2')[i%2] if hedge else 'lf_wall'),(c,'physics')):
                for sign in (-1,1):
                    v,w=q+nq*width/2*sign,r+nr*width/2*sign
                    # Shape of clipped mass in the photos; the wall and hedge have no passable holes.
                    u=width*.12 if hedge else 0.
                    mesh.face(mat,[xyz(v,y-.10),xyz(w,k-.10),xyz(w-nr*u*sign,k+j),xyz(v-nq*u*sign,y+h)],normal=(n[0]*sign,0,n[1]*sign))
                d=width*(.38 if hedge else .5)
                mesh.face(mat if hedge or mesh is c else 'lf_cap',[xyz(q-nq*d,y+h),xyz(r-nr*d,k+j),xyz(r+nr*d,k+j),xyz(q+nq*d,y+h)],normal=(0,1,0))
                if (i in (0,samples-1) and not smooth) or (smooth and ((i==0 and seg==0) or (i==samples-1 and seg==len(edges)-1))):
                    at,yy,hh,sgn=(q,y,h,-1) if i==0 else (r,k,j,1)
                    mesh.face(mat,[xyz(at-n*width/2,yy-.10),xyz(at+n*width/2,yy-.10),xyz(at+n*d,yy+hh),xyz(at-n*d,yy+hh)],normal=(t[0]*sgn,0,t[1]*sgn))
            if hedge:
                for jx in range(3):
                    xx=q+(r-q)*rng.uniform(.05,.95)+n*rng.uniform(-.20,.20)*width
                    yy=ground_y(xx)+height-rng.uniform(0.,.23)
                    ell(m,'lf_hedge2',xyz(xx,yy),(width*.31,.16,.22),n=6,k=4)
            else:m.beam('lf_cap',xyz(q,y+h),xyz(r,k+j),.09,width+.085)


def build():
    m,c,garden,cg=Mesh(),Mesh(),Mesh(),Mesh()
    no_road=translate(union_all(native(CH)[:2]),xoff=-O[0],yoff=-O[1]).buffer(.15)
    no_hard=no_road
    body=PARTS[1]; base=39.88; eave=43.21
    block(m,'lf_plaster',body,base,eave,'lf_roof');block(m,'lf_skirt',body,36.4,base)
    block(c,'physics',body,36.4,eave)
    block(m,'lf_coping',body.buffer(.11,join_style=2),43.10,43.32,'lf_roof')
    # Flat dark roof bounded by a light coping, visible on the PNOA orthophoto.
    nodes=ring(body.buffer(.045,join_style=2));
    for a,b in zip(nodes,nodes[1:]):m.beam('lf_coping',xyz(a,43.36),xyz(b,43.36),.19,.11)
    for x,z in [(-824.8,-1351.8),(-822.2,-1354.3)]:
        q=p(x,z);m.box_outward('lf_skirt',(q[0],43.52,q[1]),(.34,.39,.35))
    # Garden wall: photo confirms the door, steps, dark rail, window and red awning.
    west_a,west_b=p(-831.336,-1354.532),p(-829.216,-1345.891)
    forward=(west_b-west_a)/np.linalg.norm(west_b-west_a); out=np.array([-forward[1],forward[0]])
    at=lambda s,d=0.:west_a+s*forward+d*out
    def rect(a,b,d0,d1):return Polygon([at(a,d0),at(b,d0),at(b,d1),at(a,d1)])
    for s,width,y,h in [(2.9,2.55,41.05,1.32),(6.0,1.27,41.05,2.18)]:
        q=at(s);casement(m,*q,width,y,h,out=out,frame='lf_trim',grid=2)
    for a,b in [(1.55,7.8)]:
        m.face('lf_fabric',[xyz(at(a,.03),42.81),xyz(at(b,.03),42.81),xyz(at(b,1.03),42.27),xyz(at(a,1.03),42.27)],normal=(0,1,0))
        panel(m,'lf_awning',at(a,1.03),at(b,1.03),42.04,42.28,out)
        m.beam('lf_cream',xyz(at(a,1.04),42.22),xyz(at(b,1.04),42.22),.024)
        for s in (a,b):m.beam('lf_metal',xyz(at(s,.04),42.34),xyz(at(s,1.03),42.26),.04)
    for i in range(4):
        q=rect(5.21,6.83,.03,1.68-.33*i);h=39.53+i*.13
        block(garden,'lf_board',q,38.5,h);block(cg,'physics',q,38.45,h)
        garden.beam('lf_silver',xyz(at(5.25,1.68-.33*i),h-.024),xyz(at(6.79,1.68-.33*i),h-.024),.024)
    for s in (5.22,6.82):
        a,b=at(s,.31),at(s,1.62)
        for q,y in [(a,39.92),(b,39.53)]:garden.beam('lf_metal',xyz(q,y),xyz(q,y+.85),.045)
        garden.beam('lf_metal',xyz(a,40.77),xyz(b,40.38),.045)
        cg.beam('physics',xyz(a,40.77),xyz(b,40.38),.05)
    # Northern translucent roof strip; no columns or panels sit on the native road.
    cover=PARTS[0].intersection(box(-10,-12,12,0)).difference(no_road).difference(body.buffer(.015))
    # Keep the small eastern return light, with no inferred door or storefront on the street.
    for sh in forms(cover):
        if sh.area<.2:continue
        roof=lambda q:42.36+.09*(min(0.,max(-8.,q[1]))+4.)
        for q in ring(sh)[:-1]:
            if no_hard.distance(Point(q))<.10:continue
            bottom=max(g(q)-.05,38.7);top=roof(q)-.025
            m.beam('lf_wood',xyz(q,bottom),xyz(q,top),.14);c.beam('physics',xyz(q,bottom),xyz(q,top),.15)
        surface(m,c,sh,roof,'lf_roofpane',.95)
        for t in triangles(sh,1.05):
            m.face('lf_roofpane',[xyz(q,roof(q)-.035) for q in t],normal=(0,-1,0))
        for a,b in zip(ring(sh),ring(sh)[1:]):m.beam('lf_metal',xyz(a,roof(a)),xyz(b,roof(b)),.13,.10)
        for x in np.arange(-8.,8.,.85):
            line=sh.intersection(LineString([(x,-12),(x,0)]))
            lines=[line] if line.geom_type=='LineString' else getattr(line,'geoms',[])
            for edge in lines:
                if edge.geom_type=='LineString' and edge.length>.2:
                    a,b=edge.coords[0],edge.coords[-1];m.beam('lf_wood',xyz(a,roof(a)-.055),xyz(b,roof(b)-.055),.10,.11)
        # The photo looking down the covered terrace shows timber, a long window and benches.
        na,nb=p(-831.336,-1354.532),p(-819.72,-1357.38)
        edge=(nb-na)/np.linalg.norm(nb-na); out_n=np.array([edge[1],-edge[0]])
        q=na+edge*5.6
        casement(m,*q,3.55,41.04,1.48,out=out_n,frame='lf_trim',grid=3)
        for d in (2.06,8.22):
            b=na+edge*d+out_n*.36;y=paved_y(b)
            m.beam('lf_wood',xyz(b-edge*.82,y+.45),xyz(b+edge*.82,y+.45),.39,.085)
            for off in (-.63,.63):
                i=b+edge*off;m.beam('lf_metal',xyz(i,y),xyz(i,y+.43),.09)
        floor=sh.difference(no_hard)
        ground_finish(garden,cg,floor,'lf_sett')
    # Two short rear awnings/annex elements, outside the paved street.
    back=area([(-825.2,-1346.64),(-817.65,-1348.53),(-816.55,-1343.25),(-819.1,-1342.61),(-820.34,-1346.23),(-824.7,-1345.04)]).difference(no_hard)
    for sh in forms(back):
        if sh.area<.35:continue
        block(m,'lf_plaster',sh,37.9,41.30,'lf_roof');block(c,'physics',sh,37.9,41.30)
    # Garden footprint traced from the same PNOA view, with gravel/turf beyond the paver axis.
    plot=area([(-838.7,-1358.35),(-832.75,-1359.23),(-831.31,-1354.5),(-829.14,-1345.80),(-820.09,-1347.7),(-819.4,-1340.6),(-827.2,-1337.95),(-836.3,-1335.9),(-837.9,-1343.35)]).difference(no_hard).difference(body.buffer(.005)).difference(cover).difference(back)
    slabs=area([(-835.18,-1357.6),(-831.4,-1358.38),(-828.79,-1346.1),(-826.77,-1340.4),(-831.51,-1339.57),(-833.55,-1346.47)])
    ground_finish(garden,cg,plot.intersection(slabs),'lf_patio')
    ground_finish(garden,cg,plot.difference(slabs),'lf_lawn')
    # Continuous clipped hedge along the long west edge and beside the stair return.
    # The opening toward the street stays clear; the south wall stops at the garden gate.
    for chain,h,w,is_hedge in [([(-838.16,-1356.0),(-838.05,-1352.35),(-837.57,-1347.4),(-837.10,-1343.70),(-836.76,-1340.44)],1.43,.69,True),
        ([(-835.92,-1336.75),(-832.65,-1337.46),(-831.18,-1337.82)],.87,.28,False),
        ([(-829.59,-1338.29),(-827.19,-1338.91),(-823.80,-1340.00)],.87,.28,False),
        ([(-835.63,-1337.13),(-833.69,-1337.59)],1.25,.61,True)]:
        nodes=[p(*v) for v in chain]
        assert not LineString(nodes).buffer(w*.52).intersects(no_hard),chain
        closure(garden,cg,nodes,h,w,paved_y,is_hedge)
    # PNOA: the dense northern return screens the tables from Jorge Sepulveda.
    # Stop on the west side of the walked entrance, not at the parcel line.
    screen=[p(-838.28,-1355.95),p(-838.61,-1356.87),p(-838.53,-1357.44),p(-837.96,-1357.91),p(-836.65,-1358.10)]
    assert not LineString(screen).buffer(.52).intersects(no_hard)
    closure(garden,cg,screen,2.06,1.01,paved_y,True,smooth=True)
    closure(garden,cg,[at(7.83,.51),at(8.51,1.26),at(8.94,1.28)],1.64,1.10,paved_y,True)
    # Set back the photographed garden gate within the wall break, without changing the north entrance.
    a,b=p(-831.18,-1337.82),p(-829.59,-1338.29);d=(b-a)/np.linalg.norm(b-a)
    for q in (a,b):
        y=paved_y(q)
        for mesh,mat in ((garden,'lf_board'),(cg,'physics')):mesh.beam(mat,xyz(q,y-.02),xyz(q,y+1.21),.135)
    closure(garden,cg,[a+d*.09,b-d*.09],.96,.105,paved_y)
    for f in np.linspace(.08,.92,13):
        q=a+f*(b-a);y=paved_y(q);garden.beam('lf_board',xyz(q,y+.04),xyz(q,y+1.14),.075)
    # Octagonal parasols, small café tables and bright moulded seats, not copied imagery.
    for i,(x,z,shade) in enumerate([(-834.66,-1355.37,'cream'),(-837,-1352.28,'grape'),(-834.01,-1351.13,'cream'),(-831.48,-1342.33,'cream'),(-834.25,-1339.9,'red'),(-828.29,-1341.57,'grape'),(-826.7,-1343.25,'red'),(-824.75,-1341.31,'gray'),(-830.65,-1338.6,'cream')]):
        q=p(x,z);y=paved_y(q)
        if not plot.buffer(.03).covers(Point(q)):continue
        r=1.25+.07*(i%3);top=y+2.49
        garden.beam('lf_metal',xyz(q,y),xyz(q,top),.043)
        rr=[q+r*np.array([math.cos(j*math.tau/8+.2*i),math.sin(j*math.tau/8+.2*i)]) for j in range(8)]
        for a,b in zip(rr,rr[1:]+rr[:1]):
            tri=[xyz(q,top),xyz(a,y+2.1),xyz(b,y+2.1)]; garden.face('lf_'+shade,tri,normal=(0,1,0));garden.face('lf_'+shade,tri,normal=(0,-1,0))
            garden.beam('lf_metal',xyz(q,top-.025),xyz(a,y+2.095),.014)
        garden.beam('lf_metal',xyz(q,y+.025),xyz(q,y+.70),.078)
        garden.cylinder('lf_patio',(q[0],y+.69,q[1]),.48,.058,14)
        for j in range(3):
            angle=j*math.tau/3+i*.68; t=q+.75*np.array([math.cos(angle),math.sin(angle)]); s=paved_y(t)
            mat='lf_'+['red','green','cyan','orange'][(i+j)%4]; front=(q-t)/.75
            garden.box(mat,(t[0],s+.43,t[1]),(.39,.072,.38),math.pi/2-angle)
            back=t-.18*front;garden.box(mat,(back[0],s+.67,back[1]),(.39,.34,.045),math.pi/2-angle)
            for a in (-.15,.15):
                for b in (-.14,.14):
                    d=t+a*front+b*np.array([-front[1],front[0]]);garden.beam('lf_silver',xyz(d,s),xyz(d,s+.44),.022)
    return {'la_frontera_pub':m,'la_frontera_pub_col':c,'la_frontera_jardin':garden,'la_frontera_jardin_col':cg}


def native_update():
    # Keep all native vertex payloads. Only the 23 local triangles disappear.
    fp=WORLD/CH/'buildings_mesh.bin';data=fp.read_bytes();out=bytearray(data[:12]);offset=12;removed=[]
    assert struct.unpack_from('<4sII',data)==(b'GTAB',2,12)
    mask=union_all(PARTS).buffer(.026)
    for _ in range(12):
        n,i=struct.unpack_from('<II',data,offset);offset+=8
        v=np.frombuffer(data,'<f4',3*n,offset).reshape(-1,3);raw=data[offset:offset+24*n];offset+=24*n
        ix=np.frombuffer(data,'<i4',i,offset).reshape(-1,3);offset+=4*i
        vv=v[ix];xz=vv[:,:,[0,2]]+center(CH)-O
        kill=intersects_xy(mask,xz[:,:,0],xz[:,:,1]).all(1)&(vv[:,:,1].min(1)>33.6)&(vv[:,:,1].max(1)<44.1)
        removed.append(int(kill.sum()));keep=ix[~kill];out+=struct.pack('<II',n,keep.size)+raw+keep.tobytes()
    assert offset==len(data)
    if any(removed):
        assert removed==[10,0,0,0,0,0,0,0,0,10,3,0],removed
        fp.write_bytes(out)
    fp=WORLD/CH/'terrain_canopy.bin';s=fp.read_bytes();magic,n=struct.unpack_from('<4sI',s)
    assert magic==b'GTAV' and n in (43,44) and len(s)==8+24*n
    rows=[s[i:i+24] for i in range(8,len(s),24)]; x,z=-820.75,-1343.75
    keep=[b for b in rows if math.hypot(struct.unpack('<6f',b)[0]+center(CH)[0]-x,struct.unpack('<6f',b)[2]+center(CH)[1]-z)>.025]
    assert len(keep)==43
    if n==44:fp.write_bytes(struct.pack('<4sI',magic,43)+b''.join(keep))


def main():
    meshes=build(); folder=ROOT/ASSET;folder.mkdir(parents=True,exist_ok=True); images=textures()
    for k,m in meshes.items():glb(folder/(k+'.glb'),m,images,k)
    native_update()
    site=ROOT/'assets/mapa/zonas'/ZONE;site.mkdir(parents=True,exist_ok=True)
    items=[dict(id='cueto_frontera_pub',asset_id='la_frontera_pub',pos_xz=O.tolist(),snap_to_ground=False,is_building=True,collision_asset_id='la_frontera_pub_col',collision_layer=4,ref_catastro=REF),
           dict(id='cueto_frontera_jardin',asset_id='la_frontera_jardin',pos_xz=O.tolist(),snap_to_ground=False,is_building=False,collision_asset_id='la_frontera_jardin_col',collision_layer=2),
           dict(id='cueto_frontera_palmera',asset_id='palmera_piquio',pos_xz=[-820.75,-1343.75],scale=.86,snap_to_ground=True,is_building=False)]
    save(site/'zona.json',dict(id=ZONE,nombre='La Frontera, Cueto',activa=True,version=1));save(site/'objetos.json',dict(items=items))
    path=ROOT/'assets/biblioteca/catalogo/indice.json';d=read(path);d['recursos']['modelos'].update({k:f'{ASSET}/{k}.glb' for k in meshes});save(path,d,1)
    path=ROOT/'assets/mapa/indice_zonas.json';d=read(path)
    if ZONE not in d['zonas']:d['zonas'].append(ZONE);save(path,d)
    path=ROOT/'game/scripts/assets/FacadeBuilder.gd';s=path.read_text()
    if REF not in s:path.write_text(s.replace('const CUSTOM_LANDMARK_PART_IDS := {\n','const CUSTOM_LANDMARK_PART_IDS := {\n'+f'\t"ES.SDGC.BU.{REF}_part2": true,\n',1))

if __name__=='__main__':main()
