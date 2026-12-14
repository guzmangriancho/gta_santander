"""Edificio principal UNEATLANTICO (Isabel Torres 21, PCTCAN).

The cadastral envelope and PNOA roof set the building limits, with the north
entrance referenced to built frontis photos. Exterior only, no recreation of
interiors or changes to either street, the residence, the S-20 or the sports site.
"""
import json,math,struct
import numpy as np
from PIL import Image,ImageDraw,ImageFont
from shapely import intersects_xy, union_all
from shapely.geometry import Polygon,box
from mortera_iglesia import MATS,Mesh
from galeria_culturas import publish as _publish
import galeria_culturas as zoning
from centro_madrazo import polytri
from monumento_incendio import texture
from naves_gamazo import ROOT,raw_group,reference

ASSET='universidad_europea_atlantico';ZONE='penacastillo/'+ASSET
BASE='3e084149ba3f120adae0f2440838b94f2c090583';CH=ROOT/'data/processed/world/chunks/c_17_09'; REF='9214551VP2191C'
O=np.array([-6048.,1111.]);A=np.array([[.840161,-.542337],[.542337,.840161]]);R=math.degrees(math.atan2(.542337,.840161)); EAVE=48.60; ENTRY=37.65
D=json.loads((CH/'buildings_and_pois.json').read_text());MID=np.array(D['chunk_center_world_xz']); B=next(b for b in D['buildings'] if b['ref_catastro']==REF)
RINGS=[Polygon(q['outer_ring_local']) for q in B['parts']]
MATS.update({'uea_'+k:(rgb,rough,m,'uea_'+im if im else None) for k,rgb,rough,m,im in (
 ('plate','ffffff',.92,0,'panel'),('render','dfded6',.94,0,None),('base','95938a',.93,0,None),('roof','a4a196',.96,0,None),('membrane','c9c8bc',.95,0,None),('joint','9a9d99',.85,0,None),('glass','526e7a',.42,.19,None),('darkglass','495f6a',.55,.12,None),('lightglass','69818a',.49,.13,None),('steel','80898a',.65,.18,None),('frame','d2d5cf',.77,.15,None),('awning','555551',.93,0,None),('black','464746',.79,0,None),('plaza','ffffff',.96,0,'paver'),('steps','acab9f',.94,0,None),('brand','ffffff',.93,0,'brand'),('wood','655747',.93,0,None),('physics','ffffff',1,0,None))})
def k(x):return 'uea_'+x

def flat(m,mat,shape,y):
 for t in polytri(shape):m.face(k(mat),[(x,y,z) for x,z in t],normal=(0,1,0))
def vol(m,mat,x,y,z,sx,sy,sz):m.box_outward(k(mat),(x,y,z),(sx,sy,sz))
def beam(m,mat,a,b,w,d=None):m.beam(k(mat),a,b,w,d)

def wall(m,mat,shape,a,b,normal,off=0.,tile=False):
 a,b=np.array(a),np.array(b); uv=(b-a)/np.linalg.norm(b-a); n=np.asarray(normal)
 for t in polytri(shape):
  pts=[(a[0]+uv[0]*u+n[0]*off,y,a[1]+uv[1]*u+n[1]*off) for u,y in t]
  tex=[(u/2.37,(y-34.40)/2.70) for u,y in t] if tile else None
  m.face(k(mat),pts,tex,normal=(n[0],0,n[1]))

