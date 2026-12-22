"""Deterministic spatial, statistical and protocol verification."""
import asyncio
from types import SimpleNamespace
import json
import pytest
from shapely.geometry import Point, Polygon, box, mapping, LineString

import agent
import gis
import pcbs
import rag
import server

def test_transform_round_trip():
    assert gis.TO_MAP(*gis.TO_METRIC(35.2,31.9)) == pytest.approx((35.2,31.9))

def test_repair():
    invalid = Polygon([(35.2,31.9),(35.21,31.91),(35.21,31.9),(35.2,31.91)])
    assert not invalid.is_valid
    assert gis.project(mapping(invalid)).is_valid

def test_point_on_boundary():
    assert box(0,0,10,10).covers(Point(10,3))

def test_clip():
    assert gis.clips([(box(0,0,10,10),{})],box(5,5,20,20))[0][0].area == 25

def test_polygon_intersection():
    assert box(0,0,10,10).intersection(box(5,0,15,10)).area == 50

def test_dunams():
    assert gis.measures(1000,2000) == {"area_m2":1000,"dunams":1.0,"percent_of_study_area":50.0}

def test_area_union():
    assert gis.area([(box(0,0,10,10),{}),(box(5,0,15,10),{})]) == 150

def test_school_buffer_external_feature():
    site = box(0,0,100,100)
    remaining,buffers = gis.outside([(site,{})],[(Point(105,50),{})],50,site)
    assert 6000 < gis.area(remaining) < 10000
    assert buffers.area == pytest.approx(3.14159*50**2,rel=.002)
    more,_ = gis.outside([(site,{})],[(Point(105,50),{})],80,site)
    assert gis.area(more) < gis.area(remaining)

def test_empty_operations():
    assert gis.area([]) == 0 and gis.clips([],box(0,0,1,1)) == []

def test_dedup():
    polygon = (box(0,0,9,9),{"osm_id":"way/1","category":"school","name":"A"})
    point = (Point(2,2),{"osm_id":"node/1","category":"school","name":"A"})
    distinct = (Point(2,2),{"osm_id":"node/2","category":"school","name":"B"})
    assert list(gis.deduplicate([point,polygon,distinct,polygon])) == [polygon,distinct]

def test_distance():
    assert Point(5,5).distance(box(10,10,15,15)) == pytest.approx(50**.5)

def test_road_length():
    result = gis.clips([(LineString([(0,0),(15,0)]),{})],box(2,-1,7,1))
    assert result[0][0].length == 5

def test_pcbs_projection():
    assert pcbs.lookup("population_projection","301810",2026)[0]["value"] == 46528

def test_pcbs_join_is_exact():
    assert not pcbs.lookup("population_projection","Ramallah",2026)
    assert not pcbs.lookup("population_projection","301810",2030)

def test_growth():
    rows = pcbs.rank(2020,2026,["301810","301790"])
    assert [(r["code"],r["absolute_growth"]) for r in rows] == [("301790",6228),("301810",5282)]
    assert rows[1]["percentage_growth"] == pytest.approx(5282/41246*100)

def test_denominator():
    assert pcbs.ratio(5,0) is None
    assert pcbs.ratio(None,100) is None
    assert pcbs.ratio(5,100,1000) == 50

def test_rag_citation_metadata(tmp_path,monkeypatch):
    monkeypatch.setattr(rag,"DATA",tmp_path)
    record = {"municipality":"Ramallah","plan":"Fixture","page":3,"title":"Synthetic test document",
              "date":"2020","url":"https://example.org/test-fixture","text":"سَكن residential B","chunk_id":"demo-1"}
    (tmp_path/"planning_index.json").write_text(json.dumps([record]),encoding="utf-8")
    assert rag.search("سكن",plan="Fixture") == [record]
    assert rag.search("سكن",municipality="Other") == []
    assert rag.search("unmatched") == []

def test_argument_validation_and_context():
    schema = {"type":"object","properties":{"distance_m":{"type":"number","minimum":1},
              "boundary":{"type":"object"}},"required":["distance_m"]}
    tools = {"school":SimpleNamespace(inputSchema=schema)}
    _,args,previous = agent.checked({"tool":"school","args":{"distance_m":800}},tools,None,gis.PILOT)
    assert args["boundary"] == gis.PILOT and previous["args"] == {"distance_m":800}
    with pytest.raises(ValueError):
        agent.checked({"tool":"school","args":{"boundary":{},"distance_m":800}},tools,None,gis.PILOT)
    with pytest.raises(ValueError):
        agent.checked({"tool":"shell","args":{}},tools,None,None)

def test_mcp_discovery_and_structured_response():
    result = asyncio.run(agent.direct("list_layers",{}))
    assert result["analysis_crs"] == gis.CRS
    assert any(row["layer"]=="facilities" and row["available"] for row in result["rows"])

def test_gis_mcp():
    result = asyncio.run(agent.direct("count_facilities",{"types":["school"]}))
    assert result["rows"][0]["mapped_count"] == len(result["features"]) > 0
    assert result["sources"][0]["date"]

