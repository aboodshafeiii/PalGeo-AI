"""Read-only MCP server | Abd Alkareem Shafie, Bushra Hourani, Sofyan Alawneh."""
from typing import Annotated, Literal
from pydantic import Field
from mcp.server.fastmcp import FastMCP
from shapely import union_all
from shapely.geometry import box

from gis import CRS, PILOT, PILOT_NAME, project, layer, clips, area, measures, feature, categories, deduplicate, outside
import pcbs
import rag
import routing

mcp = FastMCP("PalGeo AI")
Layer = Literal["landuse", "facilities", "roads", "buildings", "localities", "neighbourhoods", "parcels", "planned_roads"]
Distance = Annotated[float, Field(gt=0, le=5000)]
FACILITY = Literal["school", "hospital", "clinic", "pharmacy", "park", "playground"]

def answer(rows=(), items=(), sources=(), warnings=(), status="ok"):
    return {"status":status,"rows":list(rows),"features":[feature(g,p) for g,p in items if not g.is_empty],
            "sources":[s for s in sources if s],"warnings":list(warnings),"analysis_crs":CRS}

def unavailable(message):
    return answer(warnings=[message], status="unavailable")

def study(boundary):
    geom = project(boundary or PILOT)
    if not geom.geom_type.endswith("Polygon") or geom.is_empty or not project(PILOT).buffer(2).covers(geom):
        raise ValueError("Draw a polygon inside the Ramallah pilot analysis window.")
    return geom

def osm_coverage(source):
    south, west, north, east = source["coverage_bbox_s_w_n_e"]
    from shapely.geometry import mapping
    return project(mapping(box(west, south, east, north)))

def osm_warning():
    return "OSM records mapped features only. Facility distances are straight-line distances to mapped geometries."

@mcp.tool()
def list_layers() -> dict:
    """List spatial layers, snapshot metadata and availability."""
    from typing import get_args
    return answer([{"layer":name,"available":bool(layer(name)[1]), **layer(name)[1]}
                   for name in get_args(Layer)])

@mcp.tool()
def get_layer_metadata(name: Layer) -> dict:
    """Get the snapshot source, data date and record count."""
    items, source = layer(name)
    return answer([{"layer":name,"count":len(items),**source}], sources=[source]) if source else unavailable(f"Missing {name} snapshot.")

@mcp.tool()
def select_study_area(place: str = "Ramallah", boundary: dict | None = None) -> dict:
    """Select the Ramallah pilot analysis window or the user's drawn study polygon."""
    if place.casefold().strip() not in {"ramallah","رام الله","رامالله",PILOT_NAME.casefold()}:
        return unavailable("Please select the Ramallah pilot analysis window or draw a boundary inside it.")
    geometry = study(boundary)
    return answer(items=[(geometry, {"name":PILOT_NAME})],
                  warnings=["The pilot analysis window is not a municipal or statistical boundary."])

@mcp.tool()
def query_land_use(boundary: dict | None = None, point: dict | None = None,
                   category: list[str] | None = None, largest: int = 0) -> dict:
    """Find planning designations at the selected point, or clip and optionally rank polygons."""
    items, source = layer("landuse")
    if not source:
        return unavailable("Verified GeoMOLG master-plan snapshot unavailable.")
    if category:
        items = categories(items, category)
    if point:
        target = project(point)
        if target.geom_type != "Point":
            raise ValueError("Select one point.")
        matches = [(g,p) for g,p in items if g.covers(target)]
    else:
        matches = [(g,p) for g,p in clips(items, study(boundary)) if g.area > 0]
    if largest > 0:
        matches = sorted(matches,key=lambda item:item[0].area,reverse=True)[:min(largest, 100)]
    return answer([dict(p,area_m2=round(g.area,2)) for g,p in matches], matches,[source],
                  [] if matches else ["No planning polygons match the selection. Check coverage."])

