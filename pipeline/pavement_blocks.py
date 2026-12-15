"""Extend finished sidewalk geometry into bounded, verified paved spaces.

The old coverage is evidence, not a render layer or a height field. A closed
street block is accepted only when pavement coverage and street anchoring
agree. Open forecourts retain their solid mapped boundary. New sidewalk uses
GTAR's existing material and collision; nothing writes into the terrain.
"""
from __future__ import annotations
import argparse, json, struct, tempfile
from collections import defaultdict
from pathlib import Path
import sys
import numpy as np
from PIL import Image
from affine import Affine
from rasterio.features import rasterize, shapes
from scipy import ndimage as ndi
from shapely import STRtree, box, get_parts, polygons, union_all, polygonize, segmentize, intersection, difference, dwithin, points
from shapely.affinity import affine_transform
from shapely.geometry import Polygon, shape
from .pavement_migrate import BASE, replace_sidewalk_group
from .pavement_substrate import legacy_rules
from .src.urban_boolean import _emit_boolean_surface, _sample_chunk_hm_batch
from .tunnels.mesh_io import read_chunks, encode_chunks, clip_triangles, subface
from .tunnels.geometry import triangles

STREETS = {'primary','primary_link','secondary','secondary_link','tertiary','tertiary_link',
           'residential','living_street','unclassified','service'}
GREEN = {'park','garden','playground','nature_reserve','grass','village_green','meadow',
         'forest','orchard','wood','scrub','wetland','beach','sand','earth','ground',
         'dirt','gravel','unpaved','grass_paver','water','bay','pitch','allotments'}
ASPHALT = [[.20,.21,.24],[.26,.27,.30]]
SIDEWALK = (.73,.71,.67,1.)
CURB_STONE = (.61,.60,.56,1.)

def layer(root, name, idx):
    e,n = idx['origin_e_n_m']
    d=json.loads((root/'datos_reales/vectorial'/f'{name}.geojson').read_text())
    for f in d['features']:
        if not f['geometry']: continue
        yield affine_transform(shape(f['geometry']),[1,0,0,-1,-e,n]), f['properties']

def sources(root, idx):
    lines=[]; protected=[]; mapped=[]; cycles=[]; roundabout=[]; islands=[]
    for g,t in layer(root,'calles_osm',idx):
        if t.get('highway') in STREETS and g.geom_type in ('LineString','MultiLineString') and all(t.get(k) in (None,'','no') for k in ('bridge','tunnel')):
            lines.append(g)
        if (t.get('junction')=='roundabout' and g.geom_type in ('LineString','MultiLineString')
                and str(t.get('layer') or '0') in ('0','0.0') and all(t.get(k) in (None,'','no') for k in ('bridge','tunnel'))):
            roundabout.append(g)
    for g,t in layer(root,'peatonal_osm',idx):
        if g.geom_type in ('LineString','MultiLineString'):
            if (t.get('highway')=='cycleway' and t.get('surface') in {'paving_stones','sett','concrete'}
                    and str(t.get('layer') or '0') in ('0','0.0') and all(t.get(k) in (None,'','no') for k in ('bridge','tunnel'))):
                cycles.append(g.buffer(1.25,cap_style='flat'))
            if any(t.get(k) not in (None,'','no') for k in ('bridge','tunnel')) or t.get('highway')=='steps':
                protected.append(g.buffer(1.25))
            continue
        if g.geom_type not in ('Polygon','MultiPolygon'):continue
        if any(t.get(k) in GREEN for k in ('leisure','landuse','natural','surface','water')):
            protected.append(g.buffer(0))
            if t.get('area:highway')=='traffic_island':islands.append(g.buffer(0))
        elif t.get('surface') in {'paving_stones','concrete','asphalt','sett','cobblestone','concrete:plates'}:
            mapped.append(g.buffer(0))
    bldg=[g.buffer(0) for g,t in layer(root,'edificios_catastro',idx) if g.geom_type in ('Polygon','MultiPolygon')]
    blocks=[g for g in get_parts(polygonize(list(get_parts(union_all(lines))))) if 90<=g.area<=64000]
    # Only closed, vehicle-access roundabouts with a mapped planted island.
    # A painted mini-roundabout or an explicitly mapped walk is not inferred.
    plant=STRtree(islands); paths=STRtree(mapped)
    no_walk=[]
    for loop in get_parts(polygonize(list(get_parts(union_all(roundabout))))):
        if not 75.<=loop.area<=12000.:continue
        overlap=union_all(lookup(plant,loop),grid_size=.004).intersection(loop)
        if overlap.area<.20*loop.area:continue
        if union_all(lookup(paths,loop),grid_size=.004).intersection(overlap).area>1.0:continue
        no_walk.append(loop.buffer(-.25))
    return (STRtree(blocks),STRtree(protected),STRtree(mapped),STRtree(bldg),STRtree(cycles),STRtree(no_walk),plant)

