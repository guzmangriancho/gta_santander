"""Topology rules for joining mapped surface paths without creating stacked decks."""
from __future__ import annotations

from math import hypot
from typing import Iterable

from shapely import GeometryCollection, set_precision, unary_union
from shapely.geometry import LineString, Point, Polygon
from shapely.geometry.base import BaseGeometry
from shapely.ops import nearest_points
from shapely.strtree import STRtree

PAVED = frozenset({"asphalt", "concrete", "concrete:plates", "concrete:lanes", "paved",
                   "paving_stones", "paving_stones:lanes", "sett", "cobblestone", "brick",
                   "bricks", "stone", "granite", "flagstone", "tiles"})
SURFACE_PATH_KINDS = frozenset({"footway", "sidewalk", "pedestrian", "path"})
EPS = 0.001


def is_paved_surface_path(kind: str, surface: str | None, grade_separated: bool) -> bool:
    """Use mapped hard surfaces, not a guess based on an unclassified path."""
    return not grade_separated and kind in SURFACE_PATH_KINDS and surface in PAVED


def connector_candidates(
    mapped_paths: Iterable[tuple[LineString, float]],
    destinations: Iterable[BaseGeometry],
    allowed: BaseGeometry,
    forbidden: BaseGeometry,
    max_gap: float = 3.0,
    approve=None,
) -> BaseGeometry:
    """Fill short end gaps to an established at-grade edge; never connect across an obstacle.

    Each path record gives the centerline and full width. Run on unsplit paths or
    stitched neighbors before chunk clipping. `allowed` is the independently known
    hardscape corridor, not an arbitrary buffer around the road. A caller must
    supply at-grade destinations and exclude parks, structures and water.
    """
    dest = [d for d in destinations if not d.is_empty]
    if not dest or allowed.is_empty or max_gap <= .10:
        return GeometryCollection()
    tree = STRtree(dest)
    result: list[BaseGeometry] = []
    for line, width in mapped_paths:
        if len(line.coords) < 2 or width <= 0:
            continue
        # A closed path contains no endpoint to extend.
        if line.is_ring:
            continue
        for tip, behind in ((line.coords[0], line.coords[1]), (line.coords[-1], line.coords[-2])):
            anchor = Point(tip)
            dx, dz = tip[0] - behind[0], tip[1] - behind[1]
            length = hypot(dx, dz)
            if length < EPS:
                continue
            vx, vz = dx / length, dz / length
            near = sorted(int(i) for i in tree.query(anchor, predicate="dwithin", distance=max_gap))
            if any(dest[i].distance(anchor) < .10 for i in near):
                continue
            candidates: list[tuple[float, int, Polygon]] = []
            for i in near:
                target = nearest_points(anchor, dest[i])[1]
                dx, dz = target.x - anchor.x, target.y - anchor.y
                distance = hypot(dx, dz)
                if not .10 <= distance <= max_gap or (vx * dx + vz * dz) < .65 * distance:
                    continue
                # Cross the destination edge by a few cm before boolean clipping,
                # to avoid introducing a narrow seam from snapping.
                ex, ez = target.x + .05 * dx / distance, target.y + .05 * dz / distance
                rx, rz = -vz * width / 2, vx * width / 2
                ax, az = anchor.x - .05 * vx, anchor.y - .05 * vz
                link = Polygon([(ax + rx, az + rz), (ex + rx, ez + rz),
                                (ex - rx, ez - rz), (ax - rx, az - rz)])
                if not link.is_valid or link.area < .05 or link.intersection(forbidden).area > .002:
                    continue
                if link.difference(allowed).area > .02:
                    continue
                if approve is not None and not approve(anchor, target, link):
                    continue
                candidates.append((distance, i, link))
            if candidates:
                result.append(min(candidates, key=lambda c: (c[0], c[1]))[2])
    return set_precision(unary_union(result), EPS) if result else GeometryCollection()


def partition_pavement(mapped_deck: BaseGeometry, connections: BaseGeometry,
                       road: BaseGeometry, supplemental: BaseGeometry,
                       protected: BaseGeometry) -> tuple[BaseGeometry, BaseGeometry]:
    """Reserve one ownership per ground point; mapped paths own the join."""
    real = set_precision(mapped_deck.union(connections), EPS)
    exclusion = set_precision(road.union(protected), EPS)
    real = real.difference(exclusion)
    remaining = set_precision(supplemental, EPS).difference(exclusion).difference(real)
    return real, remaining