@mcp.tool()
def calculate_land_use_areas(boundary: dict | None = None) -> dict:
    """Calculate designation areas and percentages of the entire drawn study polygon."""
    items, source = layer("landuse")
    if not source:
        return unavailable("Verified GeoMOLG master-plan snapshot unavailable.")
    target = study(boundary)
    mapped = [(g,p) for g,p in clips(items,target) if g.area > 0]
    labels = sorted({p.get("LAND_USE_TXT") or p.get("category","Unclassified") for _,p in mapped})
    rows = [{"designation":label,**measures(area([(g,p) for g,p in mapped
             if (p.get("LAND_USE_TXT") or p.get("category","Unclassified")) == label]),target.area)}
            for label in labels]
    covered = area(mapped)
    rows.append({"designation":"Outside plan coverage",**measures(max(0,target.area-covered),target.area)})
    warnings = ["Categories overlap and their percentages may sum above covered area."] if sum(r["area_m2"] for r in rows[:-1]) - covered > 1 else []
    return answer(rows,mapped,[source],warnings)

def facilities(types):
    items, source = layer("facilities")
    return list(deduplicate(categories(items,types))), source

def distance_search(types, point, boundary, distance=None, nearest=False):
    items, source = facilities(types)
    if not source:
        return unavailable("Dated OSM facility snapshot unavailable.")
    if not point and not boundary:
        return unavailable("Select a map point or draw the site boundary first.")
    target = project(point) if point else study(boundary)
    if point and (target.geom_type != "Point" or not project(PILOT).covers(target)):
        return unavailable("Select a point within the pilot analysis window.")
    ranked = sorted(((g.distance(target),g,p) for g,p in items),key=lambda item:item[0])
    ranked = ranked[:1] if nearest else [item for item in ranked if item[0] <= distance]
    warnings = [osm_warning()]
    radius = ranked[0][0] if nearest and ranked else distance
    if radius and not osm_coverage(source).covers(target.buffer(radius)):
        warnings.append("The search reaches beyond the snapshot bounds. Closer features may be missing.")
    if not ranked:
        warnings.append("No mapped facilities matched in the available snapshot.")
    rows = [dict(p,distance_m=round(d,2)) for d,g,p in ranked]
    return answer(rows,[(g,p) for (_,g,_),p in zip(ranked,rows)], [source], warnings)

@mcp.tool()
def find_nearby_facilities(types: list[FACILITY], distance_m: Distance, point: dict | None = None,
                           boundary: dict | None = None) -> dict:
    """Find mapped facilities within a straight-line threshold of a selected site."""
    return distance_search(types,point,boundary,distance_m)

@mcp.tool()
def find_nearest_facility(types: list[FACILITY], point: dict | None = None, boundary: dict | None = None) -> dict:
    """Find the nearest mapped facility by straight-line distance."""
    return distance_search(types,point,boundary,nearest=True)

@mcp.tool()
def count_facilities(types: list[FACILITY], boundary: dict | None = None) -> dict:
    """List and count distinct mapped facilities intersecting the study area."""
    items, source = facilities(types)
    if not source:
        return unavailable("Dated OSM facility snapshot unavailable.")
    target = study(boundary)
    selected = [(g,p) for g,p in items if g.intersects(target)]
    return answer([{"category":t,"mapped_count":sum(p["category"]==t for _,p in selected)}
                   for t in dict.fromkeys(types)],selected,[source],[osm_warning()])

@mcp.tool()
def calculate_buffer(geometry: dict, distance_m: Distance) -> dict:
    """Construct a straight-line metric buffer around a selected geometry."""
    target = project(geometry).buffer(distance_m,quad_segs=24)
    return answer([{"radius_m":distance_m,"area_m2":target.area}],[(target,{"category":"buffer"})])

@mcp.tool()
def intersect_polygons(first: dict, second: dict) -> dict:
    """Intersect two polygons and measure their overlap."""
    a,b = project(first),project(second)
    result = a.intersection(b)
    return answer([measures(result.area,a.area)],[(result,{"category":"intersection"})])