def poly(g):
    return g if g.geom_type in ('Polygon','MultiPolygon') and g.is_valid else g.buffer(0)


def cut(a,b):
    return poly(difference(poly(a),poly(b),grid_size=.004))


def meet(a,b):
    a,b=poly(a),poly(b)
    if a.is_empty or b.is_empty:return Polygon()
    return poly(intersection(a,b,grid_size=.004))


def lookup(tree, bounds):
    return tree.geometries[tree.query(bounds,predicate='intersects')]

def clip_union(geoms, bounds):
    return union_all([meet(g,bounds) for g in geoms],grid_size=.004)

def top_plan(faces, at, limits, colors=None):
    keep=(faces[:,:,4]>.52).all(1)
    if colors is not None:
        keep &= np.logical_or.reduce([np.isclose(faces[:,:,6:9], c,atol=.003).all((1,2)) for c in colors])
    xy=faces[keep][:,:,[0,2]]+at
    if not len(xy): return Polygon()
    lo,hi=np.asarray(limits.bounds).reshape(2,2)
    keep=((xy.max(1)>=lo)&(xy.min(1)<=hi)).all(1)
    return meet(union_all(polygons(xy[keep]),grid_size=.004),limits)

def contour_dry(folder, at, limits):
    fn=folder/'terrain_contour.bin'; b=fn.read_bytes()
    sig,ver,n,k=struct.unpack_from('<4sIII',b); assert (sig,ver)==(b'GTCT',1)
    v=np.frombuffer(b,'<f4',n*3,offset=16).reshape(n,3)
    ix=np.frombuffer(b,'<u4',k,offset=16+24*n).reshape(-1,3)
    t=v[ix]; xy=t[(t[:,:,1]>.95).all(1)][:,:,[0,2]]+at
    lo,hi=np.asarray(limits.bounds).reshape(2,2)
    keep=((xy.max(1)>=lo)&(xy.min(1)<=hi)).all(1)
    return meet(union_all(polygons(xy[keep]),grid_size=.004),limits)

def patches(mask, tf, step=1.58):
    for g,val in shapes(mask.astype('uint8'),mask=mask,transform=tf):
        if not val: continue
        p=shape(g).buffer(0).simplify(step,preserve_topology=True)
        if p.area>=5:yield p

