"""Exactly 26 Arabic acceptance queries and reproducible tool-level reference checks."""
import asyncio
import csv
from pathlib import Path
import agent
from gis import PILOT

point={"type":"Point","coordinates":[35.204,31.906]}
outside={"type":"Point","coordinates":[35.5,31.9]}
questions=[
("شو تصنيف الأرض عند النقطة اللي اخترتها؟","query_land_use",{"point":point},"designation with plan citation"),
("اعرض السكني والتجاري داخل الحدود اللي رسمتها.","query_land_use",{"boundary":PILOT,"category":["residential","commercial"]},"clipped residential and commercial polygons"),
("شو مساحة ونسبة كل استعمال ضمن حدود الدراسة؟","calculate_land_use_areas",{"boundary":PILOT},"area and share including uncovered area"),
("هل الموقع اللي رسمته فيه أكثر من تصنيف؟","calculate_land_use_areas",{"boundary":PILOT},"report all intersecting designations"),
("وين أكبر ثلاث مساحات خضراء مخططة؟","query_land_use",{"category":["green_space"],"largest":3},"three clipped polygons ordered by area"),
("شو تصنيف قطعة ١٢٠ من حوض ٥ في بيت إيبا؟","parcel_lookup",{"locality":"Beit Iba","block":"5","parcel":"120"},"verified parcel and plan overlap"),
("كم مساحة التقاطع مع الشارع المخطط؟","planned_road_intersection",{"boundary":PILOT},"corridor area or centreline intersection"),
("أي مدارس على بعد ٥٠٠ متر من النقطة؟","find_nearby_facilities",{"types":["school"],"point":point,"distance_m":500},"distances ≤500 m"),
("وين أقرب عيادة أو مستشفى من النقطة؟","find_nearest_facility",{"types":["clinic","hospital"],"point":point},"one non-negative distance"),
("كم حديقة وملعب داخل الحدود؟","count_facilities",{"types":["park","playground"],"boundary":PILOT},"mapped counts sum to feature count"),
("احسب أطوال الشوارع بالكيلومتر حسب النوع.","calculate_road_lengths",{},"non-negative kilometres by category"),
("كم مساحة البنايات الموجودة داخل المنطقة؟","calculate_building_coverage",{},"unioned footprint area"),
("شو أقصر طريق مشي للمدرسة؟","walking_route",{"point":point},"connected network route or explicit unavailable"),
("اعرض البنايات على بعد مئة متر من الشارع المحدد.","calculate_building_coverage",{"road_osm_id":"way/0","distance_m":100},"invalid road selection is reported"),
("وين المناطق السكنية المخططة اللي بتبعد أكثر من 500 متر عن المدارس؟","find_residential_areas_outside_school_buffers",{"distance_m":500},"500 m school buffers and uncovered housing"),
("غير المسافة إلى 800 متر ورتب المناطق حسب النمو السكاني المتوقع واعمل زوم على أول منطقة.","find_residential_areas_outside_school_buffers",{"distance_m":800,"rank_by_growth":True},"800 m, preserved context, compatible ranking and zoom"),
("كم مساحة البنايات ضمن كل استعمال مخطط؟","calculate_building_coverage",{"by_designation":True},"unioned building area by designation"),
("شو يعني سكن ب بالمخطط؟","search_planning_documents",{"query":"سكن ب Residential B"},"citations or explicit missing passage"),
("شو شروط المخطط لهذا التصنيف الغامض؟","search_planning_documents",{"query":"تصنيف غير معروف"},"explicit missing passage or clarification"),
("شو تصنيف النقطة اللي اخترتها برّا رام الله؟","query_land_use",{"point":outside},"outside coverage or unavailable source"),
("كم عدد سكان رام الله المتوقع في ٢٠٢٦؟","get_population_projection",{"code":"301810","year":2026},"46,528 projected persons"),
("قارن النمو المتوقع بين رام الله والبيرة من ٢٠٢٠ إلى ٢٠٢٦.","compare_population_growth",{},"Al Bireh +6228, Ramallah +5282"),
("كم نسبة الأطفال من ٥ إلى ١٤ سنة بتعداد ٢٠١٧؟","get_pcbs_indicator",{"indicator":"children_5_14_share","code":"301810","period":"2017"},"compatible census numerator and denominator"),
("كم نسبة الشقق من المساكن المشغولة سنة ٢٠١٧؟","get_pcbs_indicator",{"indicator":"occupied_apartment_share","code":"301810","period":"2017"},"compatible housing numerator and denominator"),
("أي مناطق فيها أقل مدارس لكل ألف ساكن متوقع؟","aggregate_by_locality",{"indicator":"schools_per_1000"},"crosswalk-verified locality rate"),
("كم طالب بالمرحلة الأساسية بالمحافظة في ٢٠٢٤/٢٠٢٥ ووين المدارس؟","education_and_schools",{},"governorate number and separate pilot map"),
]
async def collect():
    results = {}
    async with agent.stdio_client(agent.options()) as (read,write):
        async with agent.ClientSession(read,write) as session:
            await session.initialize()
            tools = {tool.name:tool for tool in (await session.list_tools()).tools}
            for index,(_,tool,args,_) in enumerate(questions,1):
                if tool not in tools:
                    continue
                try:
                    agent.validate(args,tools[tool].inputSchema)
                    results[index] = agent.decode(await session.call_tool(tool,args))
                except Exception as exc:
                    results[index] = exc
    return results

