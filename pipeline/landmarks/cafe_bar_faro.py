"""Café Bar El Faro: complete pavilion, terrace and car park, registered in EPSG:25830.

Uses cadastral footprint 000100500VP31F and hand-traced PNOA imagery; no source
photograph is used as a texture. Run from a normal checkout with NumPy, Pillow,
Shapely >= 2.1. The only replacement of a baked building is c_30_18's GTAB.
"""
from __future__ import annotations
import json, math, struct
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from shapely import Point, Polygon, LineString, intersects_xy
from mortera_iglesia import Mesh, MATS, glb
from hernan_cortes import ground

ROOT=Path(__file__).resolve().parents[2]
ZONE='sardinero/cabo_mayor'
SUB=ROOT/'assets/biblioteca/local'/ZONE
MODEL=SUB/'modelos'
TEX=SUB/'texturas/rotulos/cafe_bar_el_faro'
MASK=ROOT/'game/pilot_coastal_materials/atlas-cafe-faro-suelo.png'
CHUNK=ROOT/'data/processed/world/chunks/c_30_18'
O=np.array([795.850,-3096.730]); U=np.array([.81494,-.57955]); V=np.array([.57955,.81494]); Y=62.99
MASK_ORIGIN=(765,-3170); SPAN=(135,105)
PATIO=Polygon([(774.65,-3099.25),(802.1,-3119.2),(820.9,-3094.8),(792.0,-3074.0)])
PARK=Polygon([(805.7,-3114.3),(836.3,-3134.75),(843.0,-3135.3),(851.7,-3122.7),(852.9,-3119.7),(821.15,-3094.75)])
APRON=Polygon([(842.0,-3135.3),(844.0,-3143.4),(847.4,-3152.9),(853.5,-3158.2),(864.3,-3162.3),(875.3,-3162.2),(885.1,-3158.4),(891.5,-3150.7),(892.5,-3143.0),(887.6,-3136.0),(882.5,-3130.5),(875.4,-3125.9),(867.0,-3120.6),(862.2,-3117.1),(853.0,-3119.5),(849.0,-3124.2)])
# Hand-traced parking-facing barrier sections. Two access gaps, including the wide south gate.
WALLS=[((804.2,-3116.5),(809.8,-3108.3)),((812.6,-3104.6),(816.6,-3099.3)),((819.1,-3096.0),(820.9,-3094.8))]
MATS.update({
'cb_white':('e4e6dd',.86,.02,None),'cb_plinth':('a6a594',.94,0,None),'cb_roof':('ad6b57',.91,.01,None),
'cb_service':('7c827e',.83,.10,None),'cb_glass':('35494d',.37,.23,None),'cb_glass_light':('556b6c',.43,.19,None),
'cb_lowglass':('64807c',.51,.13,None),'cb_hatch':('4b3b34',.82,0,None),'cb_sign':('ffffff',.85,0,'cb_sign'),
'cb_aluminum':('b9c0be',.59,.28,None),'cb_table':('afb4ad',.83,.10,None),'cb_lattice':('e9e6d8',.95,0,None),
'cb_lip':('b7b9ad',.91,0,None),'cb_umbrella':('303c45',.95,0,None),'cb_cabinet':('b8b7a7',.88,.04,None),
'cb_timber':('756a55',.92,0,None),'cb_flag_metal':('adb4b2',.62,.22,None),'cb_flag_red':('a7272c',.85,0,None),
'cb_flag_yellow':('e2b92b',.85,0,None), 'cb_dark':('383d39',.84,.08,None),
})

def world(x,z):return O+U*x+V*z

def point(x,y,z):return (x-O[0],y,z-O[1])

def layer_mesh(local: Mesh)->Mesh:
    m=Mesh()
    for material,verts in local.b.items():
        for x,y,z,nx,ny,nz,u,v in verts:
            p=U*x+V*z;n=U*nx+V*nz
            m.b[material].append((p[0],y,p[1],n[0],ny,n[1],u,v))
    return m

def box(m,mat,x,y,z,w,h,d):m.box_outward(mat,(x,y,z),(w,h,d))

