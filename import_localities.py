"""Retrieve two UNDP locality polygons and verify the published PCBS key crosswalk."""
from datetime import datetime,timezone
import csv
import json

from shapely.geometry import shape

from gis import DATA
from import_planning import fetch
from prepare_data import snapshot
from pcbs import lookup

URL = "https://geosmarthosting.undp.org/arcgis/rest/services/Hosted/Administative_boundaries/FeatureServer/0"
KEYS = {"12301810":"301810","12301790":"301790"}

def main():
    metadata=fetch(URL,f="json")
    if metadata.get("name")!="Localities_Palestine" or metadata.get("geometryType")!="esriGeometryPolygon":
        raise ValueError("Unexpected source layer identity or geometry.")
    response=fetch(URL+"/query",f="geojson",where="loccode IN ('12301810','12301790')",outFields="*",outSR=4326)
    features=response["features"]
    if len(features)!=len(KEYS) or {f["properties"]["loccode"] for f in features}!=KEYS.keys():
        raise ValueError("Expected one polygon per published locality code.")
    for item in features:
        props=item["properties"]
        code=KEYS[props["loccode"]]
        source=lookup("population_projection",code,2026)[0]
        geom=shape(item["geometry"])
        if props["govcode"]!="1230" or props["nameen"]!=source["geography"] or props["namear"]!=source["name_ar"]:
            raise ValueError("Locality code, governorate and bilingual names must agree.")
        if geom.is_empty or not geom.is_valid or not geom.geom_type.endswith("Polygon"):
            raise ValueError("Invalid boundary geometry.")
        props.update(pcbs_code=code,crosswalk_verified=True,category="locality")
    edit=metadata.get("editingInfo",{}).get("lastEditDate")
    source={"name":"UNDP GeoSmart • Localities_Palestine","url":URL,
            "date":datetime.fromtimestamp(edit/1000,timezone.utc).date().isoformat() if edit else "undated",
            "downloaded":datetime.now(timezone.utc).isoformat(),"crs":"EPSG:4326",
            "license":"Local educational query. Redistribution and boundary vintage unconfirmed.",
            "coverage":"Ramallah and Al Bireh coded localities",
            "limitations":"Codes and both names match PCBS. Boundary vintage and legal status are unconfirmed."}
    snapshot(DATA/"localities.geojson",{"type":"FeatureCollection","source":source,"features":features})
    with (DATA/"crosswalk.csv").open("w",encoding="utf-8",newline="") as handle:
        writer=csv.writer(handle)
        writer.writerow(["pcbs_code","locality","boundary_source","source_code","status","reason"])
        for item in features:
            p=item["properties"]
            writer.writerow([p["pcbs_code"],p["nameen"],URL,p["loccode"],"verified_code",
                             "Published governorate and bilingual names agree; boundary vintage unconfirmed"])

if __name__=="__main__":
    main()
