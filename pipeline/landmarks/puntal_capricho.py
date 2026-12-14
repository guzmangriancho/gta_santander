"""The second, blue-and-white Puntal kiosk. The sand and generic POI stay put."""
import math
from puntal_tricio import Mesh, MATS, bake, block, lean, pair, register, sign

ZONE='puntal/capricho'
ANCHOR=(2941.,666.)
ANGLE=27.6
MATS.update({key:(col,.93,0,texture) for key,col,texture in [
    ('cap_white','faf0d6',None),('cap_blue','124289',None),('cap_blue_edge','0c285b',None),
    ('cap_grey','888a84',None),('cap_brown','776653',None),('cap_seam','b3aaa1',None),
    ('cap_glass','493b2f',None),('cap_counter','beab91',None),('cap_deck','c0ad8a',None),
    ('cap_rope','b2aa8d',None),('cap_red','ba3034',None),('cap_yellow','e2b548',None),
    ('cap_sign','ffffff','cap_sign')]})


def yroof(x):return 7.1-abs(x+2.03)*.204


def flat_box(m,c):
    pair(m,c,'cap_deck',-6.82,7.92,3.26,3.97,-4.69,5.52)
    for k,z in enumerate((5.52,5.86)):
        pair(m,c,'cap_deck',-.98,1.76,3.31,3.80-.17*k,z,z+.35)


def front(m,c):
    # Low blue stripe, open bar apertures, and a passage into the right bay.
    for x0,x1 in [(-6.74,-2.03),(-1.86,1.77)]:
        pair(m,c,'cap_white',x0,x1,3.68,4.83,2.85,3.03)
        block(m,'cap_blue',x0,x1,4.17,4.29,3.031,3.055)
        block(m,'cap_counter',x0,x1,4.83,4.92,2.74,3.16)
    for x in (-6.74,-2.0,1.78):
        pair(m,c,'cap_white',x-.075,x+.075,4.82,6.11,2.82,3.06)
        block(m,'cap_blue_edge',x-.042,x+.042,4.93,5.97,3.058,3.075)
    pair(m,c,'cap_white',-6.77,-6.57,3.66,6.11,-4.42,2.88)
    pair(m,c,'cap_white',-6.57,2.63,3.67,6.11,-4.54,-4.33)
    pair(m,c,'cap_white',2.56,2.75,3.66,6.11,-4.43,2.73)
    pair(m,c,'cap_glass',-6.45,2.44,3.82,6.04,.37,.61)
    for y in (4.94,5.27,5.61):
        block(m,'cap_counter',-6.36,2.30,y,y+.07,.61,.79)
        for i in range(28):
            x=-6.24+i*.30; h=.13+.025*((i*7)%4)
            m.cylinder(('cap_grey','cap_rope','cap_brown','cap_blue')[(i*3+int(y*11))%4],(x,y+.07,.72),.035,h,8)
    pair(m,c,'cap_white',-6.14,2.31,5.94,6.15,2.74,3.35)
    lean(m,c,'cap_blue',-6.19,2.32,2.97,4.10,6.18,5.96)
    block(m,'cap_blue',-6.19,2.32,5.79,5.99,4.06,4.16)