@mcp.tool()
def find_residential_areas_outside_school_buffers(distance_m: Distance, boundary: dict | None = None,
        rank_by_growth: bool = False, facility: Literal["school","clinic"] = "school") -> dict:
    """Screen planned residential zones beyond straight-line school or clinic buffers.
    Re-run on follow-up with the new distance, preserving the active boundary."""
    zones,z_source = layer("landuse")
    nearby,f_source = facilities([facility])
    if not z_source or not f_source:
        return unavailable("Verified master-plan land use and a dated facility snapshot are required for this screening.")
    target = study(boundary)
    if not osm_coverage(f_source).covers(target.buffer(distance_m)):
        return unavailable("The facility snapshot does not cover the full search margin.")
    residential = categories(zones,["residential"])
    if not residential:
        return unavailable("No verified residential classification is available.")
    result, buffers = outside(residential,nearby,distance_m,target)
    result = [(g,dict(p,category="outside_buffer")) for g,p in result if g.area > 0]
    warnings = [osm_warning(),"Preliminary screening requires municipal review."]
    localities,l_source = layer("localities")
    rankings = []
    if rank_by_growth and localities:
        affected = {p["pcbs_code"] for g,p in localities if p.get("crosswalk_verified") is True
                    and any(g.intersection(zone).area > 0 for zone,_ in result)}
        rankings = pcbs.rank(2020,2026,affected)
        for row in rankings:
            geometry = union_all([g for g,p in localities if p.get("pcbs_code")==row["code"]])
            row["uncovered_residential_m2"] = round(area(clips(result,geometry)),2)
        warnings.append("Growth totals refer to the published localities. Boundary vintage is unconfirmed.")
        if rankings:
            code = rankings[0]["code"]
            first = union_all([g for g,p in localities if p.get("pcbs_code") == code
                               and p.get("crosswalk_verified") is True])
            result_for_map = clips(result,first)
        else:
            result_for_map = result
    else:
        result_for_map = result
    if rank_by_growth and not rankings:
        warnings.append("Growth ranking and zoom need compatible, verified locality boundaries and PCBS codes.")
    output = answer([{"threshold_m":distance_m,**measures(area(result),target.area)},*rankings],
                    [*result_for_map,(buffers.intersection(target),{"category":"buffer"})] if not rankings else result_for_map,
                    [z_source,f_source,l_source,*({"name":"PCBS","url":r["source"],"date":r["published"]} for r in rankings)],warnings)
    output["passages"] = rag.search(f"{facility} public service building",plan=z_source.get("plan"),include_context=True)
    if output["passages"]:
        output["warnings"].append("Planning excerpts provide national context; no applicable site-specific siting provision was verified.")
    else:
        output["warnings"].append("No applicable planning passage was indexed.")
    if rankings:
        output["focus_bounds"] = feature(first,{})["geometry"]
    return output

@mcp.tool()
def calculate_building_coverage(boundary: dict | None = None, by_designation: bool = False,
                                road_osm_id: str | None = None, distance_m: Distance = 100) -> dict:
    """Calculate unioned building coverage, optionally per designation or beside a road."""
    items, source = layer("buildings")
    if not source:
        return unavailable("Dated OSM building snapshot unavailable.")
    target = study(boundary)
    if road_osm_id:
        roads,r_source = layer("roads")
        selected = [g for g,p in roads if p.get("osm_id") == road_osm_id]
        if not selected:
            return unavailable("Select an available mapped road ID.")
        corridor = union_all(selected).buffer(distance_m,quad_segs=24).intersection(target)
        buildings = [(g,p) for g,p in items if g.intersects(corridor)]
        return answer([{"mapped_buildings":len(buildings),"threshold_m":distance_m}],buildings,[source,r_source])
    building_parts = clips(items,target)
    footprint = union_all([g for g,_ in building_parts])
    if not by_designation:
        return answer([measures(footprint.area,target.area)],[(footprint,{"category":"building"})],[source])
    zones,z_source = layer("landuse")
    if not z_source:
        return unavailable("Verified GeoMOLG master-plan snapshot unavailable.")
    mapped = [(g.intersection(footprint),p) for g,p in clips(zones,target)]
    labels = sorted({p.get("LAND_USE_TXT") or p.get("category","Unclassified") for _,p in mapped})
    return answer([{"designation":key,**measures(area([(g,p) for g,p in mapped
                   if (p.get("LAND_USE_TXT") or p.get("category","Unclassified")) == key]),target.area)}
                   for key in labels],mapped,[source,z_source])