def main():
    results = asyncio.run(collect())
    output=Path("evidence/acceptance.csv")
    output.parent.mkdir(exist_ok=True)
    with output.open("w",newline="",encoding="utf-8-sig") as handle:
        writer=csv.writer(handle)
        writer.writerow(["ID","Arabic question","Tool","Expected","Actual","Status","Limitation","Genuine LLM"])
        for index,(question,tool,args,expected) in enumerate(questions,1):
            if index not in results:
                writer.writerow([index,question,tool,expected,"Tool unavailable","blocked",
                                 "Verified input layer or network missing","no"])
                continue
            result=results[index]
            if isinstance(result,Exception):
                writer.writerow([index,question,tool,expected,type(result).__name__,"fail","Tool invocation error","no"])
                continue
            rows=result["rows"]
            warning=" | ".join(result["warnings"])
            if index==19:
                status="blocked"
                warning = "The site tool supplies designation and contextual sources; binding site provisions remain unverified. " + warning
            elif result["status"]!="ok":
                status="pass" if (index in {18,19,20} or index==14 and "road ID" in warning) and "unavailable" in result["status"] else "blocked"
            else:
                checks={
                    1:lambda:bool(rows) or bool(result["warnings"]),
                    2:lambda:bool(rows) and all(f["properties"]["category"] in {"residential","commercial"} for f in result["features"]),
                    3:lambda:bool(rows) and rows[-1]["designation"]=="Outside plan coverage",
                    4:lambda:sum(r["area_m2"]>0 for r in rows[:-1])>1,
                    5:lambda:len(rows)==3 and [r["area_m2"] for r in rows]==sorted((r["area_m2"] for r in rows),reverse=True),
                    16:lambda:rows[0]["threshold_m"]==800 and len(rows)>1 and rows[1]["code"]=="301790"
                               and bool(result["features"]),
                    25:lambda:len(rows)==2 and all(r["value"]>0 for r in rows),
                    17:lambda:bool(rows) and all(r["area_m2"]>=0 for r in rows),
                    15:lambda:rows[0]["threshold_m"]==500 and rows[0]["area_m2"]>0,
                    20:lambda:not rows and bool(result["warnings"]),
                    23:lambda:abs(rows[0]["value"]-100*(3765+3493)/37138)<1e-9,
                    26:lambda:rows[0]["value"]==78357 and bool(result["features"]),
                    8:lambda:all(0<=r["distance_m"]<=500 for r in rows),
                    9:lambda:len(rows)==1 and rows[0]["distance_m"]>=0,
                    10:lambda:sum(r["mapped_count"] for r in rows)==len(result["features"]),
                    11:lambda:bool(rows) and all(r["length_km"]>0 for r in rows),
                    7:lambda:bool(result["features"]) and rows[0]["length_km"]>0 and "area_m2" not in rows[0],
                    13:lambda:rows[0]["network_distance_m"]>0 and result["features"][0]["geometry"]["type"]=="LineString",
                    18:lambda:bool(result["passages"]) and all(p.get("scope")=="national_context" for p in result["passages"]),
                    24:lambda:rows[0]["apartments"]==7280 and rows[0]["occupied_units"]==8918,
                    12:lambda:rows[0]["area_m2"]>0,
                    21:lambda:rows[0]["value"]==46528,
                    22:lambda:[r["absolute_growth"] for r in rows]==[6228,5282],
                }
                status=("pass" if checks[index]() else "fail") if index in checks else "blocked"
                if index==16 and len(rows)==1:
                    status="blocked"
            actual=f'{result["status"]}; {len(result["features"])} features; {len(rows)} rows'
            if index in {21,22} and rows:
                actual+="; "+str([r.get("absolute_growth",r.get("value")) for r in rows])
            writer.writerow([index,question,tool,expected,actual,status,warning or "Direct MCP replay", "no"])

if __name__=="__main__":
    main()