def approved_blocks(idx, world, tiles, trees, authored, tunnel):
    """Score complete blocks over all pages before any per-cell installation."""
    blocks=trees[0]
    signatures=defaultdict(lambda: [0,0,False,set()])
    nz=idx['grid_size_x_y'][1]
    for c in idx['chunks']:
        x,z=c['center_world_xz']; core=box(x-250,z-250,x+250,z+250)
        block_ids=blocks.query(core,predicate='intersects')
        file=tiles/f"{c['cx']:02}_{nz-1-c['cy']:02}.png"
        d=world/c['dir']; rb=d/'roads_mesh.bin'
        if not len(block_ids):continue
        if not rb.exists():
            for j in block_ids:
                if blocks.geometries[j].intersection(core).area>4:signatures[j][3].add('missing:'+c['id'])
            continue
        red=np.asarray(Image.open(file).convert('RGB'))[6:506,6:506,0] if file.exists() else np.zeros((500,500),np.uint8)
        at=np.array([x,z]); proj=Affine(1,0,x-250,0,1,z-250)
        r=read_chunks(rb,b'GTAR'); hm=np.fromfile(d/'terrain_heightmap.bin','<f4').reshape(101,101)
        levels=np.stack((hm[:-1,:-1],hm[1:,:-1],hm[:-1,1:],hm[1:,1:]))
        eligible=np.repeat(np.repeat((levels.min(0)>.95)&(np.ptp(levels,axis=0)<1.35),5,0),5,1)
        barred=union_all([top_plan(np.concatenate(r[:2]),at,core,ASPHALT),top_plan(r[3],at,core),
                          clip_union(lookup(trees[3],core),core),clip_union(lookup(trees[1],core),core),
                          authored.intersection(core),tunnel.intersection(core)],grid_size=.004)
        if not barred.is_empty:
            eligible &= ~rasterize([(barred,1)],out_shape=(500,500),transform=proj,dtype='uint8').astype(bool)
        if (d/'terrain_contour.bin').exists():
            land=contour_dry(d,at,core)
            if land.is_empty:continue
            eligible &= rasterize([(land,1)],out_shape=(500,500),transform=proj,dtype='uint8').astype(bool)
        native=top_plan(r[2],at,core,[[.73,.71,.67]])
        for j in block_ids:
            piece=blocks.geometries[j].intersection(core).buffer(0)
            if piece.area<4:continue
            part=rasterize([(piece,1)],out_shape=(500,500),transform=proj,dtype='uint8').astype(bool)&eligible
            rec=signatures[j]; rec[0]+=int(part.sum()); rec[1]+=int(np.count_nonzero(part&(red>=205)))
            rec[2]|=not native.is_empty and piece.distance(native)<=1.2
            rec[3].add(c['id'])
    accepted={int(j):sorted(cells) for j,(n,k,anchor,cells) in signatures.items()
              if n>=20 and k>=max(20,.46*n) and anchor and not any(c.startswith('missing:') for c in cells)}
    print(f"whole block classification: {len(accepted)} accepted; {sum(len(c)>1 for c in accepted.values())} cross cells",file=sys.stderr,flush=True)
    return accepted


def transfer_cycle_faces(ordinary, stripe):
    """Only recode the material of existing cycle faces, not their geometry."""
    if stripe.is_empty or not len(ordinary):
        return np.empty((0,3,10)), ordinary
    ge=polygons(ordinary[:,:,[0,2]])
    hits=STRtree(ge).query(stripe,predicate='intersects')
    take=[]; untouched=np.ones(len(ordinary),bool); remain=[]
    for i in hits:
        q=meet(ge[i],stripe)
        if q.area<1e-8:continue
        untouched[i]=False
        if ge[i].area-q.area<1e-8:
            take.append(ordinary[i]); continue
        take.extend(subface(ordinary[i],v) for v in triangles(q))
        remain.extend(subface(ordinary[i],v) for v in triangles(cut(ge[i],q)))
    kept=np.concatenate([ordinary[untouched],np.asarray(remain).reshape(-1,3,10)])
    recolor=np.asarray(take).reshape(-1,3,10);recolor[:,:,6:10]=SIDEWALK
    return recolor,kept