@mcp.tool()
def calculate_road_lengths(boundary: dict | None = None) -> dict:
    """Clip mapped roads and total their lengths by OSM highway category."""
    items, source = layer("roads")
    if not source:
        return unavailable("Dated OSM road snapshot unavailable.")
    mapped = [(g,p) for g,p in clips(items,study(boundary)) if g.length > 0]
    totals = {}
    for g,p in mapped:
        key = p.get("category","unknown")
        totals[key] = totals.get(key,0) + g.length
    return answer([{"category":key,"length_km":round(value/1000,4)}
                   for key,value in sorted(totals.items())],mapped,[source])

@mcp.tool()
def get_population_projection(code: str, year: int) -> dict:
    """Look up a PCBS projection. Ramallah is 301810 and Al Bireh is 301790."""
    return get_pcbs_indicator("population_projection",code,str(year))

@mcp.tool()
def get_pcbs_indicator(indicator: str, code: str, period: str) -> dict:
    """Retrieve an indicator by exact official code and reference period."""
    ratios = {"children_5_14_share":pcbs.children_share,"occupied_apartment_share":pcbs.apartment_share}
    rows = ratios[indicator](code,period) if indicator in ratios else pcbs.lookup(indicator,code,period)
    if not rows:
        return unavailable("No verified PCBS data for this indicator, code and period.")
    return answer(rows,sources=[{"name":"PCBS","url":r["source"],"date":r["published"]} for r in rows])

@mcp.tool()
def compare_population_growth(start_year: int = 2020, end_year: int = 2026,
                              codes: list[str] | None = None) -> dict:
    """Rank published localities by absolute projected growth and also report percentage growth."""
    if start_year >= end_year:
        return unavailable("The end year must be later than the start year.")
    rows = pcbs.rank(start_year,end_year,codes or ["301810","301790"])
    if not rows:
        return unavailable("No matching projection periods.")
    boundaries,source = layer("localities")
    by_code = {row["code"]:row for row in rows}
    mapped = [(g,dict(p,absolute_growth=by_code[p["pcbs_code"]]["absolute_growth"]))
              for g,p in boundaries if p.get("crosswalk_verified") is True and p.get("pcbs_code") in by_code]
    warning = ("Boundary vintage is unconfirmed. Totals apply to the published localities." if mapped else
               "Published locality totals. Compatible mapped boundaries are unavailable.")
    return answer(rows,mapped,sources=[source,*({"name":"PCBS","url":r["source"],"date":r["published"]} for r in rows)],
                  warnings=[warning])

@mcp.tool()
def education_and_schools(boundary: dict | None = None) -> dict:
    """Show PCBS governorate basic-stage enrolment and separate pilot school locations."""
    enrolment = get_pcbs_indicator("basic_stage_enrolment","","2024/2025")
    schools = count_facilities(["school"],boundary)
    return dict(enrolment,features=schools["features"],sources=enrolment["sources"]+schools["sources"],
                warnings=["The enrolment figure describes the entire governorate. Map points describe the pilot OSM snapshot."]+schools["warnings"])

@mcp.tool()
def aggregate_by_locality(indicator: Literal["schools_per_1000","green_space_per_resident"],
                          year: int = 2026) -> dict:
    """Use verified PCBS boundary crosswalks to compute locality-specific spatial rates."""
    if indicator == "green_space_per_resident":
        return compare_green_space(year)
    boundaries, bsource = layer("localities")
    items, source = facilities(["school"]) if indicator == "schools_per_1000" else layer("landuse")
    if not bsource or not source:
        return unavailable("A verified locality crosswalk and the relevant feature layer are required.")
    rows = []
    for geometry, props in boundaries:
        if props.get("crosswalk_verified") is not True:
            continue
        if indicator == "schools_per_1000" and not osm_coverage(source).covers(geometry):
            continue
        counts = pcbs.lookup("population_projection",props.get("pcbs_code"),year)
        if not counts:
            continue
        numerator = sum(geometry.covers(g.representative_point()) for g,_ in items) if indicator == "schools_per_1000" else area(clips(categories(items,["green_space"]), geometry))
        value = pcbs.ratio(numerator,counts[0]["value"],1000 if indicator == "schools_per_1000" else 1)
        rows.append(dict(counts[0],indicator=indicator,population=counts[0]["value"],numerator=numerator,
                         value=value,unit="schools per 1,000 persons" if indicator == "schools_per_1000" else "m² per person"))
    if not rows:
        return unavailable("No verified locality is fully covered by the layer for this indicator.")
    return answer(sorted(rows,key=lambda r:r["value"] if r["value"] is not None else float("inf")),
                  sources=[bsource,source],warnings=["Published population applies to whole localities."])

