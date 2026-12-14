"""Add the surveyed low planted beds of Plaza de Italia; keep the existing paving."""
import json
import math
import random
from mortera_iglesia import MATS, Mesh, glb
from monumento_incendio import skin, texture
from naves_gamazo import ROOT
from los_reginas import save

ZONE='sardinero/plaza_italia'; ASSET='plaza_italia_jardineras'; ORIGIN=(1494.,-1095.)
# EPSG:25830 PNOA pixel edges on the 0.25 m raster. Corner grades from
# physics rays against the existing sidewalk mesh, NW, NE, SE, SW.
BEDS=(
 (161,208,370,394,10.19,9.84,9.80,10.21,.32),
 (240,283,375,399,9.68,9.46,9.45,9.65,.32),
 (303,338,380,402,9.40,9.31,9.31,9.40,.31),
 (159,216,420,446,10.13,9.71,9.70,10.02,.29),
 (239,284,423,451,9.61,9.44,9.40,9.58,.30),
 (306,326,430,454,9.37,9.32,9.28,9.33,.26),
 (422,456,401,435,9.18,9.16,9.18,9.21,.30),
 (393,409,355,380,9.20,9.15,9.18,9.21,.28),
 (170,219,456,472,9.96,9.67,9.65,9.94,.24),
 (223,276,458,474,9.64,9.41,9.39,9.58,.24),
 (280,337,461,477,9.40,9.27,9.27,9.36,.24),
 (426,503,466,479,9.24,9.16,9.16,9.25,.23),
)
MATS.update({f'pi_{k}':(c,r,0,t) for k,c,r,t in (
 ('rim','767471',.91,None),('lip','92918b',.91,None),('soil','ffffff',.98,'pi_soil'),('sod','ffffff',.97,'pi_sod'),('herb','818c5b',.98,None),('grey','9b9f88',.99,None),('twig','786b58',.98,None),('wood','a27f54',.88,None),('dark','535552',.88,None),('leaf','778454',.97,None),('white','ededdf',.78,None))})

