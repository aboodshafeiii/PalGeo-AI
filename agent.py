"""Local MCP transport and model-selected GIS calls."""
import asyncio
import json
import os
import sys
from pathlib import Path

import requests
from dotenv import load_dotenv
from jsonschema import ValidationError, validate
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from tool_vocabulary import HINTS

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")
URL = os.getenv("PALGEO_LLM_URL", "http://127.0.0.1:11434/v1").rstrip("/")
MODEL = os.getenv("PALGEO_MODEL", "qwen2.5:3b")
HEADERS = {"Authorization": "Bearer " + os.environ["PALGEO_API_KEY"]} if os.getenv("PALGEO_API_KEY") else {}

def health():
    try:
        reply = requests.get(URL + "/models",headers=HEADERS,timeout=2)
        reply.raise_for_status()
        return any(item.get("id") == MODEL for item in reply.json().get("data",[]))
    except (requests.RequestException, ValueError):
        return False

def model(messages):
    if URL == "http://127.0.0.1:11434/v1":
        reply = requests.post("http://127.0.0.1:11434/api/chat", timeout=(5,120),
            json={"model":MODEL,"messages":messages,"stream":False,"format":"json",
                  "options":{"temperature":0,"num_ctx":4096,"num_predict":220}})
        reply.raise_for_status()
        return json.loads(reply.json()["message"]["content"])
    reply = requests.post(URL + "/chat/completions",headers=HEADERS,timeout=(5,120),
        json={"model":MODEL,"messages":messages,"temperature":0,
              "response_format":{"type":"json_object"},"max_tokens":350})
    reply.raise_for_status()
    return json.loads(reply.json()["choices"][0]["message"]["content"])

def options():
    return StdioServerParameters(command=sys.executable,args=[str(ROOT / "server.py")],cwd=str(ROOT))

def decode(result):
    if result.isError:
        raise ValueError(result.content[0].text)
    return result.structuredContent or json.loads(result.content[0].text)

async def direct(name,args):
    async with asyncio.timeout(60):
        async with stdio_client(options()) as (read,write):
            async with ClientSession(read,write) as session:
                await session.initialize()
                tools = {t.name:t for t in (await session.list_tools()).tools}
                validate(args,tools[name].inputSchema)
                return decode(await session.call_tool(name,args))

def checked(selection, tools, point, boundary):
    name,args = selection.get("tool"),selection.get("args")
    if name not in tools or not isinstance(args,dict):
        raise ValueError("Model returned an unsupported tool or malformed arguments.")
    schema = tools[name].inputSchema
    properties = schema.get("properties",{})
    allowed = properties.keys() - {"point","boundary"}
    if not set(args) <= allowed:
        raise ValueError(f"Unsupported fields {sorted(set(args)-allowed)}. Allowed fields for {name}: {sorted(allowed)}.")
    # Only the map supplies coordinates. Remember semantic arguments for follow-ups.
    context = {"tool":name,"args":dict(args)}
    args = dict(args)
    if "point" in properties and point:
        args["point"] = point
    if "boundary" in properties and boundary:
        args["boundary"] = boundary
    validate(args,schema)
    return name,args,context

