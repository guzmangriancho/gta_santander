"""Propose parking paint over existing asphalt, never change the road mesh groups.

A mapped parking footprint is not evidence that a nearby grey surface is safe
for manoeuvres. A positive paint preview requires a sourced service access,
its verified aisle envelope and protected islands/crossings/mouths. The
first pass still measures every polygon, even where that evidence is absent.
"""
from collections import Counter
from pathlib import Path
import argparse
import hashlib
import json
import re

import numpy as np
from shapely import LineString, Polygon, box, union_all
from shapely.affinity import scale, translate

from pipeline.interchanges.perimetro import get, group_bytes, mesh
from pipeline.marcas.apron import bay_exit_template, draw_bay_marks, lines, to_frame
from pipeline.marcas.approved_parking import verify_mesh
from pipeline.marcas.parkings import Painter, RoadDeck, WHITE
from pipeline.marcas.street_pockets import rect_frame

BAY_WIDTH, BAY_DEPTH = 2.5, 5.0
EDGE_CLEARANCE = .10


def sections(poly, u0, u1, t0, t1, step=.20):
    positions = np.linspace(u0, u1, max(2, int(np.ceil((u1-u0)/step)) + 1))
    return [max((piece.length for piece in lines(poly.intersection(LineString([(u,t0),(u,t1)])))), default=0.)
            for u in positions]


def choose_row(strip, driveable):
    """Find complete bays and their exits on supported and unprotected ground."""
    depth, width = BAY_DEPTH, BAY_WIDTH
    tpl = bay_exit_template(6.05, width, depth, 4.6, 1.85, 2.7/np.tan(np.radians(33.)))
    x0, y0, x1, y1 = strip.bounds
    best, counts = [], Counter()
    for front in np.arange(y1, y0 + depth - .001, -.10):
        rear = front - depth  # verified service aisle on the positive t side
        for shift in np.arange(0., width, .25):
            accepted = []
            for u in np.arange(x0 + shift, x1 - width + .00001, width):
                cell = box(u,rear,u+width,front)
                if not strip.covers(cell):
                    counts['incomplete_footprint'] += 1
                    continue
                exits = (translate(scale(tpl, xfact=sign, yfact=-1, origin=(0,0)), xoff=u+width/2, yoff=front) for sign in (-1,1))
                if not any(driveable.covers(turn) for turn in exits):
                    counts['unsupported_or_protected_turn'] += 1
                    continue
                accepted.append([[u,front],[u+width,front],[u+width,rear],[u,rear]])
            if len(accepted) > len(best):
                best = accepted
    return best, dict(counts)