def elevation(m,c,a,b,normal,style,base=27.02,lo=35.6,hi=EAVE):
 a,b=np.array(a),np.array(b); d=np.linalg.norm(b-a); u=(b-a)/d;n=np.array(normal)
 def pt(i,y,delta=0):
  x,z=a+u*i+n*delta;return(x,y,z)
 def face(mat,u0,y0,u1,y1,o=0):
  if u1-u0>1e-4 and y1-y0>1e-4:wall(m,mat,box(u0,y0,u1,y1),a,b,n,o,mat=='plate')
 def rod(mat,i,y,I,Y,o,w,d=None):beam(m,mat,pt(i,y,o),pt(I,Y,o),w,d)
 face('base',0,base,d,lo); openings=[]
 if style in ('front','rear','end'):
  rows=(36.49,39.4,42.32,45.26) if style!='end' else (39.4,42.32,45.26)
  count=max(1,round(d/6.3));pitch=d/count
  if d<3:count=0
  for col in range(count):
   x=(col+.5)*pitch; w=min(pitch-.57,4.35) if style!='end' else min(pitch-.72,3.42)
   for j,y in enumerate(rows):
    yt=y+1.46; x0,x1=x-w/2,x+w/2; Y=max(y,lo+.09)
    if yt<=Y+.23:continue
    openings.append(box(x0-.065,Y-.06,x1+.065,yt+.075));face(('glass','darkglass','glass','lightglass')[(col+2*j)%4],x0,Y,x1,yt,-.04)
    for h in (Y-.034,yt+.045):rod('frame',x0-.11,h,x1+.11,h,.075,.10,.19)
    for i in (x0-.054,x1+.054):rod('frame',i,Y-.069,i,yt+.080,.069,.106,.17)
    for t in (.333,.667):rod('steel',x0+t*w,Y,x0+t*w,yt,.002,.044)
 elif style in ('atrium','return','lobby','rear_lobby'):
  L=max(ENTRY if style in ('atrium','return','lobby') else 38.55,lo)
  ncol=max(1,round(d/1.22)); T=hi-.18
  if style=='lobby':T=hi-.09
  if T>L+.2:
   for i in range(ncol):
    u0=d*i/ncol+.033; u1=d*(i+1)/ncol-.034
    if style=='atrium' and i in (0,1,ncol-1):continue
    for j,(s,t) in enumerate(zip(np.linspace(L,T,max(2,round((T-L)/1.72)+1)),np.linspace(L,T,max(2,round((T-L)/1.72)+1))[1:])):
     openings.append(box(u0-.014,s+.012,u1+.014,t-.012));face(('lightglass','glass','darkglass','glass')[i%4],u0,s+.017,u1,t-.017,-.014)
     rod('steel',u0,s,u1,s,.016,.033);rod('steel',u0,s,u0,t,.016,.041)
   for f in (.28,.55,.81):rod('frame',.02,L+(T-L)*f,d-.02,L+(T-L)*f,.016,.052)
   if style=='atrium':
    # A blue and white university mark, drawn for the model, on the solid pier.
    u0=.20;u1=d*2/ncol-.14; v0=L+3.24; v1=min(T-.12,v0+1.75)
    m.face(k('brand'),[pt(i,y,.035) for i,y in ((u0,v0),(u1,v0),(u1,v1),(u0,v1))],[(0,1),(1,1),(1,0),(0,0)],normal=(n[0],0,n[1]))
    for i in (d*.32,d*.47,d*.62):rod('frame',i,L+.055,i,L+2.40,.028,.075)
    rod('frame',d*.268,L+2.40,d*.69,L+2.40,.067,.095)
    for i in (d*.41,d*.54):rod('frame',i,L+.87,i,L+1.22,.082,.035)
 rect=box(0,lo,d,hi)
 wall(m,'plate',rect.difference(union_all(openings)) if openings else rect,a,b,n,0,True)
 wall(c,'physics',box(0,base,d,hi),a,b,n)
 rod('frame',0,hi-.045,d,hi-.045,.035,.105,.115)


