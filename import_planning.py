"""Import confirmed planning sources after verifying plan identity and reuse permission."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import requests
from pypdf import PdfReader
from shapely import make_valid, union_all
from shapely.geometry import Polygon, mapping

from gis import DATA
from prepare_data import snapshot

MAP = "https://service.ramallah-gis.ps/arcgis/rest/services/GEOMOLG/LANDUSE/MapServer/0"

def fetch(url,**params):
    response = requests.get(url,params=params,timeout=(10,40))
    response.raise_for_status()
    result = response.json()
    if result.get("error"):
        raise RuntimeError(result["error"])
    return result

def import_landuse(url,plan,license_note,date):
    metadata = fetch(url,f="json")
    if metadata.get("geometryType") != "esriGeometryPolygon":
        raise ValueError("Expected the published polygon layer.")
    oid = next(f["name"] for f in metadata["fields"] if f["type"] == "esriFieldTypeOID")
    major = next(field for field in metadata["fields"] if field["name"] == "MAJER_ZONES")
    major_codes = {int(item["code"]):item["name"].strip().casefold() for item in major["domain"]["codedValues"]}
    categories = {"residential":"residential","commercial":"commercial","industrial":"industrial",
                  "parks and open spaces":"green_space","road":"roads","public utility":"public_facilities"}
    common = {"where":"1=1","geometry":"35.165,31.882,35.229,31.928","geometryType":"esriGeometryEnvelope",
              "inSR":4326,"spatialRel":"esriSpatialRelIntersects"}
    object_ids = sorted(set(fetch(url+"/query",f="json",returnIdsOnly="true",**common)["objectIds"]))
    maximum = min(100,metadata.get("maxRecordCount",100))
    received = set()
    unusable = []
    features = []
    for offset in range(0,len(object_ids),maximum):
        page = fetch(url+"/query",f="json",outFields="*",outSR=4326,
                     orderByFields=oid,resultRecordCount=maximum,resultOffset=offset,**common)
        if page.get("spatialReference",{}).get("wkid") != 4326:
            raise ValueError("Expected WGS84 feature coordinates.")
        for row in page["features"]:
            props = row["attributes"]
            if props[oid] in received:
                raise ValueError("Duplicate planning feature.")
            received.add(props[oid])
            rings = row["geometry"]["rings"]
            # Esri polygons carry exterior and interior rings. XOR retains the
            # area inside an odd number of nested rings, including islands.
            geom = Polygon()
            for ring in rings:
                if len(ring) < 4:
                    continue
                repaired = make_valid(Polygon(ring))
                polygonal = [g for g in getattr(repaired,"geoms",[repaired])
                             if g.geom_type.endswith("Polygon")]
                geom = geom.symmetric_difference(union_all(polygonal))
            if geom.is_empty or not geom.geom_type.endswith("Polygon"):
                unusable.append(props[oid])
                continue
            key = major_codes.get(props.get("MAJER_ZONES"),"")
            props["category"] = categories.get(key,"unclassified")
            features.append({"type":"Feature","geometry":mapping(geom),"properties":props})
    if received != set(object_ids):
        raise ValueError("Feature pages did not match the study area's object ID list.")
    if not features:
        raise ValueError("The pilot extent returned no features.")
    source = {"url":url,"name":"GeoMOLG / Ramallah municipality","plan":plan,"license":license_note,
              "date":date,"crs":"EPSG:4326","original_crs":metadata.get("extent",{}).get("spatialReference"),
              "downloaded":datetime.now(timezone.utc).isoformat(),"feature_count":len(features),
              "classification_domain":major_codes,"queried_count":len(received),
              "unusable_geometry_ids":unusable}
    snapshot(DATA/"landuse.geojson",{"type":"FeatureCollection","source":source,"features":features})

def index_document(pdf,metadata):
    required = {"title","municipality","plan","date","url","reuse"}
    if not required <= metadata.keys() or any(not metadata[key] for key in required):
        raise ValueError("Document metadata requires title, municipality, plan, date, URL and reuse.")
    path = DATA/"planning_index.json"
    chunks = json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else []
    chunks = [c for c in chunks if c["url"] != metadata["url"]]
    new = []
    for page_number,page in enumerate(PdfReader(pdf).pages,1):
        words = re.sub(r"\s+"," ",page.extract_text() or "").split()
        for offset in range(0,len(words),115):
            text = " ".join(words[offset:offset+145])
            new.append(dict(metadata,page=page_number,text=text,chunk_id=f"{metadata['url']}#{page_number}-{offset}"))
    if not new:
        raise ValueError("The PDF contains no extractable text.")
    snapshot(path,[*chunks,*new])

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command",required=True)
    plan = commands.add_parser("landuse")
    plan.add_argument("--url",default=MAP)
    plan.add_argument("--plan",required=True)
    plan.add_argument("--date",required=True)
    plan.add_argument("--reuse",required=True)
    document = commands.add_parser("document")
    document.add_argument("pdf",type=Path)
    document.add_argument("metadata",type=Path)
    args = parser.parse_args()
    DATA.mkdir(exist_ok=True)
    if args.command == "landuse":
        import_landuse(args.url,args.plan,args.reuse,args.date)
    else:
        index_document(args.pdf,json.loads(args.metadata.read_text(encoding="utf-8-sig")))




