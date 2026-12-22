"""PalGeo AI | Abd Alkareem Shafie, Bushra Hourani, Sofyan Alawneh."""
import json
from pathlib import Path
from functools import lru_cache

from pyproj import Transformer
from shapely import make_valid, union_all
from shapely.geometry import shape, mapping, Point, box
from shapely.ops import transform

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
# Ramallah lies inside UTM zone 36N. This WGS84 projection uses metres
# and keeps local distortion small. GeoJSON coordinates remain WGS84.
CRS = "EPSG:32636"
TO_METRIC = Transformer.from_crs(4326, CRS, always_xy=True).transform
TO_MAP = Transformer.from_crs(CRS, 4326, always_xy=True).transform
# An analysis window, never a municipal or PCBS boundary.
PILOT = mapping(box(35.165, 31.882, 35.229, 31.928))
PILOT_NAME = "Ramallah pilot analysis window"

@lru_cache(maxsize=12)
def layer(name):
    path = DATA / (name + ".geojson")
    if not path.is_file():
        return [], {}
    data = json.loads(path.read_text(encoding="utf-8"))
    features = []
    for item in data["features"]:
        if item.get("geometry"):
            geom = project(item["geometry"])
            if not geom.is_empty:
                features.append((geom, item.get("properties") or {}))
    return features, data.get("source", {})

def project(geometry):
    return make_valid(transform(TO_METRIC, shape(geometry)))

def feature(geometry, properties):
    return {"type": "Feature", "geometry": mapping(transform(TO_MAP, geometry)),
            "properties": properties}

def clips(items, boundary):
    return [(g.intersection(boundary), p) for g, p in items if g.intersects(boundary)]

def area(items):
    # Union first so overlapping footprints count only once.
    return union_all([g for g, _ in items]).area

def measures(sq_m, denominator):
    return {"area_m2": round(sq_m, 2), "dunams": round(sq_m / 1000, 4),
            "percent_of_study_area": round(sq_m / denominator * 100, 3) if denominator else None}

def deduplicate(items):
    polygons = [(g, p) for g, p in items if g.geom_type.endswith("Polygon")]
    seen = set()
    for g, p in items:
        key = p.get("osm_id")
        if key in seen and key is not None:
            continue
        name = (p.get("name") or "").strip().casefold()
        if isinstance(g, Point) and any(
            pg.covers(g) and pp.get("category") == p.get("category")
            and (not name or not pp.get("name") or pp["name"].strip().casefold() == name)
            for pg, pp in polygons
        ):
            continue
        seen.add(key)
        yield g, p

def outside(zones, facilities, distance, boundary):
    # Buffer the mapped facility geometry, including facilities outside the
    # study boundary. Merge buffers before subtraction to avoid double counting.
    buffers = union_all([g.buffer(distance, quad_segs=24) for g, _ in facilities
                         if g.distance(boundary) <= distance])
    return [(g.difference(buffers), p) for g, p in clips(zones, boundary)], buffers

def categories(items, values):
    return [(g, p) for g, p in items if p.get("category") in values]
