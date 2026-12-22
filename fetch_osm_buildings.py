"""Retrieve a pilot-scale building snapshot from public OSM map API tiles."""
from datetime import datetime, timezone
from xml.etree import ElementTree
import time

import requests
from shapely import make_valid
from shapely.geometry import Polygon, box, mapping

from gis import DATA
from prepare_data import snapshot

URL="https://api.openstreetmap.org/api/0.6/map"
BOUNDS=(35.164,31.881,35.230,31.929)

def fetch():
    west,south,east,north=BOUNDS
    middle_lon=(west+east)/2
    middle_lat=(south+north)/2
    tiles=[(x0,y0,x1,y1) for x0,x1 in [(west,middle_lon),(middle_lon,east)]
           for y0,y1 in [(south,middle_lat),(middle_lat,north)]]
    nodes={}
    ways={}
    retrieval=[]
    for i,tile in enumerate(tiles):
        reply=requests.get(URL,params={"bbox":",".join(f"{v:.6f}" for v in tile)},
                           headers={"User-Agent":"PalGeoAI/1.0 (academic pilot snapshot)"},timeout=(10,50))
        reply.raise_for_status()
        tree=ElementTree.fromstring(reply.content)
        retrieval.append({"url":reply.url,"date":reply.headers.get("Date")})
        for node in tree.findall("node"):
            nodes[node.get("id")]=(float(node.get("lon")),float(node.get("lat")))
        for way in tree.findall("way"):
            tags={tag.get("k"):tag.get("v") for tag in way.findall("tag")}
            if tags.get("building") in (None,"no"):
                continue
            refs=[node.get("ref") for node in way.findall("nd")]
            if len(refs)>=4 and refs[0]==refs[-1]:
                key="way/"+way.get("id")
                version=int(way.get("version",0))
                if key not in ways or version>=ways[key][0]:
                    ways[key]=(version,refs,tags)
        if i<len(tiles)-1:
            time.sleep(1)
    study=box(west,south,east,north)
    features=[]
    ignored=0
    for key,(_,refs,tags) in sorted(ways.items()):
        if any(ref not in nodes for ref in refs):
            ignored+=1
            continue
        geometry=make_valid(Polygon([nodes[ref] for ref in refs]))
        if geometry.is_empty or not geometry.geom_type.endswith("Polygon"):
            ignored+=1
            continue
        if geometry.intersects(study):
            features.append({"type":"Feature","geometry":mapping(geometry),
                             "properties":dict(tags,category="building",osm_id=key)})
    if not features:
        raise ValueError("Public map API returned no valid building polygons.")
    timestamp=datetime.now(timezone.utc).isoformat()
    source={"name":"© OpenStreetMap contributors","url":"https://www.openstreetmap.org/copyright",
            "provider":URL,"date":timestamp,"downloaded":timestamp,"requests":retrieval,
            "license":"ODbL 1.0","coverage_bbox_s_w_n_e":[south,west,north,east],"crs":"EPSG:4326",
            "invalid_or_incomplete":ignored,
            "limitations":"Snapshot date is retrieval time. Closed ways only. Relation-only buildings are absent."}
    snapshot(DATA/"buildings.geojson",{"type":"FeatureCollection","features":features,"source":source})
    print(f"{len(features)} mapped building footprints")
if __name__=="__main__":
    fetch()