@mcp.tool()
def compare_housing() -> dict:
    """Compare occupied housing, mapped building footprints and planned residential coverage across the pilot localities."""
    boundaries,boundary_source = layer("localities")
    zones,plan_source = layer("landuse")
    buildings,building_source = layer("buildings")
    if not all((boundaries,zones,buildings)):
        return unavailable("Official locality boundaries, land use and mapped building footprints are required.")
    plan_mask = union_all([g for g,_ in zones])
    footprint_mask = osm_coverage(building_source)
    rows, mapped = [],[]
    for locality,props in boundaries:
        code = props.get("pcbs_code")
        if not props.get("crosswalk_verified"):
            continue
        census = pcbs.apartment_share(code,2017)
        if not census:
            continue
        residential = clips(categories(zones,["residential"]),locality)
        footprints = clips(buildings,locality.intersection(footprint_mask))
        rows.append(dict(census[0],residential_m2=round(area(residential),2),
                         footprint_m2=round(area(footprints),2),
                         plan_coverage_pct=round(100*locality.intersection(plan_mask).area/locality.area,2),
                         footprint_coverage_pct=round(100*locality.intersection(footprint_mask).area/locality.area,2)))
        mapped.extend(residential)
        roofprint=union_all([g for g,_ in footprints])
        if not roofprint.is_empty:
            mapped.append((roofprint,{"category":"building","locality":code}))
    out = answer(rows,mapped,[boundary_source,plan_source,building_source,
        *({"name":"PCBS ? Census Table 20","url":r["source"],"date":r["published"]} for r in rows)],
        ["Census counts apply to whole localities. Spatial measures describe only mapped coverage."])
    out["passages"] = rag.search("residential commercial housing local planning",include_context=True)
    return out

@mcp.tool()
def compare_green_space(year: int = 2026) -> dict:
    """Compare published localities' mapped planned green areas and their overlap with mapped OSM parks."""
    boundaries,boundary_source=layer("localities")
    zones,plan_source=layer("landuse")
    parks,park_source=facilities(["park"])
    if not boundaries or not zones or not park_source:
        return unavailable("Official locality boundaries, land use and OSM parks are required.")
    coverage = union_all([g for g,_ in zones])
    park_polygons = union_all([g for g,_ in parks if g.geom_type.endswith("Polygon")])
    greens = categories(zones,["green_space"])
    rows,mapped = [],[]
    for geom,props in boundaries:
        if not props.get("crosswalk_verified"):
            continue
        records = pcbs.lookup("population_projection",props.get("pcbs_code"),year)
        if not records:
            continue
        covered = geom.intersection(coverage).area/geom.area
        items = clips(greens,geom)
        green = union_all([g for g,_ in items])
        overlap = green.intersection(park_polygons)
        person = records[0]["value"]
        rows.append(dict(records[0],planned_green_m2=round(green.area,2),
                          park_overlap_m2=round(overlap.area,2),plan_coverage_pct=round(covered*100,3),
                          green_m2_per_resident=round(green.area/person,4) if person and covered>=.999 else None))
        mapped.extend(items)
        if not overlap.is_empty:
            mapped.append((overlap,{"category":"park_overlap"}))
    rows.sort(key=lambda row:(row["green_m2_per_resident"] is None,row["green_m2_per_resident"] or 0))
    out=answer(rows,mapped,[boundary_source,plan_source,park_source,
        *({"name":"PCBS","url":row["source"],"date":row["published"]} for row in rows)],
        ["Per-resident rates are withheld when the plan covers less than 99.9% of the published locality. Park overlap uses mapped polygon geometry only."])
    out["passages"]=rag.search("parks open spaces")
    return out

