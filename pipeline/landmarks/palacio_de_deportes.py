"""Palacio de Deportes de Santander, exterior. Run from any directory.

Steel shell and glazed concourse from the published building photos and plans.
OSM way 786247222 supplies the ground plan; Catastro 5037078VP3153G gives the
replacement parcel and height envelope. Existing project plaza remains intact.
"""
from __future__ import annotations

import argparse
import json
import math
import struct
from pathlib import Path

import numpy as np
from shapely import constrained_delaunay_triangles, intersects_xy, prepare, union_all
from shapely.geometry import LineString, Polygon, shape as geojson_shape
from PIL import Image, ImageDraw

import el_sardinero as mesh

ROOT = Path(__file__).resolve().parents[2]
LANDMARK = ROOT / 'game/landmarks/palacio_de_deportes'
CHUNK = ROOT / 'data/processed/world/chunks/c_30_14'
FOLDER = Path('assets/biblioteca/local/sardinero/palacio_de_deportes/modelos')
ZONE = 'sardinero/palacio_de_deportes'
NAME = 'palacio_de_deportes'
REF = '5037078VP3153G'
# Crown is biased toward the broad end; the other end tapers into the park.
C = np.array([449.0, -1495.8])
Y = 9.65
PLAZA_ID = "5753759"
SEG = 128
MATS = {
    'metal0': ('a8aeb0', .37, .62, 'panel'),
    'metal1': ('b1b5b5', .38, .63, 'panel'),
    'metal2': ('a0a8ab', .39, .59, 'panel'),
    'metal3': ('b5b9b8', .38, .61, 'panel'),
    'metal4': ('a7acae', .38, .61, 'panel'),
    'lining': ('57636b', .49, .34, None),
    'seal': ('36434b', .73, .16, None),
    'glass0': ('577681', .30, .41, 'glass'),
    'glass1': ('45646f', .32, .37, 'glass'),
    'aluminum': ('aab6b9', .37, .55, None),
    'concrete': ('b1aaa0', .90, .06, None),
    'paving': ('bcbbb5', .95, .00, None),
    'door': ('51504c', .60, .25, 'door'),
    'tail_door': ('b9b6ac', .56, .18, 'door'),
    'skylight': ('496b7a', .34, .42, None),
    'physics': ('ffffff', 1., 0., None),
}


def texture_set():
    panel = Image.new('RGB', (128, 64)); d = ImageDraw.Draw(panel)
    for i in range(64):
        n = int(218 + 13 * math.sin(i / 63 * math.pi))
        d.line((0, i, 128, i), fill=(n, n, n))
    d.line((0, 0, 127, 0), fill=(135, 140, 144), width=2)
    d.line((0, 0, 0, 63), fill=(155, 160, 166), width=2)
    d.line((0, 2, 127, 2), fill=(245, 245, 246))
    glass = Image.new('RGB', (128, 96)); d = ImageDraw.Draw(glass)
    for y in range(96):
        g = round(228 - 73 * (y / 95) ** 1.5)
        d.line((0, y, 127, y), fill=(g - 8, g, g + 7))
    d.polygon([(8, 4), (34, 4), (82, 94), (63, 94)], fill=(193, 205, 213))
    door = Image.new('RGB', (256, 128), '#cfc7bc'); d = ImageDraw.Draw(door)
    for x in (1, 64, 128, 192, 254): d.line((x, 0, x, 127), fill='#676968', width=2)
    for x in (25, 89, 153, 217):
        d.rectangle((x, 15, x + 8, 91), fill='#455563')
        d.rectangle((x + 15, 68, x + 20, 72), fill='#666665')
    return dict(panel=panel, glass=glass, door=door)