def runs(root, tiles, write, only=None, approved_file=None, plan_only=False, ring_preview=False):
    world=root/'data/processed/world'; idx=json.loads((world/'world_index.json').read_text()); nx,nz=idx['grid_size_x_y']
    trees=sources(root,idx); _,legacy=legacy_rules(root,world,idx)
    sys.path.insert(0,str(root/'pipeline/landmarks'))
    import darsena_molnedo as mol
    # Same checked limits that keep existing port geometry out of GTAR.
    authored=union_all([mol.DECK,mol.BASIN,mol.pereda.DECK,mol.pereda.WATER,mol.pereda.west.DECK])
    dry_file=world/'tunnel_dry_areas.json'
    tunnel=union_all([Polygon(ring).buffer(0) for areas in json.loads(dry_file.read_text()).get('sites',{}).values()
                      for ring in areas if len(ring)>=3]) if dry_file.exists() else Polygon()
    locks=load_boundary_locks(root)
    # Photo-proven striped-asphalt strips inside mapped parking (precomputed
    # audit output, world XZ) are never extended sidewalk. Localized masks
    # only; absent file = pristine behavior.
    gated_park=[]
    gate_file=root/'config/parking_sidewalk_evidence.json'
    if gate_file.exists():
        for lot in json.loads(gate_file.read_text()).get('strip_masks',[]):
            for ring in lot.get('polygons_xz',[]):
                gp=Polygon(ring)
                if gp.is_valid and gp.area>.25: gated_park.append(gp)
    gated_u=union_all(gated_park,grid_size=.004) if gated_park else Polygon()
    accepted=approved_blocks(idx,world,tiles,trees,authored,tunnel) if approved_file is None else {int(k):v for k,v in json.loads(approved_file.read_text()).items()}
    if plan_only:return accepted
    rules=json.loads((root/'config/pipeline_params.json').read_text())['roads']
    top=rules['boolean_asphalt_clearance_m']+rules['sidewalk_height_m']
    finished={}; skipped={}; examined=0
    for c in idx['chunks']:
        cid=c['id']
        if only and cid not in only:continue
        examined+=1
        folder=world/c['dir']; mm=folder/'roads_mesh.bin'; ped=folder/'pedestrian_mesh.bin'
        if not mm.exists():
            skipped['no_native_sidewalk_file']=skipped.get('no_native_sidewalk_file',0)+1
            continue
        x,z=c['center_world_xz']; at=np.array([x,z]); i,j=c['cx'],nz-1-c['cy'];
        fp=tiles/f'{i:02}_{j:02}.png'
        red=(np.asarray(Image.open(fp).convert('RGB'))[:,:,0] if fp.exists() else np.zeros((512,512),np.uint8))
        window=box(x-256,z-256,x+256,z+256); core=box(x-250,z-250,x+250,z+250); tf=Affine(1,0,x-256,0,1,z-256)
        accepted_here=[k for k in trees[0].query(core,predicate='intersects') if k in accepted]
        print(cid,flush=True,file=sys.stderr)
        r=read_chunks(mm,b'GTAR'); p=read_chunks(ped,b'GTAP')[0] if ped.exists() else np.empty((0,3,10))
        native=top_plan(r[2],at,window,[[.73,.71,.67]]); road=top_plan(np.concatenate(r[:2]),at,window,ASPHALT)
        marks=top_plan(r[3],at,window)
        locked=meet(locks,window)
        island_cut=cut(cut(clip_union(lookup(trees[5],window),window),road),locked)
        island_cut=meet(island_cut,core)
        ring=roundabout_ring(island_cut,road,clip_union(lookup(trees[6],window),window),locked) if ring_preview else Polygon()
        n_old=len(r[2]); culled=0.
        if not island_cut.is_empty:
            # Cut only native sidewalk, keep its 3D faces everywhere else.
            local_cut=affine_transform(island_cut,[1,0,0,1,-x,-z])
            culled=meet(native,island_cut).area
            if culled>.001:
                r[2]=clip_triangles(r[2],lambda f:local_cut if f[:,1].min()>.4 else None,local_cut)
                native=top_plan(r[2],at,window,[[.73,.71,.67]])
        roofs=clip_union(lookup(trees[3],window),window)
        green=clip_union(lookup(trees[1],window),window)
        ground=np.fromfile(folder/'terrain_heightmap.bin','<f4').reshape(101,101)
        # A cell partly wet, steep, or under a tunnel is never filled on the
        # basis of color. Gate whole native 5 m quads; GTCT clips them further.
        levels=np.stack((ground[:-1,:-1],ground[1:,:-1],ground[:-1,1:],ground[1:,1:]))
        good=(levels.min(0)>.95)&(np.ptp(levels,axis=0)<1.35)
        dry_pix=np.pad(np.repeat(np.repeat(good,5,0),5,1),6,mode='edge')
        def mask(seq):
            return rasterize([(g,1) for g in seq if not g.is_empty],out_shape=(512,512),transform=tf,dtype='uint8')>0 if any(not g.is_empty for g in seq) else np.zeros((512,512),bool)
        exclusion=union_all([road, marks, roofs, green, locked, island_cut, authored.intersection(window), tunnel.intersection(window)],grid_size=.004)
        # Byte-exact no-op outside scope: only touch chunks the strips reach.
        if not gated_u.is_empty and gated_u.intersects(window):
            exclusion=union_all([exclusion,gated_u],grid_size=.004)
        available=dry_pix & ~mask([exclusion])
        walk_seeds=mask([native]); legacy_here=clip_union(lookup(legacy,window),window)
        plaza=clip_union(lookup(trees[2],window),window)
        # Strong core samples cannot authorize filling a different green parcel.
        old=(red>=205)&available
        candidates=[]; whole=0; dry=None
        for k in accepted_here:
            clipped=cut(meet(trees[0].geometries[k],core),exclusion)
            if clipped.area>0:
                candidates.append(clipped); whole+=1
        quay=authored.intersection(window).difference(mol.BASIN)
        cycle_hard=clip_union(lookup(trees[4],window),window)
        flat_p=top_plan(p,at,window,[[.85,.77,.66]])
        cycle=meet(meet(flat_p,cycle_hard.buffer(.28)),union_all([plaza,quay],grid_size=.004).buffer(4.0))
        support=union_all([native,legacy_here,plaza,cycle,quay],grid_size=.004)
        # Close only narrow seams bounded by independently mapped paved decks,
        # not land outside them. A mapped paved cycleway beside the quay keeps
        # its route and grades, but uses the same stone as the full pedestrian strip.
        continuity=union_all([plaza,quay],grid_size=.004).buffer(0)
        # Close a hairline only if it is between two already walkable decks,
        # never the strip from an existing sidewalk out to the planted field.
        pair=union_all([native,road],grid_size=.004).buffer(0)
        micro=cut(pair.buffer(.54,join_style='mitre').buffer(-.54,join_style='mitre'),pair)
        micro=meet(meet(micro,native.buffer(.69)),road.buffer(.69))
        edges=micro
        if not continuity.is_empty:
            bound=union_all([support,road],grid_size=.004).buffer(0)
            closed=difference(bound.buffer(2.65,join_style='mitre').buffer(-2.65,join_style='mitre'),bound,grid_size=.004).buffer(0)
            reach=continuity.buffer(6.4)
            edges=intersection(intersection(closed,support.buffer(2.8),grid_size=.004).buffer(0),reach,grid_size=.004).buffer(0)
            # In a narrow gap between that deck and an adjacent road, the
            # existing road vector is the curb line, not the raster edge.
            verge=meet(meet(road.buffer(5.6),union_all([cycle,plaza],grid_size=.004).buffer(6.3)),reach)
            verge=union_all([part for part in get_parts(difference(verge,road,grid_size=.004))
                             if part.geom_type=='Polygon' and intersection(part,support.buffer(.04),grid_size=.004).area>.5],grid_size=.004)
            edges=union_all([edges.buffer(0),verge,micro],grid_size=.004)
        # Contours are categorical and straightened before triangulation.
        # A nearby open paved apron must connect to proof of an actual path or
        # a recorded hard surface; a standalone color blemish is not proof.
        broad=ndi.binary_opening(old,iterations=2)
        inferred=ndi.binary_closing(broad | walk_seeds,iterations=3)&available
        inferred=ndi.binary_fill_holes(inferred)&available
        for piece in patches(inferred,tf):
            if piece.distance(support) <= 1.2:
                # Avoid ragged one-pixel widenings on an otherwise exact strip.
                p0=piece.difference(native.buffer(.7))
                if p0.area>=8. and p0.buffer(-.8).area>1.:
                    candidates.append(piece)
        candidates.extend([legacy_here,plaza,cycle,edges])
        footprint=cut(meet(union_all(candidates,grid_size=.004),core),exclusion)
        # Preserve all geometry outside this supported footprint. Inside it,
        # transfer only ordinary at-grade GTAP: no green, landings, or stairs.
        pedestrian_grade=_sample_chunk_hm_batch(ground,x-250,z-250,5.,p[:,:,[0,2]].reshape(-1,2)+at).reshape(-1,3) if len(p) else np.empty((0,3))
        ordinary=(p[:,:,4]>.55).all(1)&np.isclose(p[:,:,6:10],[.85,.77,.66,1],atol=.001).all((1,2))&(abs(p[:,:,1]-pedestrian_grade-top)<.055).all(1)
        blocked=p[(p[:,:,4]>.52).all(1)&~ordinary]
        protected_p=top_plan(blocked,at,window)
        footprint=cut(footprint,protected_p)
        dry=union_all([shape(g) for g,val in shapes(good.astype('uint8'),mask=good,transform=Affine(5,0,x-250,0,5,z-250)) if val],grid_size=.004)
        footprint=meet(footprint,dry)
        if (folder/'terrain_contour.bin').exists() and not footprint.is_empty:
            footprint=meet(footprint,contour_dry(folder,at,footprint.envelope))
        footprint=cut(footprint,native)
        transfer=meet(footprint,cycle)
        footprint=cut(footprint,transfer)
        if not ring.is_empty:
            # Preview on verified land only; the former extraneous faces are
            # already removed, so this is one slab with one collision.
            ring=cut(meet(ring,dry),union_all([protected_p,native,authored.intersection(window),tunnel.intersection(window)],grid_size=.004))
            footprint=union_all([footprint,ring],grid_size=.004)
        footprint=union_all([g for g in get_parts(footprint) if g.geom_type=='Polygon' and g.area>=.08],grid_size=.004)
        transform=[1,0,0,1,-x,-z]
        loc=affine_transform(footprint,transform); rgba=SIDEWALK
        moved,ped_keep=transfer_cycle_faces(p[ordinary],affine_transform(transfer,transform))
        # Preserve height-separated GTAP regardless of its material.
        retained=np.concatenate([p[~ordinary],clip_triangles(ped_keep,lambda _:loc,loc)])
        v,n,col,indices=[],[],[],[]
        _emit_boolean_surface(segmentize(footprint,2.0),x-250,z-250,x+250,z+250,x,z,ground,5.,top,rgba,v,n,col,indices,
                              skirt_depth_m=top+.025,skirt_rgba=(.57,.55,.51,1),force_5m_all=True)
        new=np.c_[v,n,col][np.asarray(indices).reshape(-1,3)] if indices else np.empty((0,3,10))
        # A stone lip uses the exact shared curb line. The narrow top and the
        # upright face are distinct from the tiled deck. No curb is raised over
        # the carriageway, the paint of a crossing, or an authored lawn.
        sw=r[2]
        gnd=_sample_chunk_hm_batch(ground,x-250,z-250,5.,sw[:,:,[0,2]].reshape(-1,2)+at).reshape(-1,3) if len(sw) else np.empty((0,3))
        native_grade=top_plan(sw[(abs(sw[:,:,1]-gnd-top)<.08).all(1)],at,window,[[.73,.71,.67]])
        rs=np.concatenate(r[:2]); rg=_sample_chunk_hm_batch(ground,x-250,z-250,5.,rs[:,:,[0,2]].reshape(-1,2)+at).reshape(-1,3) if len(rs) else np.empty((0,3))
        road_grade=top_plan(rs[(abs(rs[:,:,1]-rg-rules['boolean_asphalt_clearance_m'])<.075).all(1)],at,window,ASPHALT)
        walk=union_all([native_grade,footprint,transfer],grid_size=.004).buffer(0)
        right_edge=meet(walk.boundary.buffer(.30),road_grade.boundary.buffer(.06))
        curb=meet(cut(meet(walk,road_grade.buffer(.22,join_style='mitre')),road),right_edge.buffer(.21))
        curb=cut(curb,union_all([locked,island_cut],grid_size=.004))
        crossings=top_plan(r[3][np.isclose(r[3][:,:,6:9],[.95,.95,.95],atol=.1).all((1,2))],at,window)
        if not crossings.is_empty:
            curb=cut(curb,crossings.buffer(.75))
        curb=union_all([g for g in get_parts(meet(curb,core)) if g.geom_type=='Polygon' and g.area>=.08],grid_size=.004)
        cv,cn,cc,ci=[],[],[],[]
        if not curb.is_empty:
            _emit_boolean_surface(segmentize(curb,1.5),x-250,z-250,x+250,z+250,x,z,ground,5.,top+.008,CURB_STONE,
                                  cv,cn,cc,ci,force_5m_all=True)
        # Recolor the existing vertical road-side face rather than adding a
        # second wall at the same coordinates (no z-fighting or twin collider).
        for batch in (new,r[2]):
            skirts=np.max(abs(batch[:,:,4]),axis=1)<.15
            if not np.any(skirts):continue
            xy=batch[skirts][:,:,[0,2]].mean(1)+at
            matches=dwithin(curb,points(xy),.012)&~dwithin(locked,points(xy),.06)
            batch[np.flatnonzero(skirts)[matches],:,6:10]=CURB_STONE
        finish=np.c_[cv,cn,cc][np.asarray(ci).reshape(-1,3)] if ci else np.empty((0,3,10))
        ext=np.concatenate([new,moved,finish])
        if not len(ext) and culled<=.001:continue
        finished[cid]={'whole_blocks':whole,'new_m2':round(footprint.area,3),'tris':len(ext),'cycle_transfer_m2':round(transfer.area,3),'cycle_tris':len(moved),'curb_tris':len(finish),'curb_m2':round(curb.area,3),'island_ring_m2':round(ring.area,3),'island_trim_m2':round(culled,3),'island_source_faces':n_old,'island_retained_faces':len(r[2]),'ped_before':len(p),'ped_after':len(retained)}
        if write:
            with tempfile.TemporaryDirectory(dir=folder) as tmp:
                a=Path(tmp)/mm.name; b=Path(tmp)/ped.name
                encode_chunks(a,[np.concatenate([r[2],ext])],b'GTAR',3,np.zeros(3))
                a.write_bytes(replace_sidewalk_group(mm.read_bytes(),a.read_bytes()[12:])); a.replace(mm)
                if ped.exists() and (len(p)!=len(retained) or not np.array_equal(p[ordinary],retained[np.count_nonzero(~ordinary):])):
                    encode_chunks(b,[retained],b'GTAP',2,np.zeros(3));b.replace(ped)
    if write and not only and approved_file is None and not ring_preview:
        mark_world_installed(world, idx)
    return {'examined':examined,'extended':finished,'skipped':skipped,'cross_cell_blocks':{k:cells for k,cells in accepted.items() if len(cells)>1}}


