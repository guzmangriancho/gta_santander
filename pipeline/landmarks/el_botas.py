"""El Botas, José del Río Sainz, after the José Villalobos y Miñor bronze."""
import math,json
from PIL import ImageDraw,ImageFont
from mortera_iglesia import MATS,Mesh,glb
from monumento_incendio import skin,limb,texture,spin
from naves_gamazo import ROOT
from los_reginas import save

ASSET='el_botas'; ZONE='sardinero/'+ASSET; POS=(2039.2,-708.5); Y=21.35
RT=-.31
B,P,D,K,T='pick_bronze','pick_patina','pick_dark','pick_caliza','pick_cartela'
MATS.update({B:('5c6760',.70,.22,'bronze'),P:('738678',.74,.20,'bronze'),D:('454f48',.78,.18,'bronze'),K:('c9c4b1',.94,0,'stone'),T:('ffffff',.95,0,'plaque')})

def body(p):
    a,b,c=spin(p,RT);return a,Y+b,c

def dress(m,mat,rows,n=25,ripple=.08):skin(m,mat,rows,body,n=n,ripple=ripple)
def cord(m,mat,rows,n=12,ripple=.09):limb(m,mat,rows,body,n=n,ripple=ripple)

def box(m,k,at,size):
    x,y,z=at;w,h,d=(s/2 for s in size)
    p=[(x+a*w,y+b*h,z+c*d) for b in (-1,1) for a,c in ((-1,-1),(1,-1),(1,1),(-1,1))]
    for f,n in zip(((0,1,2,3),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)),((0,-1,0),(0,1,0),(0,0,-1),(1,0,0),(0,0,1),(-1,0,0))):
        m.face(k,[body(p[i]) for i in f],normal=spin(n,RT))

def model():
    m,c=Mesh(),Mesh()
    for mesh,k in ((m,K),(c,'physics')):box(mesh,k,(0,.108,0),(1.53,.85,1.38))
    box(m,K,(0,.553,0),(1.57,.069,1.41));box(m,D,(0,.632,0),(1.27,.102,1.13))
    for x0,z0,x1,z1 in ((-.24,.26,-.21,.12),(.275,-.14,.215,-.04)):
        dress(m,D,[(x0,.683,z0+.079,.157,.24),(x0,.731,z0+.079,.16,.24),(x0,.81,z0+.064,.148,.216),(x0,.915,z0-.014,.13,.13),(x0,.99,z0-.044,.123,.12),(x1,1.25,z1,.14,.126),(x1,1.42,z1,.165,.149),(x1,1.51,z1,.175,.151)],23,.08)
        dress(m,B,[(x1,1.43,z1,.163,.141),(x1,1.57,z1-.012,.177,.163),(x1*.92,1.77,z1-.021,.181,.157),(x1*.86,2.10,z1-.022,.196,.167),(x1*.61,2.26,0,.178,.173)],24,.12)
        cord(m,P,[((x0-.115,.80,z0+.16),.013),((x0,.79,z0+.283),.013),((x0+.108,.80,z0+.169),.013)],9,.16)
    # Long heavy coat with its offset seam, double lapels, buttons and lower pockets.
    dress(m,B,[(.02,1.97,-.01,.422,.213),(.02,2.08,-.01,.421,.221),(.014,2.37,.015,.395,.23),(.005,2.65,.034,.379,.224),(-.022,2.89,.033,.385,.218),(-.062,3.085,.020,.352,.196),(-.093,3.22,.039,.204,.144),(-.107,3.28,.052,.124,.113)],37,.12)
    for sides in (((-.24,3.205,.116),(-.31,3.00,.162),(-.232,2.94,.209),(.027,2.67,.258),(-.072,2.95,.257)),((.052,3.198,.149),(.193,3.10,.155),(.13,2.997,.221),(.2,2.945,.218),(-.13,2.698,.255))):
        for i in range(1,len(sides)-1):m.face(P,[body(sides[j]) for j in (0,i,i+1)],normal=spin((0,.1,1),RT))
        cord(m,D,[(p,.014) for p in sides],8,.12)
    for y in (2.18,2.38,2.57,2.75):
        for x in (-.102,.112):m.disc(P,body((x,y,.24)),.027,spin((0,0,1),RT),12)
    for x in (-.255,.268):cord(m,D,[((x-.07,2.28,.197),.012),((x+.069,2.34,.204),.012)],7)
    cord(m,B,[((.205,3.094,.026),.128),((.335,3.036,.040),.162),((.405,2.965,.044),.142),((.443,2.77,.025),.123),((.457,2.55,.021),.109),((.475,2.315,.046),.106)],19,.13)
    cord(m,P,[((.474,2.33,.049),.093),((.479,2.251,.079),.09),((.464,2.168,.078),.052)],14,.07)
    box(m,D,(.398,2.26,.039),(.125,.30,.068));box(m,P,(.391,2.259,.085),(.101,.26,.022))
    for j in range(4):cord(m,B,[((.422+j*.028,2.277,.134),.017),((.427+j*.026,2.208,.127),.014)],7)
    cord(m,B,[((-.335,3.071,.041),.137),((-.414,2.889,.070),.125),((-.435,2.752,.130),.116),((-.421,2.804,.285),.109),((-.397,2.978,.421),.080)],19,.12)
    cord(m,P,[((-.397,2.964,.413),.071),((-.374,3.034,.461),.083),((-.357,3.079,.456),.053)],15)
    for j in range(4):cord(m,B,[((-.42+j*.029,3.00,.493),.018),((-.405+j*.024,3.053,.517),.019)],7)
    # Pipe held up in the bent right hand, with a raised bowl.
    cord(m,D,[((-.393,3.037,.488),.030),((-.363,3.073,.52),.034),((-.351,3.116,.53),.035)],12)
    cord(m,D,[((-.365,3.077,.51),.014),((-.337,3.131,.488),.014),((-.291,3.202,.449),.009)],9)
    # Inclined portrait, hair, nose, ears and brow.
    dress(m,B,[(-.115,3.22,.075,.10,.105),(-.138,3.31,.111,.101,.105),(-.159,3.365,.141,.111,.127),(-.174,3.434,.116,.134,.145),(-.176,3.526,.081,.144,.137),(-.173,3.615,.05,.128,.121),(-.173,3.667,.038,.079,.078),(-.168,3.682,.032,.038,.054)],27,.065)
    dress(m,D,[(-.174,3.482,-.015,.135,.062),(-.182,3.558,-.013,.146,.083),(-.174,3.644,.019,.124,.110),(-.168,3.686,.037,.066,.078)],29,.113)
    cord(m,P,[((-.174,3.525,.194),.028),((-.180,3.451,.257),.036),((-.179,3.418,.239),.021)],12)
    cord(m,D,[((-.22,3.391,.209),.010),((-.175,3.382,.222),.012),((-.135,3.385,.199),.009)],9)
    for s in (-1,1):
        cord(m,D,[((-.171+s*.023,3.511,.208),.013),((-.171+s*.085,3.513,.191),.015)],8)
        cord(m,B,[((-.171+s*.135,3.446,.085),.027),((-.171+s*.144,3.507,.085),.028)],9)
    box(c,'physics',(0,1.99,0),(.84,2.74,.67))
    m.face(T,[body(p) for p in ((-.738,.017,.692),(.738,.017,.692),(.738,.478,.692),(-.738,.478,.692))],[(0,1),(1,1),(1,0),(0,0)],normal=spin((0,0,1),RT))
    return m,c

