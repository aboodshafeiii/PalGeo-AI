"""Fetch dated OSM snapshots and build the pilot PCBS table."""
import csv
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
import sys
from urllib.parse import urlencode

import requests
from shapely.geometry import Point, LineString, Polygon, mapping

from gis import DATA

PCBS = "https://microdata.pcbs.gov.ps/statisticsIndicatorsTables.aspx?lang=en&table_id=701"
OSM = "https://www.openstreetmap.org/copyright"
BBOX = (31.852, 35.133, 31.958, 35.261)
ENDPOINTS = ("https://overpass-api.de/api/interpreter",
             "https://overpass.kumi.systems/api/interpreter",
             "https://overpass.private.coffee/api/interpreter")
# Transcribed from and checked against PCBS table 701. Fixed-year facts are
# retained locally so these pilot lookups work without the publication website.
PROJECTIONS = [
    ("301810", "Ramallah", "رام الله", [38660,39512,40375,41246,42122,42999,43880,44762,45644,46528]),
    ("301790", "Al Bireh", "البيرة", [45576,46581,47599,48625,49657,50692,51730,52770,53810,54853]),
    ("", "Ramallah & Al-Bireh Governorate", "محافظة رام الله والبيرة",
     [326008,333194,340475,347818,355202,362602,370030,377465,384903,392363]),
]

def snapshot(path, obj):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")
    temporary.replace(path)

def prepare_pcbs():
    path = DATA / "pcbs.csv"
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["code","geography","name_ar","geography_type","period","value",
                         "indicator","unit","data_type","source","published","source_table","pdf_page"])
        projection_rows = list(PROJECTIONS)
        published_path = DATA / "pcbs701_localities.csv"
        if published_path.exists():
            with published_path.open(encoding="utf-8-sig",newline="") as source:
                published = list(csv.DictReader(source))
            known = {code:(name, ar, values) for code,name,ar,values in PROJECTIONS if code}
            seen = set()
            for row in published:
                code = row["code"]
                values = [int(row[str(year)]) for year in range(2017,2027)]
                if code in seen or len(code) != 6 or not code.isdigit() or min(values) < 0:
                    raise ValueError("Invalid or duplicate PCBS projection row.")
                seen.add(code)
                if code in known:
                    if values != known[code][2]:
                        raise ValueError("Pilot values disagree with official PCBS table 701.")
                    continue
                projection_rows.append((code,row["name"],"",values))
        for code, name, ar, values in projection_rows:
            for year, value in enumerate(values, 2017):
                writer.writerow([code,name,ar,"locality" if code else "governorate",year,value,
                                 "population_projection","persons","projection",PCBS,"2021-05-30"])

        census = "https://www.pcbs.gov.ps/Downloads/book2415.pdf"
        for code,name,ar,values in PROJECTIONS[:2]:
            totals = {"301810": (37138,3765,3493,51), "301790": (43775,4709,4377,50)}
            total,age_5_9,age_10_14,page = totals[code]
            for indicator,value in zip(("census_population","age_5_9","age_10_14"),(total,age_5_9,age_10_14)):
                writer.writerow([code,name,ar,"locality","2017",value,indicator,"persons","census",
                                 census,"2019-02","Table 2",page])
        # PCBS book 2415, Table 20 (PDF pages, not the printed footer).
        for (code,name,ar,_),(total,apartments,page) in zip(PROJECTIONS[:2],[(8918,7280,120),(10102,8220,119)]):
            for indicator,value in (("occupied_housing_units",total),("occupied_apartments",apartments)):
                writer.writerow([code,name,ar,"locality","2017",value,indicator,"housing units",
                                 "census",census,"2019-02","Table 20",page])
        for indicator, value in (("occupied_housing_units",70188),("occupied_apartments",44591)):
            writer.writerow(["",PROJECTIONS[2][1],PROJECTIONS[2][2],"governorate","2017",value,
                             indicator,"housing units","census","https://www.pcbs.gov.ps/downloads/book2383.pdf",
                             "2018","Table 22",104])
        writer.writerow(["",PROJECTIONS[2][1],PROJECTIONS[2][2],"governorate","2024/2025",78357,
                         "basic_stage_enrolment","students","administrative statistics",
                         "https://pcbs.gov.ps/Portals/_Rainbow/Documents/Basic_Students_en.html","",
                         "All supervising authorities, both sexes",""])

