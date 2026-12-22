"""Import the public municipal proposed-road line layer for local education."""
from datetime import datetime, timezone
from shapely.geometry import LineString, MultiLineString, mapping

from gis import DATA, PILOT
from import_planning import fetch
from prepare_data import snapshot

URL = "https://service.ramallah-gis.ps/arcgis/rest/services/Basemap/Proposed_roads/MapServer/0"

def main():
    metadata = fetch(URL, f="json")
    if metadata.get("geometryType") != "esriGeometryPolyline" or "Query" not in metadata.get("capabilities",""):
        raise ValueError("Expected the municipal queryable proposed-road polyline layer.")
    coords = PILOT["coordinates"][0]
    extent = [min(p[i] for p in coords) for i in (0,1)] + [max(p[i] for p in coords) for i in (0,1)]
    filters = dict(where="1=1",geometry=",".join(map(str,extent)),geometryType="esriGeometryEnvelope",
                   inSR=4326,spatialRel="esriSpatialRelIntersects")
    ids = set(fetch(URL+"/query",f="json",returnIdsOnly="true",**filters)["objectIds"])
    features,received = [],set()
    for offset in range(0,len(ids),100):
        page = fetch(URL+"/query",f="json",outFields="OBJECTID,PROJECT_NO",outSR=4326,
                     orderByFields="OBJECTID",resultOffset=offset,resultRecordCount=100,**filters)
        if page.get("spatialReference",{}).get("wkid") != 4326:
            raise ValueError("Unexpected proposed-road coordinate system.")
        for row in page["features"]:
            properties = row["attributes"]
            oid = properties["OBJECTID"]
            if oid in received:
                raise ValueError("Duplicate proposed-road object ID.")
            received.add(oid)
            parts = [LineString(path) for path in row["geometry"]["paths"] if len(path)>1]
            if not parts:
                continue
            geom = parts[0] if len(parts)==1 else MultiLineString(parts)
            if geom.is_empty or not geom.is_valid or not geom.length:
                continue
            features.append({"type":"Feature","geometry":mapping(geom),
                             "properties":dict(properties,category="planned_road")})
    if ids != received or not features:
        raise ValueError("Incomplete proposed-road response for the pilot.")
    source = {"name":"Ramallah GIS / Proposed roads","url":URL,"date":"undated",
              "downloaded":datetime.now(timezone.utc).isoformat(),"crs":"EPSG:4326",
              "license":"Public query for local educational analysis; redistribution permission unconfirmed.",
              "limitations":"Official proposed-road linework. Legal status, corridor width and plan vintage are unconfirmed.",
              "coverage":"Ramallah pilot analysis window","feature_count":len(features)}
    snapshot(DATA/"planned_roads.geojson",{"type":"FeatureCollection","source":source,"features":features})
    print(f"Proposed-road lines saved: {len(features)} of {len(ids)} in the pilot selection.",flush=True)

if __name__=="__main__":
    main()