def main():
    m,c=model(); d=ROOT/'assets/biblioteca/local'/ZONE/'modelos'; d.mkdir(parents=True,exist_ok=True)
    panel=texture((205,200,179),23,8,65); draw=ImageDraw.Draw(panel)
    for y,st,z in ((52,'JOSÉ DEL RÍO SAINZ',21),(121,'POETA DEL MAR',26),(188,'1884 · 1964',24)):
        font=ImageFont.truetype('DejaVuSerif.ttf',z);draw.text((128,y),st,anchor='mm',font=font,fill=(103,101,92),stroke_width=0)
    panel=panel.resize((512,320)); tex={'bronze':texture((184,203,186),35,13,65),'stone':texture((205,200,179),23,8,65),'plaque':panel}
    cat=ROOT/'assets/biblioteca/catalogo/indice.json';cc=json.loads(cat.read_text())
    for k,mesh,t in ((ASSET,m,tex),(ASSET+'_col',c,{})):
        f=d/(k+'.glb');glb(f,mesh,t,k);cc['recursos']['modelos'][k]=str(f.relative_to(ROOT))
    save(cat,cc,1);idx=ROOT/'assets/mapa/indice_zonas.json';data=json.loads(idx.read_text())
    if ZONE not in data['zonas']:data['zonas'].append(ZONE);save(idx,data)
    z=ROOT/'assets/mapa/zonas'/ZONE;z.mkdir(parents=True,exist_ok=True)
    save(z/'zona.json',dict(id=ZONE,nombre='Monumento a José del Río Sainz, El Botas',activa=True,version=1))
    save(z/'objetos.json',dict(items=[dict(id=ASSET,asset_id=ASSET,pos_xz=list(POS),snap_to_ground=False,collision_asset_id=ASSET+'_col',collision_layer=4)]))

if __name__=='__main__':main()