def wall_glass(m,axis,line,start,end,door=False):
    """Frames, glazing with a matte opaque approximation, and lower frosted bands."""
    n=math.ceil((end-start)/1.45); width=(end-start)/n
    def B(mat,t,y,w,h,d=.08):
        box(m,mat,line,y,t,d,h,w) if axis=='x' else box(m,mat,t,y,line,w,h,d)
    for i in range(n):
        l=start+i*width; mid=l+width/2
        is_door=door and i==n//2
        B('cb_glass_light' if i%4==1 else 'cb_glass',mid,Y+1.58,width-.085,2.49,.052)
        B('cb_lowglass',mid,Y+.82,width-.105,.235,.056)
        if is_door:
            B('cb_white',mid,Y+1.29,.055,2.25,.121)
            for dx in [-.14,.14]:B('cb_dark',mid+dx,Y+1.07,.035,.32,.155)
        B('cb_white',l,Y+1.59,.073,2.57,.125)
    B('cb_white',end,Y+1.59,.075,2.57,.125)
    B('cb_white',(start+end)/2,Y+.343,end-start+.04,.095,.128)
    B('cb_white',(start+end)/2,Y+2.85,end-start+.04,.105,.128)

def building():
    m,c=Mesh(),Mesh()
    # Catastro's L: major glazed body and lower opaque back-of-house annex.
    xl,xh,zl,zh=-2.80,6.30,-7.10,7.00
    box(m,'cb_plinth',1.75,Y+.02,-.05,9.09,.62,14.09)
    box(m,'cb_plinth',-5.245,Y+.008,-3.455,4.89,.68,7.29)
    # Only the opaque wing closes the west recess; no dummy upper footprint behind the panes.
    box(m,'cb_service',-5.26,Y+1.44,-3.455,4.87,2.49,7.26)
    box(m,'cb_white',-5.26,Y+2.69,-3.455,5.13,.125,7.62)
    box(m,'cb_service',-5.26,Y+2.775,-3.455,5.06,.05,7.55)
    wall_glass(m,'x',xh,zl,zh)
    wall_glass(m,'x',xl,.24,zh)
    wall_glass(m,'z',zl,xl,xh)
    wall_glass(m,'z',zh,xl,xh,door=True)
    # White slim fascia/eaves and subdued warm flat roof, not the original generic hipped roof.
    box(m,'cb_white',1.75,Y+2.945,-.05,9.68,.215,14.67)
    box(m,'cb_roof',1.75,Y+3.073,-.05,9.62,.048,14.61)
    box(m,'cb_hatch',-7.705,Y+1.15,-2.37,.037,2.24,.96)
    box(m,'cb_white',-7.735,Y+2.32,-2.37,.065,.10,1.05)
    for x,z in [(-5.8,-5.8),(-3.8,-2.1)]:
        box(m,'cb_service',x,Y+2.98,z,.56,.36,.47)
        box(m,'cb_white',x,Y+3.18,z,.66,.095,.58)
    # Main identity applied to the pavilion itself, not a separate floating facade.
    x0,x1=.16,3.45; z=7.071;y0,y1=Y+2.285,Y+2.614
    m.face('cb_sign',[(x0,y0,z),(x1,y0,z),(x1,y1,z),(x0,y1,z)],[(0,1),(1,1),(1,0),(0,0)],normal=(0,0,1))
    m.face('cb_sign',[(6.366,y0,2.3),(6.366,y0,-.99),(6.366,y1,-.99),(6.366,y1,2.3)],[(0,1),(1,1),(1,0),(0,0)],normal=(1,0,0))
    # A dark counter and subdued interior behind tinted mullions. Exterior-only collider.
    box(m,'cb_dark',1.74,Y+.34,-.05,8.89,.115,13.91)
    box(m,'cb_dark',-.43,Y+1.05,-4.25,4.02,1.24,1.21)
    box(m,'cb_hatch',-.43,Y+1.72,-4.25,4.18,.115,1.34)
    for x,z in [(-.65,-.45),(3.87,2.25),(2.63,4.1)]:
        box(m,'cb_hatch',x,Y+1.04,z,.62,.055,.62)
        box(m,'cb_dark',x,Y+.74,z,.04,.58,.05)
    # Exterior-only building: close the visual volumes for gameplay without changing the native street.
    box(c,'physics',1.75,Y+1.39,-.05,9.08,3.26,14.06)
    box(c,'physics',-5.25,Y+1.20,-3.455,4.86,2.88,7.27)
    return layer_mesh(m),layer_mesh(c)