def building(m,c):
 # Angles in the survey are within 2cm of square. Retain the three parts,
 # the recessed centre and the rooftop lift body instead of a single block.
 l,r=-35.47,34.14; north,south=-12.54,11.87
 outline=Polygon([(l,north),(-12.42,north),(-12.42,-7.71),(-5.82,-7.71),(-5.82,-1.82),(4.71,-1.82),(4.71,-7.71),(11.31,-7.71),(11.31,north),(r,north),(r,south),(4.72,south),(4.72,8.53),(-5.87,8.53),(-5.87,south),(l,south)])
 for i,(a,b) in enumerate(zip(outline.exterior.coords,list(outline.exterior.coords)[1:])):
  delta=np.subtract(b,a); n=(delta[1],-delta[0])/np.linalg.norm(delta)
  style={0:'front',1:'return',2:'lobby',3:'return',4:'atrium',5:'return',6:'lobby',7:'return',8:'front',9:'end',10:'rear',11:'return',12:'rear_lobby',13:'return',14:'rear',15:'end'}[i]
  lo=34.75 if style in ('rear','end') else 35.89
  elevation(m,c,a,b,n,style,lo=lo)
 flat(m,'roof',outline,EAVE); flat(c,'physics',outline,EAVE)
 # Lower recessed core from the cadastral second volume, merged into the full entrance facade.
 lower=box(-5.82,-7.71,4.71,-1.82);flat(m,'awning',lower,44.12);flat(c,'physics',lower,44.12)
 # The entry is topped with a continuous projecting canopy between the wings.
 can=box(-12.42,-12.56,11.31,-1.80)
 flat(m,'roof',can,48.55); flat(c,'physics',can,48.55)
 for xy,wh in (((-.555,48.23,-12.53),(23.83,.62,.16)),((-.555,48.19,-7.15),(23.78,.48,10.65))):vol(m,'awning',*xy,*wh)
 # Coping and roof equipment, confined to the footprints visible in PNOA.
 for a,b in zip(outline.exterior.coords,list(outline.exterior.coords)[1:]):
  if (a[0] in (-12.42,-5.82,4.71,11.31) and a[1]<0 and b[1]<0):continue
  beam(m,'frame',(a[0],48.78,a[1]),(b[0],48.78,b[1]),.21,.16)
 beam(m,'frame',(-12.42,48.78,-12.53),(11.31,48.78,-12.53),.21,.16)
 core=(-3.51,5.17,.95,6.43)
 x0,x1,z0,z1=core
 for a,b,n in (((x0,z0),(x1,z0),(0,-1)),((x1,z0),(x1,z1),(1,0)),((x1,z1),(x0,z1),(0,1)),((x0,z1),(x0,z0),(-1,0))):
  elevation(m,c,a,b,n,'plain',base=48.58,lo=48.63,hi=51.10)
 flat(m,'membrane',box(x0,z0,x1,z1),51.10);flat(c,'physics',box(x0,z0,x1,z1),51.10)
 for x,z,sx,sz in ((-15.75,4.2,4.5,2.2),(9.25,3.95,4.15,2.30),(15.5,1.76,5.1,2.08),(-19.67,6.9,3.20,2.25),(5.0,8.7,3.10,1.90)):
  vol(m,'frame',x,48.85,z,sx,.42,sz);vol(m,'membrane',x,49.19,z,sx-.13,.30,sz-.13)
  for p in np.linspace(-sx*.35,sx*.35,max(2,int(sx))):
   vol(m,'steel',x+p,49.38,z,.55,.078,.55);m.disc(k('black'),(x+p,49.425,z),.21,(0,1,0),14)
 for x,z in ((-26.2,1.82),(-23.94,1.99),(23.5,5.4),(20.8,-4.45)):
  vol(m,'frame',x,48.85,z,.73,.5,.91);vol(m,'steel',x,49.16,z,.47,.12,.58)


def access(m,c):
 # Preserve both road meshes. The entrance walk fills the local terrain trough.
 # The shallow ramps are visual and physical; the staff/emergency doors stay closed.
 def platform(x0,x1,z0,z1,y0,y1):
  pts=[(x0,y0,z0),(x1,y0,z0),(x1,y1,z1),(x0,y1,z1)];m.face(k('plaza'),pts,normal=(0,1,0));c.face(k('physics'),pts,normal=(0,1,0))
  for a,b in zip(pts,pts[1:]+pts[:1]):
   m.face(k('base'),[(a[0],a[1]-4.4,a[2]),(b[0],b[1]-4.4,b[2]),b,a])
 def rail(x0,z0,x1,z1,h0,h1):
  for f in np.linspace(0,1,max(2,math.ceil(math.hypot(x1-x0,z1-z0)/1.42)+1)):
   x=x0+(x1-x0)*f;z=z0+(z1-z0)*f;y=h0+(h1-h0)*f;beam(m,'steel',(x,y,z),(x,y+.99,z),.048)
  for h in (.15,.53,.99):beam(m,'steel',(x0,h0+h,z0),(x1,h1+h,z1),.043)
  for frac in np.linspace(0,1,max(2,math.ceil(math.hypot(x1-x0,z1-z0)/.28)+1)):
   x=x0+(x1-x0)*frac;z=z0+(z1-z0)*frac;y=h0+(h1-h0)*frac;beam(m,'steel',(x,y+.16,z),(x,y+.94,z),.021)
  q=[(x0,h0,z0),(x1,h1,z1),(x1,h1+1,z1),(x0,h0+1,z0)]; c.face(k('physics'),q);c.face(k('physics'),q[::-1])
 platform(-12.35,11.25,-12.55,-1.78,ENTRY,ENTRY)
 platform(-15.0,14.0,-18.6,-12.55,37.59,ENTRY)
 platform(-5.95,5.05,-24.25,-22.95,37.56,37.73)
 platform(-5.95,5.05,-22.95,-18.6,37.73,37.59)
 for s in (-1,1):
  x=-5.95 if s<0 else 5.05; end=-14.95 if s<0 else 13.95
  rail(x,-23.90,x,-22.95,37.60,37.73);rail(x,-22.95,x,-18.63,37.73,37.59);rail(x,-18.6,end,-18.6,37.59,37.59);rail(end,-18.6,end,-12.66,37.59,ENTRY)
 # Narrow paths along the two front wings, each at the constructed street level.
 for x0,x1 in ((-35.18,-15.),(14.,33.85)):
  platform(x0,x1,-13.83,-12.53,37.65,37.65)
  for i in range(10):
   z=-13.86-i*.40;yt=37.60-i*.133
   p=box(x0,z-.40,x1,z);flat(m,'steps',p,yt)
   beam(m,'steps',(x0,yt-.064,z-.402),(x1,yt-.064,z-.402),.129,.035)
  # Invisible smooth walking ramp just under the step noses, matching stair direction.
  c.face(k('physics'),[(x0,36.26,-17.85),(x1,36.26,-17.85),(x1,37.623,-13.83),(x0,37.623,-13.83)],normal=(0,1,0))
 # Two short exterior seats beside the foyer, off the walking route.
 for x in (-10.05,9.04):
  for ox in (-.75,.75):vol(m,'steel',x+ox,ENTRY+.223,-9.70,.102,.446,.45)
  for dz in (-.19,-.064,.064,.19):vol(m,'wood',x,ENTRY+.462,-9.70+dz,1.84,.066,.103)