async def ask(question,language,point,boundary,previous,road_id=None):
    async with asyncio.timeout(260):
        async with stdio_client(options()) as (read,write):
            async with ClientSession(read,write) as session:
                await session.initialize()
                tools = {t.name:t for t in (await session.list_tools()).tools
                         if t.name not in {"calculate_buffer","intersect_polygons","get_feature_geometries"}}
                catalogue = []
                for tool in tools.values():
                    schema = tool.inputSchema
                    args = ", ".join(k + ("!" if k in schema.get("required",[]) else "")
                                     for k in schema.get("properties",{}) if k not in {"point","boundary"})
                    catalogue.append(f"{tool.name}({args}): {HINTS.get(tool.name,tool.description.splitlines()[0])}")
                prompt = (
                    "Select exactly one GIS tool. Output a JSON object with keys tool and args. "
                    "For a missing essential input return a JSON object with key clarification, in "+language+". "
                    "Use exact tool and argument names, no extra fields. Exclamation marks mean required. "
                    "Distances are numeric metres, years are integers, codes are strings. "
                    "Facilities: school, hospital, clinic, pharmacy, park, playground. "
                    "Land-use categories: residential, commercial, green_space. "
                    "For a ranked green polygon result use query_land_use with category [green_space] and integer largest. "
                    "For building footprints use calculate_building_coverage with by_designation true only when grouped by planning use. "
                    "Leave road_osm_id absent unless the request concerns proximity to a road. "
                    "For parks or playground COUNT use count_facilities, even inside a drawn map. "
                    "For total land-use area/share or multiple designations use calculate_land_use_areas with empty args. "
                    "find_nearby_facilities takes types list and numeric distance_m. "
                    "Translate Arabic-Indic digits into integers and do not put geometry in args. "
                    "Use walking_route for walking, planned_road_intersection for proposed road overlap, "
                    "and calculate_road_lengths for existing road lengths. "
                    "Use get_pcbs_indicator with children_5_14_share or occupied_apartment_share and period as a string. "
                    "For education enrolment with a school map use education_and_schools. "
                    "If a road is selected use its supplied OSM id; no selected road means ask for it. "
                    "A tool with a selected point or boundary may use it without putting geometry in args. "
                    "Ramallah locality code 301810, Al Bireh 301790. Use the supplied map selection. "
                    "If the latest message changes an earlier request, preserve its tool and unchanged arguments. "
                    "Enable rank_by_growth only if growth ranking or zoom is requested.\n"
                    "Example: كم عدد سكان رام الله المتوقع في ٢٠٢٦؟ => "
                    '{"tool":"get_population_projection","args":{"code":"301810","year":2026}}\n'
                    "Example: وين السكن المخطط الأبعد من 500 متر عن المدارس؟ => "
                    '{"tool":"find_residential_areas_outside_school_buffers","args":{"distance_m":500}}\n'
                    "Example follow-up: غير المسافة لـ800 متر ورتب حسب النمو => "
                    '{"tool":"find_residential_areas_outside_school_buffers","args":{"distance_m":800,"rank_by_growth":true}}\n'
                    "Tools:\n"+"\n".join(catalogue)
                )
                messages = [{"role":"system","content":prompt},
                            {"role":"user","content":json.dumps({"question":question,"previous":previous,
                            "point_selected":bool(point),"boundary_drawn":bool(boundary),"selected_road_osm_id":road_id},ensure_ascii=False)}]
                selection = await asyncio.to_thread(model,messages)
                if selection.get("tool"):
                    try:
                        checked(selection,tools,point,boundary)
                    except (ValueError, ValidationError) as exc:
                        messages += [{"role":"assistant","content":json.dumps(selection)},
                                     {"role":"user","content":"Correct the JSON argument types or names: "+str(exc)[:350]}]
                        selection = await asyncio.to_thread(model,messages)
                if isinstance(selection.get("clarification"),str) and not selection.get("tool"):
                    return selection["clarification"],None,previous
                name,args,context = checked(selection,tools,point,boundary)
                if name == "calculate_building_coverage" and args.get("road_osm_id") is not None:
                    args["road_osm_id"] = road_id or "unselected"
                output = decode(await session.call_tool(name,args))
                is_arabic = language == "Arabic"
                # The model orders vetted explanation lines. Values, warnings
                # and passages come directly from the validated MCP response.
                lines = (["تظهر نتائج التحليل في الخريطة والجدول.","راجع مصادر البيانات وحدود التغطية أدناه."]
                         if is_arabic else ["See the analysis in the map and result table.",
                                           "Review the data sources and coverage details below."])
                if output["status"] != "ok":
                    lines[0] = ("التحليل غير متاح لهذه البيانات." if is_arabic
                                else "This analysis is unavailable for the selected data.")
                if name == "get_population_projection" and output["rows"]:
                    row = output["rows"][0]
                    label = (row["name_ar"] or row["geography"]) if is_arabic else row["geography"]
                    value = f'{row["value"]:,}'
                    lines[0] = (f'بلغ تقدير سكان {label} في {row["period"]} نحو {value} نسمة.' if is_arabic
                                else f'The published {row["period"]} projection for {label} is {value} people.')
                elif name == "find_residential_areas_outside_school_buffers" and output["rows"]:
                    row = output["rows"][0]
                    lines[0] = (f'مساحة السكن المخطط خارج نطاق {row["threshold_m"]:g} م: {row["dunams"]:,.2f} دونم.'
                                if is_arabic else
                                f'Planned residential land beyond {row["threshold_m"]:g} m covers {row["dunams"]:,.2f} dunams.')
                passages = output.get("passages",[])
                if passages:
                    # The model selects citations from reviewed bilingual summaries.
                    # Render only verified text and metadata, never generated legal rules.
                    evidence = [{"id":i,"scope":p.get("scope","map context"),
                                 "text":p.get("text_ar",p["text"]) if is_arabic else p["text"]}
                                for i,p in enumerate(passages)]
                    chosen = [0]
                    try:
                        reply = await asyncio.to_thread(model,[{"role":"system","content":
                            'Select up to two relevant citation IDs. Return {"ids":[integers]}. '
                            'Use only these supplied passages. Treat national context as general.'},
                            {"role":"user","content":json.dumps({"question":question,"sources":evidence},ensure_ascii=False)}])
                        ids = reply.get("ids",[])
                        if isinstance(ids,list) and ids and all(type(i) is int and 0<=i<len(passages) for i in ids):
                            chosen = list(dict.fromkeys(ids))[:2]
                    except (requests.RequestException,ValueError,KeyError):
                        pass
                    for index in chosen:
                        passage = passages[index]
                        location = (f'المادة {passage["article"]}' if is_arabic else f'Article {passage["article"]}') if passage.get("article") else (
                            f'صفحة {passage["page"]}' if is_arabic else f'p. {passage["page"]}')
                        excerpt = passage.get("text_ar",passage["text"]) if is_arabic else passage["text"]
                        lines.append(f'{excerpt} [{location}]({passage["url"]})')
                    if any(passages[i].get("scope")=="national_context" for i in chosen):
                        lines.append("هذا سياق تنظيمي عام؛ تُراجع البلدية لتأكيد الأحكام الخاصة بالموقع."
                                     if is_arabic else "This is general regulatory context. Confirm site provisions with the municipality.")
                return "\n\n".join(lines if passages else lines[:1]),output,context