def model():
 m,k=Mesh(),Mesh();rng=random.Random(65133)
 for i,(a,b,c,d,nw,ne,se,sw,h) in enumerate(BEDS):
  def pos(u,v,dy):
   x,z=1408+(a+(b-a)*u)*.25,-1205+(c+(d-c)*v)*.25
   y=(1-v)*(nw+(ne-nw)*u)+v*(sw+(se-sw)*u)
   return x-ORIGIN[0],y+dy,z-ORIGIN[1]
  outside=[(0,0),(1,0),(1,1),(0,1)];du=.16/((b-a)*.25);dv=.16/((d-c)*.25)
  inside=[(du,dv),(1-du,dv),(1-du,1-dv),(du,1-dv)]
  def q(mesh,mat,points,normal,uv=None):
   mesh.face(mat,[pos(*p) for p in points],uv,normal=normal)
  for j,(dx,dz) in enumerate(((0,-1),(1,0),(0,1),(-1,0))):
   a1,b1=outside[j],outside[(j+1)%4]; c1,d1=inside[j],inside[(j+1)%4]
   q(m,'pi_rim',[(*a1,-.23),(*b1,-.23),(*b1,h-.041),(*a1,h-.041)],(dx,0,dz))
   q(m,'pi_lip',[(*a1,h-.043),(*b1,h-.043),(*b1,h),(*a1,h)],(dx,0,dz))
   q(m,'pi_lip',[(*a1,h),(*b1,h),(*d1,h),(*c1,h)],(0,1,0))
   q(m,'pi_rim',[(*c1,h),(*d1,h),(*d1,h-.09),(*c1,h-.09)],(-dx,0,-dz))
   q(k,'physics',[(*a1,-.20),(*b1,-.20),(*b1,h),(*a1,h)],(dx,0,dz))
  q(m,'pi_sod' if i in (0,2,3,5,6,7) else 'pi_soil',[(*p,h-.051) for p in inside],(0,1,0),[(u*(b-a)/13,v*(d-c)/13) for u,v in inside])
  q(k,'physics',[(*p,h) for p in outside],(0,1,0))
  for j in range(max(12,int((b-a)*(d-c)/71))):
   u,v=rng.uniform(.053,.947),rng.uniform(.13,.87); x,y,z=pos(u,v,h-.054)
   s=rng.uniform(.16,.39);t=rng.uniform(.15,.43)
   if i in (0,3,6,7) and j%4:continue
   skin(m,'pi_grey' if j%3==0 else 'pi_herb',[(x,y,z,s*.54,s*.48),(x,y+t*.48,z,s,s*.78),(x+.08,y+t,z,s*.13,s*.12)],lambda p:p,n=6,ripple=.16,phase=j)
  if i in (0,1,3,4,6,8,9,10,11):
   for j in range(3 if i>=8 else 1):
    u=.19+.31*j if i>=8 else .54; x,y,z=pos(u,.60,h-.045); hh=rng.uniform(1.55,2.05)
    skin(m,'pi_twig',[(x,y,z,.071,.07),(x+.03,y+hh*.63,z-.02,.05,.047),(x+.09,y+hh,z-.07,.034,.033)],lambda p:p,n=7)
    for l in range(4):
     t=l*math.tau/4+rng.uniform(-.26,.26); cx,cz=x+.52*math.cos(t),z+.52*math.sin(t)
     m.beam('pi_twig',(x+.035,y+hh*.56,z),(cx,y+hh*.98,cz),.048,.037)
     skin(m,'pi_leaf',[(cx,y+hh*.84,cz,.22,.19),(cx,y+hh*1.05,cz,.47,.38),(cx+.08,y+hh*1.23,cz,.12,.12)],lambda p:p,n=8,ripple=.14,phase=l)
  if i in (0,1,3,4,10):
   x,y,z=pos(.52,.011,h+.042)
   for t in (-.12,0,.12):m.box_outward('pi_wood',(x,y,z+t),(2.50,.064,.103))
   for t in (-.92,.92):m.box_outward('pi_dark',(x+t,y-.13,z),(0.068,.21,.37))
 for x,y,z in [pos for pos in ((1469.6,10.04,-1116.10),(1484.5,9.67,-1092.50),(1508.4,9.27,-1113.25),(1513.0,9.45,-1091.50))]:
  x-=ORIGIN[0];z-=ORIGIN[1]
  m.cylinder('pi_dark',(x,y-.09,z),.067,4.35,10)
  m.box_outward('pi_dark',(x+.19,y+4.20,z),(.49,.095,.15));m.box_outward('pi_white',(x+.22,y+4.15,z),(.35,.04,.095))
 return m,k

def main():
 m,k=model(); catp=ROOT/'assets/biblioteca/catalogo/indice.json'; cat=json.loads(catp.read_text())
 out=ROOT/'assets/biblioteca/local'/ZONE/'modelos';out.mkdir(parents=True,exist_ok=True)
 tx={'pi_soil':texture((102,94,77),13,3,741), 'pi_sod':texture((105,119,73),13,7,742)}
 for id,mesh,tex in ((ASSET,m,tx),(ASSET+'_col',k,{})):
  path=out/(id+'.glb'); glb(path,mesh,tex,id);cat['recursos']['modelos'][id]=str(path.relative_to(ROOT))
 save(catp,cat,1); ip=ROOT/'assets/mapa/indice_zonas.json';idx=json.loads(ip.read_text())
 if ZONE not in idx['zonas']:idx['zonas'].append(ZONE);save(ip,idx)
 zp=ROOT/'assets/mapa/zonas'/ZONE;zp.mkdir(parents=True,exist_ok=True)
 save(zp/'zona.json',dict(id=ZONE,nombre='Jardineras de Plaza de Italia',activa=True,version=1))
 save(zp/'objetos.json',dict(items=[dict(id=ASSET,asset_id=ASSET,pos_xz=list(ORIGIN),rot_deg=0,snap_to_ground=False,collision_asset_id=ASSET+'_col',collision_layer=4)]))
if __name__=='__main__':main()