def collect(group, filter_expression):
    bbox = ",".join(map(str, BBOX))
    query = f"[out:json][timeout:45];({filter_expression.replace('BBOX', bbox)});out geom;"
    errors = []
    for endpoint in ENDPOINTS:
        try:
            response = requests.get(endpoint, params={"data":query}, timeout=(8, 55),
                                    headers={"User-Agent":"PalGeoAI/1.0 (university GIS; limited pilot window)"})
            response.raise_for_status()
            payload = response.json()
            if payload.get("remark") or "elements" not in payload:
                raise ValueError(payload.get("remark", "invalid response"))
            break
        except (requests.RequestException, ValueError) as exc:
            errors.append(f"{endpoint}: {str(exc).split('?')[0]}")
    else:
        raise RuntimeError(" | ".join(errors))
    features = []
    for row in payload["elements"]:
        tags = row.get("tags", {})
        category = tags.get("highway") or tags.get("amenity") or tags.get("leisure") or tags.get("healthcare") or "building"
        category = {"doctors":"clinic", "health_centre":"clinic"}.get(category, category)
        if row["type"] == "node":
            geom = Point(row["lon"], row["lat"])
        elif row.get("geometry"):
            coords = [(p["lon"],p["lat"]) for p in row["geometry"] if p]
            if len(coords) < 2:
                continue
            geom = Polygon(coords) if group != "roads" and len(coords) >= 4 and coords[0] == coords[-1] else LineString(coords)
            if group == "buildings" and geom.geom_type != "Polygon":
                continue
        else:
            continue
        features.append({"type":"Feature","geometry":mapping(geom),"properties":
                         {**tags,"category":category,"osm_id":f"{row['type']}/{row['id']}"}})
    if not features:
        raise ValueError("Empty OSM response")
    source = {"name":"© OpenStreetMap contributors","url":OSM,"provider":endpoint,
              "license":"ODbL 1.0","coverage_bbox_s_w_n_e":BBOX,"crs":"EPSG:4326",
              "date":payload.get("osm3s",{}).get("timestamp_osm_base"),
              "downloaded":datetime.now(timezone.utc).isoformat(),
              "limitations":"Nodes and ways only. OSM coverage is incomplete."}
    snapshot(DATA / (group + ".geojson"), {"type":"FeatureCollection","features":features,"source":source})

def main():
    DATA.mkdir(exist_ok=True)
    prepare_pcbs()
    groups = {
        "facilities": 'nwr["amenity"~"^(school|hospital|clinic|doctors|pharmacy)$"](BBOX);nwr["leisure"~"^(park|playground)$"](BBOX);nwr["healthcare"~"^(clinic|health_centre|hospital)$"](BBOX);',
        "roads": 'way["highway"](BBOX);',
        "buildings": 'way["building"](BBOX);',
    }
    status = {}
    if "--offline" not in sys.argv:
        for name, expression in groups.items():
            if not (DATA / (name + ".geojson")).exists():
                try:
                    collect(name, expression)
                except (RuntimeError, ValueError) as exc:
                    status[name] = str(exc)
                    print(f"{name}: {exc}")
    files = {}
    for path in sorted(DATA.glob("*")):
        if path.suffix not in {".geojson", ".csv"}:
            continue
        metadata = {"sha256":hashlib.sha256(path.read_bytes()).hexdigest(),"format":path.suffix[1:]}
        if path.suffix == ".geojson":
            layer = json.loads(path.read_text(encoding="utf-8"))
            metadata.update(layer["source"], feature_count=len(layer["features"]),
                            fields=sorted({key for f in layer["features"] for key in f["properties"]}))
        else:
            with path.open(encoding="utf-8-sig",newline="") as source:
                records = list(csv.DictReader(source))
            metadata.update(url=PCBS, publication="2021-05-30", rows=len(records),
                            fields=list(records[0]) if records else [],
                            coverage="Published locality and governorate records")
        files[path.name] = metadata
    snapshot(DATA / "sources.json", {"files":files,"retrieval_errors":status})

if __name__ == "__main__":
    main()