def test_pcbs_mcp():
    result = asyncio.run(agent.direct("get_population_projection",{"code":"301810","year":2026}))
    assert result["rows"][0]["value"] == 46528 and result["sources"][0]["url"].startswith("https:")

def test_missing_data_handle(monkeypatch):
    monkeypatch.setattr(server,"layer",lambda _: ([],{}))
    assert server.query_land_use()["status"] == "unavailable"
    assert server.calculate_building_coverage()["status"] == "unavailable"

def test_outside_pilot():
    with pytest.raises(ValueError,match="pilot"):
        server.study(mapping(box(10,10,11,11)))

def test_missing_map_selection():
    assert server.find_nearest_facility(["clinic"])["status"] == "unavailable"

@pytest.mark.parametrize("name",["facilities","roads"])
def test_snapshot_geometry(name):
    items,source = gis.layer(name)
    assert source["crs"] == "EPSG:4326"
    assert items
    assert all(g.is_valid and not g.is_empty for g,_ in items)
    assert len(items) == len({p["osm_id"] for _,p in items})

def test_real_planning_legend():
    result = server.search_planning_documents("PARKS OPEN SPACES")
    assert result["passages"][0]["page"] == 1
    assert result["passages"][0]["url"].startswith("https://ramallah-gis.ps/")
    assert result["warnings"]
    result = server.search_planning_documents("Residential B")
    assert result["status"] == "ok"
    assert {r["article"] for r in result["passages"]} >= {"40","41"}
    assert all(r.get("scope")=="national_context" for r in result["passages"])
    assert server.search_planning_documents("unmatched")["status"]=="unavailable"

def test_census_education_and_geography():
    assert pcbs.children_share("301810",2017)[0]["value"] == pytest.approx(7258/37138*100)
    assert pcbs.lookup("basic_stage_enrolment","","2024/2025")[0]["value"] == 78357
    ramallah = pcbs.apartment_share("301810",2017)[0]
    assert ramallah["value"] == pytest.approx(7280/8918*100) and ramallah["pdf_page"]=="120"
    assert pcbs.apartment_share("301790",2017)[0]["value"] == pytest.approx(8220/10102*100)
    assert pcbs.apartment_share("unknown",2017)==[]
    assert pcbs.apartment_share("",2017)[0]["value"] == pytest.approx(44591/70188*100)

def test_no_mapped_results():
    result = server.find_nearby_facilities(["school"],0.01,
                point={"type":"Point","coordinates":[35.168,31.925]})
    assert result["status"]=="ok" and not result["rows"]
    assert any("No mapped facilities" in text for text in result["warnings"])


def test_routing_respects_access_bridges_and_direction():
    from routing import graph_from_roads, shortest
    from shapely.geometry import LineString
    graph = graph_from_roads([
        (LineString([(0,0),(3,0),(6,0)]),{"highway":"footway","oneway:foot":"yes"}),
        (LineString([(3,0),(3,4)]),{"highway":"residential","access":"private"}),
        (LineString([(6,0),(6,6)]),{"highway":"footway","bridge":"yes"}),
    ])
    assert shortest(graph,(0,0,"0"),{(6,0,"0")})[0]==6
    assert shortest(graph,(6,0,"0"),{(0,0,"0")}) is None
    assert shortest(graph,(0,0,"0"),{(3,4,"0"),(6,6,"1")}) is None

def test_real_mcp_walking():
    response=asyncio.run(agent.direct("walking_route",{"point":{"type":"Point","coordinates":[35.204,31.906]}}))
    assert response["rows"][0]["network_distance_m"] == pytest.approx(252.29,abs=.05)
    assert response["features"][0]["geometry"]["type"]=="LineString"

def test_presentation_groups_and_labels():
    from presentation import presentation,tables
    payload=[{"threshold_m":800,"area_m2":42.0},
             {"geography":"Al Bireh","name_ar":"البيرة","absolute_growth":6228,"percentage_growth":12.8}]
    summary,rankings=tables(payload)
    assert summary[1][0]["threshold_m"]==800
    assert presentation(rankings[1],True)==[{"الترتيب":1,"التجمع / المنطقة":"البيرة","النمو (نسمة)":6228,"النمو (%)":12.8}]

def test_planned_road_does_not_substitute_existing_roads(monkeypatch):
    from shapely.geometry import box
    monkeypatch.setattr(server,"layer",lambda name: ([(box(0,0,5,5),{"SDE_LANDUSE_LANDUSE_DO":43})],{"url":"fixture"}) if name=="landuse" else ([],{}))
    assert server.planned_road_intersection(gis.PILOT)["status"]=="unavailable"

def test_verified_proposed_line_measures_length_only(monkeypatch):
    from shapely.geometry import LineString, shape
    minx,miny,maxx,maxy=shape(gis.PILOT).bounds
    line=gis.project({"type":"LineString","coordinates":[[minx,(miny+maxy)/2],[maxx,(miny+maxy)/2]]})
    monkeypatch.setattr(server,"layer",lambda name: ([(line,{"category":"planned_road"})],{"url":"fixture"}))
    result=server.planned_road_intersection(gis.PILOT)
    assert result["rows"][0]["length_km"]>0 and "area_m2" not in result["rows"][0]
