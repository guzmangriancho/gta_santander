"""Apply artificial-island road terminals before generating geometry or the map.

Each removal is a station interval on the frozen source LineString, with a
pair of UTM witnesses. The check deliberately fails if a new OSM import moves
or reverses the surveyed road, rather than silently trimming another segment.
"""
from __future__ import annotations
import json
from pathlib import Path
from shapely.geometry import LineString, Point
from shapely.ops import substring

RELATIVE_PATH=Path('datos_reales/road_terminals.json')

def load_road_terminals(repo_root: Path) -> dict:
    path=repo_root/RELATIVE_PATH
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding='utf-8'))['ways']

def trim_road_source(coords, edits):
    if not edits:
        return [coords]
    source=LineString(coords)
    if abs(source.length-float(edits['source_length_m'])) > .03:
        raise ValueError(f"Terminal source length changed for OSM {edits['osm_id']}")
    intervals=[]
    for cut in edits['remove']:
        start,end=cut['stations_m']
        if any(source.interpolate(st).distance(Point(utm)) > .035 for st,utm in zip([start,end],cut['witness_e_n'])):
            raise ValueError(f"Terminal station moved for OSM {edits['osm_id']}")
        intervals.append((start,end))
    retained=[]
    cursor=0.
    for start,end in sorted(intervals):
        if start>cursor+.1:
            retained.append(list(substring(source,cursor,start).coords))
        cursor=max(cursor,end)
    if cursor<source.length-.1:
        retained.append(list(substring(source,cursor,source.length).coords))
    return retained