def remove_original():
 path=CH/'buildings_mesh.bin'; raw=reference(path,BASE);out=bytearray(raw[:12]);off=12; counts={}
 assert struct.unpack_from('<4sII',raw)==(b'GTAB',2,12)
 cut=union_all(RINGS).buffer(.02)
 for i in range(12):
  p,ix,end=raw_group(raw,off,(3,3));v=p[0];n=intersects_xy(cut,*v[:,[0,2]].T)[ix].sum(1)
  assert not np.any((n>0)&(n<3)),i
  if (n==3).any():
   counts[i]=int((n==3).sum()); keep=ix[n==0];out+=struct.pack('<II',len(v),keep.size)+p[0].tobytes()+p[1].tobytes()+keep.tobytes()
  else:out+=raw[off:end]
  off=end
 assert counts=={3:68,9:68,10:30} and off==len(raw),counts
 return path,out


def textures():
 p=texture((233,232,221),4,2,318);d=ImageDraw.Draw(p);D=p.width
 for yy in (0,D//2):
  d.line((0,yy,D,yy),fill='#aaa89f',width=2)
  for xx in ((0,D//2) if not yy else (D//4,3*D//4)):d.line((xx,yy,xx,yy+D//2),fill='#aaa89f',width=2)
 pad=texture((187,184,174),9,3,335);d=ImageDraw.Draw(pad)
 for k1 in range(0,pad.width,pad.width//5):
  d.line((k1,0,k1,pad.height),fill='#9f9d94',width=2);d.line((0,k1,pad.width,k1),fill='#a8a69b',width=1)
 logo=Image.new('RGB',(320,256),'#e4e2d8');d=ImageDraw.Draw(logo)
 d.rounded_rectangle((63,42,257,193),radius=5,fill='#287d9e',outline='#f7f5ed',width=3)
 d.polygon([(94,172),(151,62),(166,61),(229,172),(208,172),(170,101),(139,151),(179,151),(185,161),(133,161),(127,172)],fill='#fffdf3')
 for y,t,sz in ((25,'UNIVERSIDAD',26),(215,'EUROPEA DEL',23),(241,'ATLÁNTICO',22)):
  d.text((160,y),t,font=ImageFont.truetype('DejaVuSans-Bold.ttf',sz),anchor='mm',fill='#464d4e')
 return {'uea_panel':p,'uea_paver':pad,'uea_brand':logo}


def main():
 assert len(RINGS)==3 and any(p['osm_id']=='way/280076171' for p in B['ground_floor_pois'])
 path,raw=remove_original();m,c=Mesh(),Mesh();building(m,c);access(m,c)
 zoning.ZONE=ZONE;_publish(ASSET,'Universidad Europea del Atlántico',m,c,textures(),O,R,True)
 f=ROOT/'assets/mapa/zonas'/ZONE/'zona.json'
 j=json.loads(f.read_text());j['nombre']='Universidad Europea del Atlántico';zoning.save(f,j)
 path.write_bytes(raw)
if __name__=='__main__':main()