def radial_outline():
    poly = Polygon(json.loads((LANDMARK / 'planta_osm.json').read_text())['outline_xz'])
    assert poly.is_valid and 6500 < poly.area < 10000
    rays = []
    for i in range(SEG):
        theta = 2 * math.pi * i / SEG
        v = np.array([math.cos(theta), math.sin(theta)])
        p = poly.boundary.intersection(LineString([C, C + 220 * v]))
        assert p.geom_type == 'Point', p
        rays.append(np.array([p.x, p.y]) - C)
    return np.asarray(rays)


def make_mesh(rays):
    visual, physical = mesh.Mesh(), mesh.Mesh()
    uv = [(0, 1), (1, 1), (1, 0), (0, 0)]
    walk = [(1., -2.0), (1., 0.0), (.95, 1.55), (.89, 3.3), (.844, 5.10)]
    # The shell rolls under to meet the inward-raked glazing. The inward curve
    # uses multiple bands so the reflection and silhouette change continuously.
    shell = [(.844, 5.10), (.895, 5.45), (.956, 6.25), (.992, 7.5), (1.0, 9.0),
             (.983, 10.75), (.947, 12.5), (.891, 14.2), (.819, 15.8), (.719, 17.15),
             (.608, 18.2), (.478, 19.03), (.332, 19.65), (.17, 20.02), (.0, 20.15)]

    def pt(i, profile, lift=0.):
        ray = rays[i % SEG]; u, v = ray / np.linalg.norm(ray)
        r, h = profile
        tail = max(0., -u) ** 2 * min(1., np.linalg.norm(ray)/82.)
        # Western end rises out of the glass at a much lower height.
        h *= 1. - .51 * tail * r ** 1.15
        x, z = r * ray
        return (float(x), Y + h + lift, float(z))

    def quad(a, b, lo, hi):
        return [pt(a, lo), pt(b, lo), pt(b, hi), pt(a, hi)]

    def outward(i, q):
        # Winding around the plan is clockwise when viewed from above.
        n = np.cross(np.subtract(q[1],q[0]), np.subtract(q[-1],q[0]))
        p = np.mean(np.asarray(q),axis=0)
        # Preserve down-facing rolled-under skin; its outward component is radial.
        return n if np.dot(n[[0,2]],p[[0,2]]) >= 0 else -n

    # The 2024 Cantabria orthophoto locates the mouth at the actual tip of
    # the OSM roof outline, not at its northwest flank. Fit a chord a short
    # distance inward from the tip; the ground photo controls the recess.
    outline = Polygon(json.loads((LANDMARK / 'planta_osm.json').read_text())['outline_xz'])
    tip = np.asarray(min(outline.exterior.coords))
    direction = tip - C; direction /= np.linalg.norm(direction)
    side = np.array([direction[1], -direction[0]])
    at_tip = tip - direction*2.4
    chord = outline.intersection(LineString([at_tip-side*35, at_tip+side*35]))
    midpoint = np.asarray(chord.interpolate(.5, normalized=True).coords[0]) - C
    axis = np.array([direction[0], 0., direction[1]])
    cross = np.array([side[0], 0., side[1]])
    face = np.array([midpoint[0], Y, midpoint[1]])
    def local(p): return np.array(p)-face
    def at(u,d,y):
        p=face+cross*u-axis*d; p[1]=y; return p
    def yard(p): return plaza_height(C+np.asarray(p)[[0,2]])
    def boundary(profile):
        return np.array([local(pt(i,profile)) for i in range(SEG)])
    def back_at(u,outline):
        ux=outline@cross; dd=-outline@axis
        hits=[]
        for i in range(SEG):
            j=(i+1)%SEG; a,b=ux[i]-u,ux[j]-u
            if a*b<=0. and abs(b-a)>1e-8:
                t=-a/(b-a); hits.append(dd[i]*(1.-t)+dd[j]*t)
        assert hits, u
        return min(hits)+.42
    fit,offset=plaza_plane()
    def plaza_height(world): return float(fit[0]+(world-offset)@fit[1:])
    rim=boundary((.95,1.55))
    assert chord.geom_type == "LineString" and 11.5 < chord.length < 13.4
    width, rise, frame = chord.length*.5-.64, 4.9, .64
    rear_scale, recess = .63, 6.0
    n=32
    # Cut the aperture through the sloping steel as well as the glass.
    # Work in a sheared portal frame (s along facade, h above plaza, d inward).
    # Half-space clipping preserves texture coordinates and matching collision.
    def portal_coord(p):
        return np.array([(p-face)@cross, p[1]-yard(p), -(p-face)@axis])
    arc=np.array([(math.cos(math.pi*(1-i/n))*width,
                   math.sin(math.pi*(1-i/n))*rise) for i in range(n+1)])
    planes=[(np.array([0.,0.,1.]),-9.),(np.array([0.,0.,-1.]),-16.)]
    for a,b in zip(arc,arc[1:]):
        dx,dy=b-a; h=np.array([dy,-dx,0.]); planes.append((h,h[:2]@a))
    planes.extend([(np.array([1.,0.,0.]),-width),(np.array([-1.,0.,0.]),-width)])
    def carve(points, coords):
        poly=[(np.array(p),np.array(tex),portal_coord(np.array(p))) for p,tex in zip(points,coords)]
        outside=[]
        for basis,limit in planes:
            if len(poly)<3: break
            dp=[v[2]@basis-limit for v in poly]
            if min(dp)>=-1e-8: continue
            if max(dp)<=1e-8:
                outside.append(poly); return outside
            neg=[]; pos=[]
            for k,a in enumerate(poly):
                l=(k+1)%len(poly); b=poly[l]; v,w=dp[k],dp[l]
                if v>=-1e-8: pos.append(a)
                if v<=1e-8: neg.append(a)
                if v*w< -1e-16:
                    hit=tuple(x+(y-x)*v/(v-w) for x,y in zip(a,b)); pos.append(hit); neg.append(hit)
            if len(neg)>=3: outside.append(neg)
            poly=pos
        return outside
    surf=[]
    def emit_quad(points,coords,material,normal):
        for k in range(1,len(points)-1):
            ids=(0,k,k+1); pp=[points[j] for j in ids]; tt=[coords[j] for j in ids]
            surf.append(pp)
            for poly in carve(pp,tt):
                pts=[v[0] for v in poly]; tex=[v[1] for v in poly]
                # Mesh.face only accepts triangles and quads. Clipping can
                # produce a pentagon; triangulate instead of dropping its end.
                for k in range(1,len(pts)-1):
                    ids=(0,k,k+1)
                    q=[pts[j] for j in ids]
                    visual.face(material,q,[tex[j] for j in ids],normal=normal)
                    physical.face('physics',q,normal=normal)
    def ray_shell(start):
        direction=-axis.copy(); direction[1]=yard(start+direction)-yard(start)
        edge1=surfaces[:,1]-surfaces[:,0]; edge2=surfaces[:,2]-surfaces[:,0]
        pvec=np.cross(direction,edge2); det=np.sum(edge1*pvec,axis=1)
        invd=np.divide(1.,det,out=np.zeros_like(det),where=np.abs(det)>1e-8)
        tvec=start-surfaces[:,0]; u=np.sum(tvec*pvec,axis=1)*invd
        qvec=np.cross(tvec,edge1); v=qvec@direction*invd
        t=np.sum(edge2*qvec,axis=1)*invd
        return t[(u>=-1e-7)&(v>=-1e-7)&(u+v<=1.+1e-7)&(t>.05)&(t<47)]

    for layer, (lo, hi) in enumerate(zip(shell, shell[1:])):
        for i in range(SEG):
            q = quad(i,i+1,lo,hi)
            if hi[0] == 0.: q.pop()
            # A consistent color per full panel, independently of mesh subdivision.
            material = 'metal' + str((i//3 + layer*7 + ((i//9+layer//3)*3)) % 5)
            if layer < 2 and ((i//5 + layer)%3 == 0): material = 'lining'
            tex = [((i % 3)/3,1),((i % 3+1)/3,1),((i % 3+1)/3,0),((i % 3)/3,0)]
            a=portal_coord(np.asarray(q[0])); b=portal_coord(np.asarray(q[1]))
            if layer<9 and (abs(a[0])<18 or abs(b[0])<18) and min(a[2],b[2])<54:
                emit_quad(q,tex[:len(q)],material,outward(i,q))
            else:
                visual.face(material,q,tex[:len(q)],normal=outward(i,q))
                physical.face('physics',q,normal=outward(i,q))
                for k in range(1,len(q)-1): surf.append([q[0],q[k],q[k+1]])
    surfaces=np.asarray(surf)

    # The west entrance replaces this sector of concourse. Leaving the ring
    # behind it makes the glazing slice visibly through the arch from the side.
    portal_start, portal_end = 58, 63
    # Seven entrances distributed around the low public concourse, recessed behind its mullions.
    door_centers = [5, 23, 40, 58, 76, 94, 112]
    for i in range(SEG):
        if portal_start <= i < portal_end:
            continue
        entrance = any(min((i-k)%SEG,(k-i)%SEG)<2 for k in door_centers)
        for row,(lo,hi) in enumerate(zip(walk,walk[1:])):
            q=quad(i,i+1,lo,hi)
            mat='concrete' if row==0 else 'door' if entrance and row<3 else ('glass1' if i%5==0 else 'glass0')
            visual.face(mat,q,uv,normal=outward(i,q))
        physical.face('physics',quad(i,i+1,walk[0],walk[-1]),normal=outward(i,quad(i,i+1,walk[0],walk[-1])))
        visual.beam('aluminum',pt(i,walk[1]),pt(i,walk[-1]),.075)
        visual.beam('seal',pt(i,shell[0]),pt(i+1,shell[0]),.17)
        for ring in walk[1:4]:
            visual.beam('aluminum',pt(i,ring),pt(i+1,ring),.055)

    # Narrow longitudinal skylight strips follow the curved top, not a floating sheet.
    envelope = []
    for radius,height in reversed(shell):
        if radius>.89: break
        envelope.append((radius,height))
    # At +X/-X, radii are measured separately, so the continuous crown follows the asymmetric shell.
    for angle in (0,SEG//2):
        for k in range(len(envelope)-1):
            lo,hi = envelope[k:k+2]
            a,b = np.array(pt(angle,lo,.12)),np.array(pt(angle,hi,.12))
            if np.linalg.norm(a-b)<.01: continue
            q = [(a[0],a[1],a[2]-1.7),(b[0],b[1],b[2]-1.7),(b[0],b[1],b[2]+1.7),(a[0],a[1],a[2]+1.7)]
            visual.face('skylight',q,normal=(0,1,0))
            for w in (-1.7,1.7): visual.beam('aluminum',a+[0,0,w],b+[0,0,w],.10)
            for t in (0,.5,1):
                m=a*(1-t)+b*t
                visual.beam('aluminum',m+[0,.045,-1.7],m+[0,.045,1.7],.085)
    # The recessed park-side entrance follows the photographed cut in the
    # steel shell. Fit the rear edge from the real OSM footprint at the arch
    # coordinates so it connects to the building rather than intersecting it.
    inner=[]; outer=[]; back=[]; skirt=[]; floor=[]
    for i in range(n+1):
        t=math.pi*(1-i/n); cosine,sine=math.cos(t),math.sin(t)
        u=cosine*width; ou=cosine*(width+frame)
        a=at(u,0,0); a[1]=yard(a)+rise*sine
        o=at(ou,0,0); o[1]=yard(o)+(rise+frame)*sine
        ru = u*rear_scale
        d = recess
        f = at(ru,d,0); f[1] = yard(f)+.045
        e = f + np.array([0.,rise*.57*sine,0.])
        # Connect the curved outer flashing to the first shell face met inward.
        # At the foot the glazing starts below the roof, so meet the concourse.
        hits=ray_shell(o)
        last=max(4.0,back_at(ou,rim))
        sd=min(hits) if len(hits) else last
        g=at(ou,sd,yard(at(ou,sd,0))+(rise+frame)*sine)
        inner.append(a); outer.append(o); back.append(e); skirt.append(g); floor.append(f)
    # Use the actual surface under the new local apron, not the broad OSM
    # plaza polygon, which overlaps the approach even when it draws grass.
    # Match the floor at the recess; never edit the world terrain or chunks.
    data = json.loads((CHUNK/'pedestrian_zones.json').read_text())
    chunk_center = np.asarray(data['chunk_center_world_xz'])
    raw = (CHUNK/'terrain_mesh.bin').read_bytes()
    assert struct.unpack_from('<4sIII', raw) == (b'GTAT',1,101,101)
    heights = np.frombuffer(raw,dtype='<f4',offset=16,count=101*101*3).reshape(101,101,3)[:,:,1]
    def terrain_at(point):
        x,z = (C + np.asarray(point)[[0,2]] - chunk_center + 250)/5
        ix,iz = int(x),int(z)
        u,v = x-ix,z-iz
        a,b = heights[iz,ix:ix+2]; c,d = heights[iz+1,ix:ix+2]
        return a + (b-a)*u + (d-b)*v if u>=v else a + (d-c)*u + (c-a)*v
    def apron(u,t):
        p = at(u*(1-t+t*width*rear_scale/(width+frame)), -3.1+t*(recess+3.1),0)
        p[1] = max(yard(p)+.025,terrain_at(p)+.115*(1-t)+.025)
        return p
    cols = np.linspace(-width-frame,width+frame,n+1)
    rows = np.linspace(0,1,9)
    for a,b in zip(cols,cols[1:]):
        for t,q in zip(rows,rows[1:]):
            pts=[apron(a,t),apron(b,t),apron(b,q),apron(a,q)]
            visual.face('paving',pts,normal=(0,1,0))
            physical.face('physics',pts,normal=(0,1,0))
    uv=[(0,1),(1,1),(1,0),(0,0)]
    def double_face(obj,mat,q,normal=None):
        obj.face(mat,q,uv,normal=normal)
        obj.face(mat,list(reversed(q)),uv,normal=(-np.asarray(normal) if normal is not None else None))
    for i in range(n):
        j=i+1
        visual.face('lining',[inner[i],inner[j],outer[j],outer[i]],uv,normal=axis)
        double_face(visual,'metal2',[outer[i],outer[j],skirt[j],skirt[i]])
        physical.face('physics',[outer[i],outer[j],skirt[j],skirt[i]],uv)
        double_face(visual,'seal',[inner[i],inner[j],back[j],back[i]])
        physical.face('physics',[inner[i],inner[j],back[j],back[i]],uv)
        # Recessed window wall occupies actual volume, not a facade plane in front of the arch.
        glazing=[floor[i],floor[j],back[j],back[i]]
        visual.face('glass1',glazing,uv,normal=axis)
        physical.face('physics',glazing,uv,normal=axis)
        if i%2==0: visual.beam('aluminum',floor[i],back[i],.075)
    for i in (0,n):
        stem=inner[i].copy(); stem[1]-=.16
        outer_foot=outer[i].copy(); outer_foot[1]-=.16
        obj=[stem,outer_foot,skirt[i],back[i]]
        double_face(visual,'lining',obj)
    # Return the existing raked concourse to both arch feet. The opening
    # replaces a whole sector; stopping the glass at the old sector edge
    # without these returns leaves a view into the empty shell from the side.
    for i,sector in ((0,portal_end),(n,portal_start)):
        sill_a=outer[i].copy(); sill_b=skirt[i].copy()
        sub_a=sill_a.copy(); sub_b=sill_b.copy()
        sub_a[1]-=.48; sub_b[1]-=.48
        q=[sill_a,sill_b,sub_b,sub_a]
        double_face(visual,'concrete',q)
        physical.face('physics',q,uv)
        foot=back[i].copy(); foot[1]=yard(foot)
        contact=skirt[i].copy(); contact[1]=yard(contact)
        e0=np.array(pt(sector,walk[1]))
        e1=np.array(pt(sector,walk[-1]))
        # Use the actual roof edge, rather than a guessed vertical top.
        # Continue the return through the first few segments until it meets
        # the shell, closing the wedge between the arch and raked concourse.
        step=1 if i==0 else -1
        edge=[skirt[i+k*step] for k in range(11)]
        for mat,q in [('glass0',[e0,contact,e1]),('lining',[contact,foot,e1])]+[
                ('lining',[e1,a,b]) for a,b in zip(edge,edge[1:])]:
            double_face(visual,mat,q)
            physical.face('physics',q,uv)
        visual.beam('aluminum',e0,e1,.075)
    # Lay doors flush with the actual tessellated glazing, not with the
    # curved footprint sampled only at the middle of each door.
    jambs=np.array([portal_coord(p)[0] for p in floor])
    def recess_point(u):
        j=int(np.clip(np.searchsorted(jambs,u)-1,0,n-1))
        t=(u-jambs[j])/(jambs[j+1]-jambs[j]); p=(1-t)*floor[j]+t*floor[j+1]
        return p + axis*.055 + np.array([0.,.01,0.])
    # Park-side photograph shows a single continuous entry at the center of
    # the recess. Keep its panels inside the glazed opening, off the apron.
    left,right=-2.0,2.0
    breaks=[left]+[float(u) for u in jambs if left<u<right]+[right]
    for a,b in zip(breaks,breaks[1:]):
        pa,pb=recess_point(a),recess_point(b); up=np.array([0.,2.03,0.]); qa,qb=(a-left)/(right-left),(b-left)/(right-left)
        visual.face('tail_door',[pa,pb,pb+up,pa+up],[(qa,1),(qb,1),(qb,0),(qa,0)],normal=axis)
    return visual,physical


def trim_catastro():
    data=json.loads((CHUNK/'buildings_and_pois.json').read_text())
    b=next(x for x in data['buildings'] if x['ref_catastro']==REF)
    assert len(b['parts'])==38
    shape=union_all([Polygon(p['outer_ring_local']).buffer(0) for p in b['parts']]).buffer(.16)
    prepare(shape)
    path=CHUNK/'buildings_mesh.bin'; src=path.read_bytes()
    magic, ver, count=struct.unpack_from('<4sII',src); off=12
    assert (magic,ver)==(b'GTAB',2) and count in (3,4,12)
    out=bytearray(src[:off]); removed=0
    for _ in range(count):
        nv,ni=struct.unpack_from('<II',src,off); off+=8
        xyz=src[off:off+nv*24]; vs=np.frombuffer(xyz,dtype='<f4',count=nv*3).reshape(-1,3); off+=nv*24
        inds=np.frombuffer(src,dtype='<i4',count=ni,offset=off).reshape(-1,3); off+=ni*4
        hit=intersects_xy(shape,vs[:,0],vs[:,2])[inds].all(axis=1)
        kept=inds[~hit]; removed+=int(hit.sum())
        out+=struct.pack('<II',nv,kept.size)+xyz+kept.astype('<i4').tobytes()
    assert off==len(src) and (removed==0 or 1000<removed<20000), removed
    if removed: path.write_bytes(out)
    print(f'Catastro: {removed} caras sustituidas')
    return shape


def plaza_plane():
    data=json.loads((CHUNK/'pedestrian_zones.json').read_text())
    area=next(o for o in data['areas'] if o['osm_id']==PLAZA_ID)
    points=np.asarray(area['outer_ring_local']); y=np.asarray(area['outer_ring_y'])
    fit=np.linalg.lstsq(np.column_stack([np.ones(len(points)),points]),y,rcond=None)[0]
    return fit,np.asarray(data['chunk_center_world_xz'])


def fill_plaza_paving(removed_building):
    """Continue the existing plaza plane over former extrusion cutouts only."""
    data=json.loads((CHUNK/'pedestrian_zones.json').read_text())
    a=next(o for o in data['areas'] if o['osm_id']==PLAZA_ID)
    xz=np.asarray(a['outer_ring_local']); ys=np.asarray(a['outer_ring_y'])
    fit=np.linalg.lstsq(np.column_stack([np.ones(len(xz)),xz]),ys,rcond=None)[0]
    is_planar = np.max(np.abs(fit[0]+xz@fit[1:]-ys))<.004
    plaza=Polygon(a['outer_ring_local'],a['holes_local'])
    path=CHUNK/'pedestrian_mesh.bin'; raw=path.read_bytes()
    magic,ver,groups,nv,ni=struct.unpack_from('<4s4I',raw)
    assert (magic,ver)==(b'GTAP',2) and len(raw)==20+nv*40+ni*4
    src=np.frombuffer(raw,dtype='<f4',offset=20,count=nv*3).reshape(-1,3)
    inds=np.frombuffer(raw,dtype='<i4',offset=20+nv*40,count=ni).reshape(-1,3)
    x0,z0,x1,z1=removed_building.bounds
    qx=src[inds,0]; qz=src[inds,2]
    relevant=(qx.max(1)>x0-.5)&(qx.min(1)<x1+.5)&(qz.max(1)>z0-.5)&(qz.min(1)<z1+.5)
    surfaces=[]
    for t in inds[relevant]:
        shape=Polygon(src[t][:,[0,2]])
        if shape.area>.002:surfaces.append(shape)
    footprint=removed_building.buffer(.16)
    if not is_planar:
        footprint=geojson_shape(json.loads(Path(__file__).with_name("palacio_de_deportes_paving.json").read_text())["geometry"])
    gaps=plaza.intersection(footprint).difference(union_all(surfaces)).buffer(0)
    polys=[p for p in getattr(gaps,'geoms',[gaps]) if p.geom_type=='Polygon' and p.area>.2]
    if not polys: return
    assert sum(p.area for p in polys)<550, [(round(p.area),p.bounds) for p in polys]
    out=[]; nn=[]
    # GTAP uses clockwise-facing triangles. The recovered plaza follows the MDT.
    colors=np.frombuffer(raw,dtype='<f4',offset=20+nv*24,count=nv*4).reshape(-1,4)
    plane=fit[0]+src[:,0]*fit[1]+src[:,2]*fit[2]
    keep=(np.abs(src[:,1]-plane)<(.015 if is_planar else .65))&(np.abs(src[:,0]+130)<85)&(np.abs(src[:,2]+182)<90)
    assert np.any(keep)
    samples=np.unique(colors[keep],axis=0)
    color=samples[np.argmax(samples[:,:3].sum(axis=1))].astype('<f4')
    grid=np.fromfile(CHUNK/'terrain_heightmap.bin',dtype='<f4').reshape(101,101)
    def add(poly, y):
        for t in constrained_delaunay_triangles(poly).geoms:
            coords=list(t.exterior.coords)[:3]
            if not t.exterior.is_ccw: coords.reverse()
            v=np.array([(x,y(x,z),z) for x,z in coords]); out.extend(v)
            norm=np.cross(v[2]-v[0],v[1]-v[0]); norm/=np.linalg.norm(norm)
            nn.extend([norm]*3)
    params=json.loads((ROOT/'config/pipeline_params.json').read_text())['roads']
    bias=params.get('boolean_asphalt_clearance_m',.085)+params.get('sidewalk_height_m',.15)
    for p in polys:
        if is_planar:
            add(p,lambda x,z: fit[0]+x*fit[1]+z*fit[2]); continue
        x0,z0,x1,z1=p.bounds
        for iz in range(max(0,int((z0+250)//5)),min(100,int((z1+250)//5)+1)):
            for ix in range(max(0,int((x0+250)//5)),min(100,int((x1+250)//5)+1)):
                x,z=ix*5-250,iz*5-250
                a,b,c,d=grid[iz,ix],grid[iz,ix+1],grid[iz+1,ix],grid[iz+1,ix+1]
                triangles=[(Polygon([(x,z),(x+5,z),(x+5,z+5)]),lambda X,Z:a+(b-a)*(X-x)/5+(d-b)*(Z-z)/5+bias),
                           (Polygon([(x,z),(x+5,z+5),(x,z+5)]),lambda X,Z:a+(d-c)*(X-x)/5+(c-a)*(Z-z)/5+bias)]
                for tri,sample in triangles:
                    part=tri.intersection(p)
                    for face in getattr(part,'geoms',[part]):
                        if face.geom_type=='Polygon' and face.area>1.e-6: add(face,sample)
    verts=np.asarray(out,dtype='<f4'); n=len(verts)
    if not n: return
    normals=np.asarray(nn,dtype='<f4')
    newcols=np.repeat(color[None,:],n,axis=0)
    blob=(struct.pack('<4s4I',magic,ver,groups,nv+n,ni+n)+
          raw[20:20+nv*12]+verts.tobytes()+
          raw[20+nv*12:20+nv*24]+normals.tobytes()+
          raw[20+nv*24:20+nv*40]+newcols.tobytes()+
          raw[20+nv*40:]+np.arange(nv,nv+n,dtype='<i4').tobytes())
    path.write_bytes(blob)
    print(f'Plaza {PLAZA_ID}: {n//3} caras de pavimento recuperadas')


def write_json(path,obj,indent=2):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(obj,ensure_ascii=False,indent=indent)+'\n')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--trim-pristine',action='store_true',help='Trim an original Catastro chunk and recover its plaza cutouts')
    args=parser.parse_args()
    visual,physical=make_mesh(radial_outline())
    mesh.MATS=MATS
    out=ROOT/FOLDER; out.mkdir(parents=True,exist_ok=True)
    mesh.glb(out/f'{NAME}.glb',visual,texture_set())
    mesh.glb(out/f'{NAME}_colision.glb',physical,{})
    if args.trim_pristine: fill_plaza_paving(trim_catastro())
    z=ROOT/'assets/mapa/zonas'/ZONE
    write_json(z/'zona.json',dict(id=ZONE,nombre='Palacio de Deportes de Santander',activa=True,version=1))
    write_json(z/'objetos.json',{'items':[dict(id=NAME,asset_id=NAME,pos_xz=C.tolist(),snap_to_ground=False,y_offset=0.,rot_deg=0.,scale=1.,collision_asset_id=f'{NAME}_colision',collision_layer=4)]})
    path=ROOT/'assets/mapa/indice_zonas.json'; doc=json.loads(path.read_text())
    if ZONE not in doc['zonas']: doc['zonas'].append(ZONE);write_json(path,doc)
    path=ROOT/'assets/biblioteca/catalogo/indice.json'; doc=json.loads(path.read_text())
    for key in (NAME,f'{NAME}_colision'): doc['recursos']['modelos'][key]=str(FOLDER/f'{key}.glb')
    write_json(path,doc,1)
    write_json(LANDMARK/'origen.json',dict(origen_local_xz=C.tolist(),giro_y_grados=0,ref=f'Catastro {REF}, OSM way 786247222',fuentes=['https://www.openstreetmap.org/way/786247222','https://arquitecturaviva.com/obras/palacio-de-los-deportes-santander','https://commons.wikimedia.org/wiki/Category:Palacio_de_Deportes_de_Santander']))


if __name__=='__main__':main()
