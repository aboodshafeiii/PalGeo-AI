"""Verify actual model selections and compare independent QGIS reference measurements."""
import asyncio
import json
import math
from pathlib import Path
import sys

from shapely.geometry import box, Point, LineString
import agent
from gis import area,outside,layer,clips,project,PILOT

EVIDENCE=Path("evidence")
EVIDENCE.mkdir(exist_ok=True)

def qgis():
    ref=json.loads(Path("qgis_reference.json").read_text(encoding="utf-8"))
    site=box(0,0,100,100)
    school=Point(105,50)
    remaining,buffers=outside([(site,{})],[(school,{})],50,site)
    actual={"school_buffer_m2":buffers.area,"residential_difference_m2":area(remaining),
            "intersection_m2":site.intersection(box(30,20,120,80)).area,"site_area_m2":site.area,
            "school_distance_m":site.distance(school),
            "clipped_road_m":site.intersection(LineString([(-10,30),(150,30)])).length}
    if "osm_pilot_road_length_m" in ref:
        actual["osm_pilot_road_length_m"]=sum(g.length for g,_ in clips(layer("roads")[0],project(PILOT)))
    if "local_residential_outside_500_m2" in ref:
        from gis import categories,deduplicate
        residential=categories(layer("landuse")[0],["residential"])
        schools=list(deduplicate(categories(layer("facilities")[0],["school"])))
        for distance in (500,800):
            remaining,_=outside(residential,schools,distance,project(PILOT))
            actual[f"local_residential_outside_{distance}_m2"]=area(remaining)
    if "official_proposed_road_length_m" in ref:
        from shapely import union_all
        actual["official_proposed_road_length_m"]=union_all(
            [g for g,_ in clips(layer("planned_roads")[0],project(PILOT)) if g.length>0]).length
    rows={}
    for name,value in actual.items():
        delta=abs(ref[name]-value)
        tolerance = 0.1 if name.startswith("local_residential") else 1e-6
        rows[name]={"qgis":ref[name],"application":value,"difference":delta,"tolerance":tolerance,
                    "status":"pass" if math.isclose(ref[name],value,rel_tol=0,abs_tol=tolerance) else "fail"}
    return {"version":ref["qgis_version"],"crs":ref["crs"],"input":ref["input"],"checks":rows}

async def llm():
    queries=[
        ("كم عدد سكان رام الله المتوقع في ٢٠٢٦؟","get_population_projection",{"year":2026,"code":"301810"}),
        ("وين المناطق السكنية المخططة اللي بتبعد أكثر من 500 متر عن المدارس؟",
         "find_residential_areas_outside_school_buffers",{"distance_m":500}),
        ("غير المسافة إلى 800 متر ورتب المناطق حسب النمو السكاني المتوقع واعمل زوم على أول منطقة.",
         "find_residential_areas_outside_school_buffers",{"distance_m":800,"rank_by_growth":True}),
    ]
    previous=None
    rows=[]
    for question,expected,args in queries:
        try:
            answer,result,context=await agent.ask(question,"Arabic",None,None,previous)
            correct=bool(result and context["tool"]==expected and
                         all(context["args"].get(k)==v for k,v in args.items()))
            rows.append({"question":question,"genuine_llm":True,"selection":context,"answer":answer,
                         "expected":{"tool":expected,"args":args},"status":"pass" if correct else "fail",
                         "data_status":result["status"] if result else "clarification",
                         "warnings":result["warnings"] if result else []})
            previous=context
        except Exception as exc:
            rows.append({"question":question,"status":"fail","error":type(exc).__name__+": "+str(exc)[:250]})
    return {"model":agent.MODEL,"checks":rows}

if __name__=="__main__":
    result=asyncio.run(llm()) if "--llm" in sys.argv else qgis()
    name="llm" if "--llm" in sys.argv else "qgis"
    (EVIDENCE/(name+".json")).write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")