@mcp.tool()
def walking_route(point: dict | None = None, types: list[FACILITY] | None = None) -> dict:
    """Route to a school or health facility using the pedestrian network. Requires a selected map point."""
    if not point:
        return unavailable("Select a starting point for walking directions.")
    origin = project(point)
    if origin.geom_type != "Point" or not project(PILOT).covers(origin):
        return unavailable("Select a point within the pilot analysis window.")
    destinations,facility_source = facilities(types or ["school"])
    route = routing.walk(origin,destinations)
    if not route:
        return unavailable("No connected walking route was found within the mapped network and snap limit.")
    road_source = layer("roads")[1]
    geometry, row = route
    return answer([row],[(geometry,row)],[road_source,facility_source],[
        "Network distance follows mapped links. Snap gaps are reported separately; access and entrances require field checking."])

@mcp.tool()
def parcel_lookup(locality: str, block: str, parcel: str) -> dict:
    """Check availability of an authoritative parcel by locality, block and parcel number."""
    return unavailable("Official parcel geometry for the requested locality, block and parcel is not verified for the pilot.")

@mcp.tool()
def planned_road_intersection(boundary: dict | None = None) -> dict:
    """Find overlap with expressly proposed official road polygons or verified planned road centrelines."""
    if not boundary:
        return unavailable("Draw the site boundary for planned road intersection.")
    roads,source = layer("planned_roads")
    if not source:
        landuse,source = layer("landuse")
        # Code 1 is expressly proposed in the official schema. Existing-road
        # and broad road codes do not establish planned status.
        roads = [(g,p) for g,p in landuse if p.get("SDE_LANDUSE_LANDUSE_DO")==1]
    if not roads:
        return unavailable("No verified proposed road corridor or centreline is available in the pilot snapshot.")
    target = study(boundary)
    mapped = [(g,p) for g,p in clips(roads,target) if not g.is_empty]
    lines=[g for g,_ in mapped if g.geom_type.endswith("LineString")]
    polys=[(g,p) for g,p in mapped if g.geom_type.endswith("Polygon")]
    row = {"length_km":round(union_all(lines).length/1000,4)}
    if any(g.geom_type.endswith("Polygon") for g,_ in roads):
        row.update(measures(area(polys),target.area))
    return answer([row],mapped,[source],["The official layer is mapped linework. Corridor widths and legal status are unconfirmed."])

@mcp.tool()
def search_planning_documents(query: str, municipality: str = "Ramallah", plan: str | None = None,
                              point: dict | None = None, boundary: dict | None = None) -> dict:
    """Retrieve planning passages. For a selected site, obtain its official designation first."""
    selection = query_land_use(point=point,boundary=boundary) if point or boundary else None
    designations = sorted({r["LAND_USE_TXT"] for r in (selection or {}).get("rows",[]) if r.get("LAND_USE_TXT")})
    # Broad drawn areas may contain many designations. Ask for a point before
    # inferring which provision the user has in mind.
    if len(designations)>3:
        return unavailable("Several designations intersect the selection. Select a point or name a designation.")
    if selection and designations:
        source_plan = next((source.get("plan") for source in selection["sources"] if source.get("plan")),None)
        plan = plan or source_plan
    passages = rag.search(" ".join([query,*designations]),municipality,plan,include_context=True)
    if not passages and not designations:
        return unavailable("No verified planning passage matched the municipality and designation.")
    warnings = list(dict.fromkeys(p["limitations"] for p in passages if p.get("limitations")))
    if selection:
        warnings.append("The site's designation is a map classification. Its legally applicable plan version and provisions have not been confirmed.")
        if not designations:
            warnings.extend(selection["warnings"])
    sources = (selection or {}).get("sources",[])+[
        {"name":p["title"],"url":p["url"],"date":p["date"]} for p in passages]
    out = answer(rows=[{"designation":d} for d in designations],sources=sources,warnings=warnings)
    out["passages"] = passages
    if selection:
        out["features"] = selection["features"]
    return out

@mcp.tool()
def get_feature_geometries(name: Layer, boundary: dict | None = None, limit: int = 200) -> dict:
    """Return up to 200 clipped geographic features, with provenance."""
    items, source = layer(name)
    if not source:
        return unavailable(f"Missing {name} snapshot.")
    return answer(items=clips(items,study(boundary))[:max(1,min(200,limit))],sources=[source])

if __name__ == "__main__":
    mcp.run(transport="stdio")