def W(m,mat,a,b,h=0.1,d=None):
    a,b=np.array(a,float),np.array(b,float); v=b-a
    if np.linalg.norm(v)<1e-6:return
    v/=np.linalg.norm(v);u=np.cross(v,[0,1,0] if abs(v[1])<.95 else [1,0,0]);u/=np.linalg.norm(u);u*=h/2
    k=np.cross(v,u)*(d if d is not None else h)/h
    q=[p+delta for p in (a,b) for delta in (-u-k,u-k,u+k,-u+k)]
    for ids in [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]:
        poly=[q[i] for i in ids]; normal=np.mean(poly,axis=0)-(a+b)/2
        m.face(mat,poly,normal=normal)

def at(p,dy=0.):return point(*[p[0],ground(*p)+dy,p[1]])

def terrace():
    m,c=Mesh(),Mesh()
    for a,b in WALLS:
        A,B=np.array(a),np.array(b); length=np.linalg.norm(B-A); n=max(1,round(length/1.82))
        for j in range(n+1):
            p=A+(B-A)*j/n; x,y,z=at(p)
            box(m,'cb_lattice',x,y+.405,z,.31,.96,.31)
            box(m,'cb_lip',x,y+.90,z,.36,.08,.36)
        for j in range(n):
            p=A+(B-A)*j/n; q=A+(B-A)*(j+1)/n; e=(q-p)/np.linalg.norm(q-p)
            r,s=p+e*.14,q-e*.14
            W(m,'cb_lattice',at(r,.16),at(s,.16),.19,.18)
            W(m,'cb_lip',at(r,.73),at(s,.73),.20,.09)
            W(c,'physics',at(p,.37),at(q,.37),.22,.87)
            for row in range(2):
                h=.27+row*.226
                for k in range(5):
                    v=r+(s-r)*(k/5); w=r+(s-r)*((k+1)/5)
                    W(m,'cb_lattice',at(v,h),at(w,h+.225),.046,.055)
                    W(m,'cb_lattice',at(v,h+.225),at(w,h),.046,.055)
    # Contemporary terrace staging: dedicated tubular aluminum, not wood or beach kit.
    local=Mesh(); spots=[]
    for z in [-11.,-7.8,-4.6,-1.4,1.8,5.0,11.8,15.2,18.6]:
        for x in [-12.5,-8.5,9.2,12.6]:
            p=world(x,z); f=Point(p)
            if not PATIO.buffer(-1.45).contains(f) or any(LineString(l).distance(f)<2.1 for l in WALLS):continue
            if -10.6<x<8.9 and -9.9<z<10:continue
            if z>=9.5 and -.8<x<6.0:continue
            spots.append((x,z))
    # South and west seating follows the photo rows; keep a central walking lane open.
    for x,z in [(-8.4,8.9),(-11.6,5.4),(-9.5,12.1),(-5.9,13.3),(4.3,13.6),(7.6,12.0),(5.5,17.0)]:
        p=world(x,z)
        if PATIO.buffer(-1.5).contains(Point(p)) and all(math.hypot(x-u,z-v)>2.35 for u,v in spots):spots.append((x,z))
    for i,(x,z) in enumerate(spots):
        y=ground(*world(x,z))
        box(local,'cb_table',x,y+.729,z,.714,.047,.714)
        for dx,dz in [(-.27,-.27),(.27,-.27),(.27,.27),(-.27,.27)]:
            box(local,'cb_aluminum',x+dx,y+.35,z+dz,.026,.70,.026)
        dirs=[(0,-1),(0,1)] if i%3 else [(-1,0),(1,0)]
        for dx,dz in dirs:
            sx,sz=x+dx*.69,z+dz*.69; gy=ground(*world(sx,sz)); ux,uz=dz,-dx
            box(local,'cb_table',sx,gy+.424,sz,.405,.028,.405)
            for side in [-1,1]:
                for f in [-1,1]:
                    vx=sx+ux*.165*side+dx*.161*f; vz=sz+uz*.165*side+dz*.161*f
                    rise=.78 if f==1 else .423
                    W(local,'cb_aluminum',(vx,gy,vz),(vx+dx*(.022 if f==1 else 0),gy+rise,vz+dz*(.022 if f==1 else 0)),.022)
            for h in [.56,.65,.744]:
                box(local,'cb_aluminum',sx+dx*.181,gy+h,sz+dz*.181,.39 if dx==0 else .026,.035,.39 if dz==0 else .026)
            # Soft collider for physical seats; central corridor and all real gates remain clear.
        tx,tz=world(x,z); yy=ground(tx,tz)
        box(c,'physics',tx-O[0],yy+.35,tz-O[1],.64,.70,.64)
        # Mainly closed umbrellas, as seen in unoccupied/windy terrace photos.
        if i in [1,4,9,14,19]:
            local.cylinder('cb_aluminum',(x,y+.72,z),.017,1.39,8)
            local.lathe('cb_umbrella',(x,y+1.22,z),.102,.96,[(0,.10),(.21,1.),(.77,.70),(1.,.035)],8)
    # Two open navy parasols over the side seating, as photographed; never in a gate.
    for i in [3, min(21,len(spots)-1)]:
        x,z=spots[i];y=ground(*world(x,z));r=1.13
        local.cylinder('cb_aluminum',(x,y+.73,z),.021,1.61,8)
        for j in range(8):
            a=2*math.pi*j/8;b=2*math.pi*(j+1)/8
            v1=(x+r*math.cos(a),y+2.05,z+r*math.sin(a));v2=(x+r*math.cos(b),y+2.05,z+r*math.sin(b));top=(x,y+2.43,z)
            triangle=[top,v1,v2]; vec=np.cross(np.subtract(v1,top),np.subtract(v2,top));vec*=1. if vec[1]>0 else -1.
            local.face('cb_umbrella',triangle,normal=vec)
            local.face('cb_umbrella',[(p[0],p[1]-.023,p[2]) for p in triangle],normal=-vec)
            W(local,'cb_aluminum',(x,y+2.12,z),v1,.011)
    for mat,v in layer_mesh(local).b.items():m.b[mat].extend(v)
    # Simple low, continuous parking-edge curb, anchored to the native terrain.
    for a,b in [((812.2,-3119.5),(835.8,-3134.1)),((822.1,-3094.3),(849.4,-3116.7))]:
        A,B=np.array(a),np.array(b); n=math.ceil(np.linalg.norm(B-A)/2.)
        for i in range(n):
            p=A+(B-A)*i/n;q=A+(B-A)*(i+1)/n
            W(m,'cb_lip',at(p,.105),at(q,.105),.16,.21)
            W(c,'physics',at(p,.072),at(q,.072),.145,.14)
    print('Mesa placements:',len(spots))
    return m,c