def analyze(base, site, out=None):
    way, ck = str(site['way']), site['chunk']
    if not re.fullmatch(r'[0-9]+', way) or not re.fullmatch(r'c_[0-9]+_[0-9]+', ck):
        raise ValueError('invalid OSM way or tile ID')
    poly = Polygon(site['world'])
    if not poly.is_valid or poly.area < BAY_DEPTH*BAY_WIDTH:
        raise ValueError('invalid parking polygon')
    directory, graph, center = get(base, ck)
    if not box(center[0]-249.95,center[2]-249.95,center[0]+249.95,center[2]+249.95).covers(poly):
        return dict(way=way,chunk=ck,status='review',bays=0,reason='cross_tile_apron')
    g = mesh(base, ck)
    region = box(*poly.buffer(18).bounds)
    deck = RoadDeck(g[:2], region)
    paved = union_all(deck.polys, grid_size=.002)
    org, u, v, span = rect_frame(poly,paved)
    fn = lambda p: to_frame(p,org,u,v)
    bound = fn(poly)
    available = fn(paved.intersection(poly))
    x0,t0,x1,t1 = bound.bounds
    support = sections(available,x0,x1,t0-.02,t1+.02)
    if not paved.is_valid or available.is_empty:
        return dict(way=way,chunk=ck,status='rejected',bays=0,reason='no_existing_asphalt')
    outrow = dict(way=way,chunk=ck,status='rejected',bays=0,
                  mapped_m2=round(poly.area,2),supported_m2=round(available.area,2),
                  support_ratio=round(available.area/poly.area,4),
                  transverse_support_max_m=round(max(support),3),
                  measured_stations=len(support),design_depth_m=BAY_DEPTH)
    # A bay has at least 2.5 m of frontage. Sampling at <=0.2 m cannot
    # completely miss a valid 5 m full section if such a bay fits this frame.
    if max(support) < BAY_DEPTH:
        outrow['reason'] = 'insufficient_transverse_existing_asphalt'
        return outrow
    source = site.get('access_evidence', {})
    if not (source.get('source') and source.get('service_way') and source.get('aisle_world')
            and source.get('protected_world') and source.get('mouths_world')
            and len(source['mouths_world']) >= 2):
        return dict(outrow,status='review',reason='separate_service_aisle_or_protected_bounds_unverified')
    aisle = Polygon(source['aisle_world'])
    mouths = [Polygon(p) for p in source['mouths_world']]
    protected = [Polygon(p) for p in source['protected_world']]
    if any(not p.is_valid or p.area < .25 or not region.covers(p) for p in [aisle,*mouths,*protected]):
        return dict(outrow,status='review',reason='invalid_protection_geometry')
    def axis(e):
        return LineString((np.asarray(e['spline_points_local'])+center)[:,[0,2]])
    edges = [e for e in graph['edges'] if e['structure']=='ground' and not e['is_shared_pedestrian']]
    service = [axis(e) for e in edges if e['highway']=='service' and str(e['osm_id'])==str(source['service_way'])]
    if not service or not all(any(q.intersects(m) for q in service) for m in mouths) or not any(q.intersection(aisle).length>=BAY_WIDTH*2 for q in service):
        return dict(outrow,status='review',reason='no_verified_native_service_connection')
    # Keep the whole surveyed travel lane free of parked cars; use only that
    # aisle, never the other carriageway or the median, for a bay manoeuvre.
    if fn(aisle).centroid.y < bound.centroid.y:
        org = org + u*span + v*(t0+t1)
        u,v = -u,-v
    barriers = [p.buffer(.20) for p in protected+mouths]
    barriers += [axis(e).buffer(float(e['width_m'])/2+.25) for e in edges
                 if str(e['osm_id'])!=str(source['service_way']) and axis(e).distance(poly)<10]
    for tri in g[3]:
        q = Polygon(tri[:,[0,2]])
        if q.is_valid and q.area > .0001 and q.intersects(region):
            barriers.append(q.buffer(.35))
    guard = union_all(barriers, grid_size=.002)
    strip = poly.intersection(paved).buffer(-EDGE_CLEARANCE).difference(aisle.buffer(.12)).difference(guard)
    if strip.is_empty:
        return dict(outrow,reason='no_unprotected_existing_stall_area')
    turns = paved.intersection(aisle.union(poly)).difference(guard)
    selected, rejects = choose_row(fn(strip),fn(turns))
    if len(selected)<2:
        return dict(outrow,reason='no_supported_guarded_row',checks=rejects)
    # Footprints and every sweep stay within the source masks. Sample again
    # at paint height; replay is staged, not applied to the game directory.
    cells = np.asarray(selected)
    cells = org + cells[:,:,0,None]*u + cells[:,:,1,None]*v
    ref_elev = [float(np.median((np.asarray(e['spline_points_local'])+center)[:,1]))
                for e in edges if str(e['osm_id'])==str(source['service_way']) and axis(e).intersects(aisle)]
    if not ref_elev:
        return dict(outrow,status='review',reason='no_aisle_surface_height')
    nominal = float(np.median(ref_elev))
    paint = Painter(deck)
    draw_bay_marks(paint,cells,lambda p: np.array([p[0],nominal,p[1]]),WHITE)
    if not paint.marks or paint.skipped:
        return dict(outrow,reason='paint_height_failed')
    fresh = np.array(paint.marks)
    if any(Polygon(tri[:,[0,2]]).intersects(guard) for tri in fresh):
        return dict(outrow,reason='paint_guard_overlap')
    src = directory/'roads_mesh.bin'
    result = group_bytes(src,fresh,center)
    verify_mesh(src.read_bytes(),result,False)
    if out is not None:
        (out/f'{way}-roads_mesh.bin').write_bytes(result)
    return dict(outrow,status='preview',bays=len(cells),reason='review_required_before_activation',
                checks=rejects,sha256=hashlib.sha256(result).hexdigest())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base',type=Path,required=True)
    parser.add_argument('--sites',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    args = parser.parse_args()
    base, out = args.base.resolve(), args.out.resolve()
    if out.is_relative_to(base):
        parser.error('preview output must be outside the base')
    out.mkdir(parents=True,exist_ok=False)
    rows = [analyze(base, site, out) for site in json.loads(args.sites.read_text())]
    report = json.dumps(rows,indent=2)+'\n'
    (out/'screen.json').write_text(report)
    print(report,end='')


if __name__ == '__main__':
    main()