def roofs(m,c):
    for a,b,mat in [(-6.95,-2.03,'cap_grey'),(-2.03,2.93,'cap_brown')]:
        p=[(a,yroof(a),-4.77),(b,yroof(b),-4.77),(b,yroof(b),3.07),(a,yroof(a),3.07)]
        for mesh,key in [(m,mat),(c,'physics')]:
            mesh.face(key,p,normal=((yroof(a)-yroof(b))/(b-a),1,0))
        for z,side in [(-4.77,-1),(3.07,1)]:
            m.face('cap_white',[(a,6.07,z),(b,6.07,z),(b,yroof(b),z),(a,yroof(a),z)],normal=(0,0,side))
            m.beam('cap_white',(a,yroof(a),z),(b,yroof(b),z),.075,.103)
        for i in range(1,8):
            x=a+(b-a)*i/8; y=yroof(x)+.019
            m.beam('cap_seam',(x,y,-4.75),(x,y,3.06),.018,.014)
    m.beam('cap_blue_edge',(-2.03,7.14,-4.77),(-2.03,7.14,3.07),.10,.08)
    block(m,'cap_glass',-4.41,-4.08,6.66,7.28,-1.99,-1.66)
    block(m,'cap_grey',-4.47,-4.02,7.24,7.32,-2.05,-1.60)
    return sign(m,'cap_sign','CHIRINGUITO EL CAPRICHO',-4.57,.46,6.29,6.62,3.093,'#efeadc','#14417b')


def wing(m,c):
    # Lighter side canopy with open bays and the continuous blue valance.
    lean(m,c,'cap_white',2.71,7.98,-4.65,5.44,6.30,5.79)
    block(m,'cap_blue',2.72,7.97,5.58,5.76,5.36,5.48)
    pair(m,c,'cap_white',2.70,7.92,3.67,4.63,5.31,5.48)
    block(m,'cap_blue',2.70,7.92,4.12,4.25,5.481,5.51)
    pair(m,c,'cap_white',7.76,7.93,3.66,4.61,-4.47,5.35)
    for x,z in [(2.79,5.36),(5.27,5.36),(7.82,5.36),(7.82,1.94),(7.82,-1.26),(7.82,-4.47)]:
        pair(m,c,'cap_white',x-.075,x+.075,4.57,5.80+(5.36-z)*.048,z-.075,z+.075)
    for z in (-2.0,1.14):
        pair(m,c,'cap_counter',4.22,6.45,4.72,4.78,z-.39,z+.39)
        for x in (4.43,6.22):block(m,'cap_white',x-.04,x+.04,3.97,4.74,z-.28,z+.27)
        for dz in (-.78,.78):
            block(m,'cap_blue',4.69,5.97,4.38,4.43,z+dz-.14,z+dz+.14)
            for x in (4.76,5.89): block(m,'cap_white',x-.035,x+.035,3.97,4.40,z+dz-.11,z+dz+.11)
    for x,z in [(-.68,7.35),(.53,7.96),(1.92,7.35)]:
        m.cylinder('cap_white',(x,3.34,z),.061,1.16,10)
    for y in (4.12,4.39):
        for x0,z0,x1,z1 in [(-.68,7.35,.53,7.96),(.53,7.96,1.92,7.35)]:
            for j in range(5):
                def rope(t):return (x0+(x1-x0)*t,y-.11*math.sin(t*math.pi),z0+(z1-z0)*t)
                m.beam('cap_rope',rope(j/5),rope((j+1)/5),.023)


def flag(m):
    x,z=-2.10,3.13
    m.cylinder('cap_white',(x,3.70,z),.067,5.24,12)
    for row,(y0,y1,mat) in enumerate(((7.91,8.07,'cap_red'),(8.07,8.38,'cap_yellow'),(8.38,8.53,'cap_red'))):
        for k in range(8):
            def pt(i,y): return (x+i*.149,y-i*.018,z+.13*math.sin(i*.98))
            t=[pt(k,y0),pt(k+1,y0),pt(k+1,y1),pt(k,y1)]
            m.face(mat,t,normal=(0,0,1)); m.face(mat,t,normal=(0,0,-1))


def build():
    m,c=Mesh(),Mesh()
    flat_box(m,c); front(m,c); img=roofs(m,c); wing(m,c); flag(m)
    for mesh in (m,c):bake(mesh,ANGLE)
    return m,c,{'cap_sign':img}


if __name__=='__main__':
    m,c,tex=build(); register(ZONE,'Chiringuito El Capricho',[('puntal_capricho',ANCHOR,m,c,tex)])