def trace_mask():
    """R=parking and lighthouse forecourt; G=terrace concrete; B=faint raised-free bay guides."""
    ratio=8; size=tuple(n*ratio for n in SPAN)
    channels=[Image.new('L',size,0) for i in range(3)]
    def pix(a):return ((a[0]-MASK_ORIGIN[0])*ratio,(a[1]-MASK_ORIGIN[1])*ratio)
    for poly in [PARK,APRON]:ImageDraw.Draw(channels[0]).polygon([pix(p) for p in poly.exterior.coords],fill=255)
    ImageDraw.Draw(channels[1]).polygon([pix(p) for p in PATIO.exterior.coords],fill=255)
    marks=ImageDraw.Draw(channels[2]);
    for a,b,depth,side in [((814.1,-3120.7),(834.8,-3134.),4.55,1),((825.0,-3098.0),(847.8,-3117.1),4.46,-1)]:
        a,b=np.array(a),np.array(b);d=b-a;l=np.linalg.norm(d);d/=l;v=np.array([-d[1],d[0]])*side
        for t in np.arange(0,l+.1,2.56):
            p=a+t*d;q=p+depth*v
            if PARK.buffer(.28).covers(Point((p+q)/2)):
                marks.line([pix(p),pix(q)],fill=124,width=1)
    Image.merge('RGB',channels).save(MASK,optimize=True)