def roundabout_ring(island,road,plant,locked):
    parts=[]
    for component in get_parts(island):
        if component.geom_type!='Polygon' or component.area<50:continue
        # Physical inner roadway edge, not a guessed circle. A 0.55 m trim
        # is verge/curb, not a designated pedestrian crossing or route.
        outer=cut(meet(component,road.buffer(.63)),road.buffer(.08))
        if outer.is_empty:continue
        valid=cut(outer,union_all([plant.buffer(.05),locked],grid_size=.004))
        if valid.area>=outer.area*.995:parts.append(valid)
    return union_all(parts,grid_size=.004)


def load_boundary_locks(root):
    path=root/'config/pavement_preserved_edges.json'
    if not path.exists():return Polygon()
    return union_all([Polygon(row['boundary_xz']).buffer(0) for row in json.loads(path.read_text())['areas']],grid_size=.004)


def mark_world_installed(world, idx):
    # Commit the runtime mode only after the complete geometry pass succeeded.
    idx['sidewalk_geometry_version']=1
    with tempfile.TemporaryDirectory(dir=world) as tmp:
        path=Path(tmp)/'world_index.json'
        path.write_text(json.dumps(idx,ensure_ascii=False,indent=2)+'\n')
        path.replace(world/'world_index.json')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',type=Path,default=BASE)
    p.add_argument('--tiles',type=Path,required=True,help='Prior pavement coverage, used only as generation evidence')
    p.add_argument('--chunk',action='append');p.add_argument('--write',action='store_true')
    p.add_argument('--plan-only',action='store_true',help='Print whole-block decisions, without writing meshes')
    p.add_argument('--approved-file',type=Path,help='Trusted cached block plan for local QA, does not set the world marker')
    p.add_argument('--ring-preview',action='store_true',help='Compare a narrow stone ring locally, never activate runtime mode')
    a=p.parse_args(); print(json.dumps(runs(a.root,a.tiles,a.write,set(a.chunk or []),a.approved_file,a.plan_only,a.ring_preview),indent=2))
