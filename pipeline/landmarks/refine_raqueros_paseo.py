"""Refresh the surveyed Raqueros frontage without recutting any terrain or collider.

Run from the checkout: PYTHONPATH=. python pipeline/landmarks/refine_raqueros_paseo.py
Only pavement triangles in the documented window are retextured. The existing
surface plane, quay geometry and all physical geometry remain the source of truth.
"""
import argparse
import io
import math

import numpy as np
from PIL import Image
from shapely.geometry import Polygon, box
from shapely.ops import unary_union

from pereda_cantil import ROOT, EDGE, CENTERS
from pipeline.tunnels.geometry import triangles
from pipeline.tunnels.mesh_io import GLB, clip_triangles, split_glb, subface

MODEL = ROOT / 'assets/biblioteca/local/centro/pereda_cantil/modelos/pereda_cantil_c_29_11.glb'
CENTER = CENTERS['c_29_11']
FROM_X, TO_X = 197., 272.
COPING = .79
BAND_CENTER, BAND_WIDTH = 9.5, .32
REBUILT_PREFIX = 'raqueros_granito_'


def lay_atlas(kind):
    """Create original material, no sampled or customer-supplied photographs."""
    rng = np.random.default_rng(220126)
    brick_w, brick_h, nx, ny = {'losas': (190, 96, 6, 8), 'remate': (164, 123, 8, 1), 'banda': (177, 64, 6, 1)}[kind]
    w, h = brick_w*nx, brick_h*ny
    y, x = np.indices((h, w))
    offset = (y // brick_h % 2) * (brick_w//2) if kind == 'losas' else 0
    tx, lx = ((x+offset) // brick_w) % nx, (x+offset) % brick_w
    ty, ly = y // brick_h, y % brick_h
    palettes = {'losas': [155.,150.,148.], 'remate': [164.,155.,149.], 'banda': [140.,138.,135.]}
    base = palettes[kind] + rng.normal(0, 4.5 if kind == 'losas' else 3., (ny,nx,1))[ty,tx]
    spread = lambda sx, sy: np.asarray(Image.fromarray(rng.integers(0,256,(sy,sx),dtype=np.uint8)).resize((w,h),Image.Resampling.BILINEAR),dtype=float)-127.
    mineral = rng.normal(0, 4.2, (h,w)) + .12 * spread(w//2,h//2) + .10 * spread(w//6,h//6) + .055 * spread(w//20,h//20)
    flecks = rng.random((h,w)); mineral += (flecks<.08)*rng.uniform(-33.,-13.,(h,w))+(flecks>.89)*rng.uniform(10.,22.,(h,w))
    # Coping and strip run continuously in the cross-section; only head joints.
    dist = np.minimum(lx,brick_w-1-lx)
    if kind == 'losas':
        dist = np.minimum(dist, np.minimum(ly,brick_h-1-ly))
    darken = np.clip(1.3 - dist + rng.uniform(-.40,.40,(h,w)),0.,1.)
    stone = base + (mineral + 3.*(dist==2))[...,None]
    rgb = stone*(1.-darken[...,None]) + (np.asarray([102,99,95])+mineral[...,None]*.35)*darken[...,None]
    out = io.BytesIO(); Image.fromarray(np.clip(rgb,0,255).astype('uint8')).save(out,format='PNG')
    return out.getvalue()


def add_material(g, kind):
    png = lay_atlas(kind)
    g.blob.extend(b'\0' * (-len(g.blob) % 4))
    views = g.d['bufferViews']; k = len(views)
    views.append({'buffer':0,'byteOffset':len(g.blob),'byteLength':len(png)}); g.blob.extend(png)
    images, textures = g.d['images'],g.d['textures']
    label = REBUILT_PREFIX + kind
    textures.append({'name':label,'sampler':0,'source':len(images)})
    images.append({'name':label,'mimeType':'image/png','bufferView':k})
    index = len(g.d['materials'])
    g.d['materials'].append({'name':label,'pbrMetallicRoughness':{'baseColorTexture':{'index':len(textures)-1},'baseColorFactor':[.83,.83,.83,1.], 'metallicFactor':0.,'roughnessFactor':.83}})
    return index


def primitive(g, faces, material):
    vals, ix = np.unique(np.round(np.asarray(faces).reshape(-1,8),6),axis=0,return_inverse=True)
    attrs = {}
    for name, start, n in [('POSITION',0,3),('NORMAL',3,3),('TEXCOORD_0',6,2)]:
        attrs[name] = g.attr(vals[:,start:start+n].astype('<f4'),5126,f'VEC{n}',34962)
    return {'attributes':attrs,'indices':g.attr(ix.astype('<u4'),5125,'SCALAR',34963),'material':material}


def repaint(raw):
    g = GLB(*split_glb(raw))
    assert not any(m['name'].startswith(REBUILT_PREFIX) for m in g.d['materials']), 'Already refined. Use --base to rebuild from the source pavement.'
    prims = g.d['meshes'][0]['primitives']; old = prims[0]
    assert g.d['materials'][old['material']]['name'] == 'mc_pavimento'
    rows = np.concatenate([g.read_attr(old['attributes'][a]) for a in ('POSITION','NORMAL','TEXCOORD_0')],axis=1).astype(float)
    rows[:,:3] += CENTER
    faces = rows[g.read_attr(old['indices']).reshape(-1,3)]
    halfplanes = [box(FROM_X,0,242.44,60),box(242.44,0,242.76,60),box(242.76,0,TO_X,60)]
    areas, pieces, emitted = [], {}, {}
    for j,(a,b) in enumerate(zip(EDGE[2:5], EDGE[3:6])):
        axz,bxz=np.array(a),np.array(b); d=bxz-axz; u=d/np.linalg.norm(d)
        v=np.array([u[1],-u[0]])
        # A long thin rectangle on the landward side of each surveyed edge.
        def strip(lo,hi):
            return Polygon([axz-60*u+lo*v,bxz+60*u+lo*v,bxz+60*u+hi*v,axz-60*u+hi*v])
        if j==0:
            left=halfplanes[0].union(halfplanes[1]); origin=axz
        elif j==1:
            # Join the two horizontal runs around the short return of the quay.
            left=halfplanes[1].union(box(241.97,16.8,242.44,21.80)); origin=axz
        else:
            left=halfplanes[2]; origin=axz
        coping = left.intersection(strip(-.035,COPING))
        areas.append((coping,'remate',origin,u,v,(8*.98,COPING)))
        if j==0:
            areas.append((left.intersection(strip(BAND_CENTER-BAND_WIDTH/2,BAND_CENTER+BAND_WIDTH/2)), 'banda',origin,u,v,(6*1.15,BAND_WIDTH)))
    reserved = unary_union([area[0] for area in areas])
    west_u=np.array(EDGE[3])-EDGE[2]; west_u/=np.linalg.norm(west_u)
    east_u=np.array(EDGE[5])-EDGE[4]; east_u/=np.linalg.norm(east_u)
    for clip, p, u in ((halfplanes[0].union(halfplanes[1]),EDGE[2],west_u),(halfplanes[2],EDGE[4],east_u)):
        areas.append((clip.difference(reserved),'losas',np.array(p),u,np.array([u[1],-u[0]]),(6*1.16,8*.59)))
    window=box(FROM_X,0,TO_X,60)
    keep = clip_triangles(faces,lambda _:window,window)
    assert len(keep)<len(faces)
    chosen = faces[(faces[:,:,0].min(1)<TO_X)&(faces[:,:,0].max(1)>FROM_X)]
    for f in chosen:
        poly=Polygon(f[:,[0,2]])
        if poly.area<1e-9: continue
        # Cut coping in priority order at the overlaps; the tiled field uses the remainder.
        rem=poly.intersection(window)
        for cut,kind,origin,u,v,repeat in areas:
            hit=rem.intersection(cut)
            if hit.area<1e-9: continue
            rem=rem.difference(hit)
            for points in triangles(hit):
                t = subface(f,points)
                rel=t[:,[0,2]]-origin
                t[:,6:8]=np.c_[rel@u/repeat[0],rel@v/repeat[1]]
                pieces.setdefault(kind,[]).append(t)
                emitted[kind]=emitted.get(kind,0.)+Polygon(t[:,[0,2]]).area
        assert rem.area<1e-6, (f,rem.area)
    expected=sum(Polygon(f[:,[0,2]]).intersection(window).area for f in chosen)
    assert math.isclose(sum(emitted.values()),expected,abs_tol=1e-5), (expected,emitted)
    print('Pavement m², by material:',{k:round(v,2) for k,v in emitted.items()})
    for bucket in [keep,*pieces.values()]:
        for f in bucket:
            f[:,:3]-=CENTER
    prims[0] = primitive(g,keep,old['material'])
    for kind, subset in pieces.items():
        prims.append(primitive(g,subset,add_material(g,kind)))
    return g


if __name__ == '__main__':
    from pathlib import Path
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base',type=Path,default=MODEL)
    parser.add_argument('--output',type=Path,default=MODEL)
    args=parser.parse_args()
    repaint(args.base.read_bytes()).save(args.output)