def sign():
    TEX.mkdir(parents=True,exist_ok=True)
    im=Image.new('RGB',(512,80),(55,70,71)); d=ImageDraw.Draw(im)
    font=ImageFont.truetype('DejaVuSans-Bold.ttf',43)
    d.text((256,39),'CAFÉ BAR EL FARO',anchor='mm',font=font,fill=(246,241,221))
    path=TEX/'cafe_bar_el_faro_albedo.png';im.save(path,optimize=True);return im

def remove_old():
    js=json.loads((CHUNK/'buildings_and_pois.json').read_text())
    building=next(b for b in js['buildings'] if b['ref_catastro']=='000100500VP31F')
    assert len(building['parts'])==1 and len(js['buildings'])==1
    poly=Polygon(building['parts'][0]['outer_ring_local']).buffer(.16)
    # The chunk has no other cadastral building; preserve any unrelated faces as-is.
    path=CHUNK/'buildings_mesh.bin';src=path.read_bytes(); magic,ver,n=struct.unpack_from('<4sII',src)
    assert (magic,ver)==(b'GTAB',2)
    at=12; out=bytearray(src[:12]); total=0
    for _ in range(n):
        nv,ni=struct.unpack_from('<II',src,at);at+=8
        vertices=np.frombuffer(src,'<f4',nv*3,at).reshape(-1,3); raw=src[at:at+nv*24];at+=nv*24
        inds=np.frombuffer(src,'<i4',ni,at).reshape(-1,3);at+=ni*4
        inside=intersects_xy(poly,vertices[:,0],vertices[:,2]);drop=inside[inds].all(axis=1)
        total+=int(drop.sum());keep=inds[~drop];out.extend(struct.pack('<II',nv,keep.size));out.extend(raw);out.extend(keep.astype('<i4').tobytes())
    assert at==len(src)
    if total: path.write_bytes(out)
    print('Native Café Bar GTAB triangles removed:',total)

def tint_glazing(path):
    # Patch only the material metadata of the emitted GLB, keeping winding, UVs and its buffer.
    raw=path.read_bytes();size=struct.unpack_from('<I',raw,12)[0]; scene=json.loads(raw[20:20+size]);rest=raw[20+size:]
    for mat in scene['materials']:
        if mat['name'] in ('cb_glass','cb_glass_light'):
            mat['alphaMode']='BLEND'
            mat['pbrMetallicRoughness']['baseColorFactor'][3]=.68 if mat['name']=='cb_glass' else .58
    data=json.dumps(scene,separators=(',',':')).encode();data+=b' '*((-len(data))%4)
    path.write_bytes(struct.pack('<4sII',b'glTF',2,20+len(data)+len(rest))+struct.pack('<I4s',len(data),b'JSON')+data+rest)

def main():
    MODEL.mkdir(parents=True,exist_ok=True)
    im=sign(); b,bc=building(); t,tc=terrace()
    for name,mesh,tex in [('cafe_bar_el_faro',b,{'cb_sign':im}),('cafe_bar_el_faro_col',bc,{}),('terraza_cafe_faro',t,{}),('terraza_cafe_faro_col',tc,{})]:
        glb(MODEL/(name+'.glb'),mesh,tex,'Café Bar El Faro · Catastro/PNOA exterior')
    tint_glazing(MODEL/'cafe_bar_el_faro.glb')
    trace_mask();remove_old()

if __name__=='__main__':main()
