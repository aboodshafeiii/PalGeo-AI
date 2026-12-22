# Requirements traceability

An-Najah National University · Spatial Data Analysis  
Abd Alkareem Shafie · Bushra Hourani · Sofyan Alawneh

Verification terms refer to evidence in the submission. **Local** means the analysis used the separately retrieved official planning layer. **Blocked** indicates a required data or implementation dependency is outstanding.

| Professor requirement | Status required | Implementation | Verification | Data dependency and limitation |
|---|---|---|---|---|
| Q1 point designation | Mandatory | server.py · query_land_use | Arabic A01, local | GeoMOLG, polygon coverage |
| Q2 residential and commercial in drawn site | Mandatory | server.py · query_land_use | A02, local | GeoMOLG coded major categories |
| Q3 area, percentage, uncovered area | Mandatory | server.py · calculate_land_use_areas | A03, local | Pilot denominator, possible overlap |
| Q4 site spans multiple designations | Mandatory | server.py · calculate_land_use_areas | A04, local | GeoMOLG |
| Q5 largest green-space polygons | Conditional | server.py · query_land_use | A05, local | Official parks and open spaces code |
| Q6 parcel by locality, block and parcel ID | Conditional | Unavailable | A06 blocked | Verified parcel/block data |
| Q7 planned-road intersection | Conditional | server.py and import_planned_roads.py | A07, QGIS length comparison | Public official proposed-road linework. Width and legal status unconfirmed |
| Q8 nearby schools | Mandatory | server.py · find_nearby_facilities | A08 | OSM geometry and coverage |
| Q9 nearest health facility | Mandatory | server.py · find_nearest_facility | A09 | OSM, straight-line distance |
| Q10 parks and playgrounds | Mandatory | server.py · count_facilities | A10 and browser | OSM snapshot |
| Q11 road lengths by category | Mandatory | server.py · calculate_road_lengths | A11 and metric clip reference | OSM mapped road classes |
| Q12 building coverage | Mandatory | server.py · calculate_building_coverage | A12 and overlap fixture | Dated footprint availability |
| Q13 shortest walking route | Conditional | routing.py, server.py | A13 and walking graph regressions | OSM connected vertices; access and entrances require field checking |
| Q14 buildings along selected road | Mandatory | server.py · calculate_building_coverage | A14 | OSM footprints and selected way ID |
| Q15 residential beyond school buffers | Mandatory | gis.py · outside, server.py | A15 and live Ollama; QGIS fixture | Municipal layer local acquisition |
| Q16 footprint area by category | Mandatory | server.py · calculate_building_coverage | A17 | OSM footprints and GeoMOLG |
| Q17 rank neighbourhoods by uncovered housing | Conditional | Unavailable | Blocked | Compatible neighbourhood boundaries |
| Q18 interpret Residential B | Mandatory | rag.py and search_planning_documents | A18 retrieves national Articles 40 and 41 | Local authoritative applicability unconfirmed |
| Q19 site designation rules | Mandatory | search_planning_documents intersects selected site and retrieves context | A19 remains blocked for binding local rules | Verified local plan version and site-specific provisions |
| Q20 neighbourhood summary, zoom and details | Conditional | Map fitting in app.py | Blocked | Verified neighbourhood layer |
| Q21 2026 locality projection | Mandatory | pcbs.py, server.py | A21, live model, MCP unit integration | PCBS 701 |
| Q22 growth 2020–2026 and map | Mandatory | pcbs.py · rank | A22 and local mapped join | Verified locality shapes |
| Q23 share age 5–14 | Mandatory | pcbs.py · children_share | A23 and published age table | Matching 2017 age rows and totals |
| Q24 occupied apartment share | Mandatory | pcbs.py · apartment_share | A24 and locality tests | PCBS 2017 table 20, PDF pages 119–120 for Al Bireh and Ramallah |
| Q25 mapped schools per 1,000 inhabitants | Mandatory | server.py · aggregate_by_locality | A25, local | UNDP crosswalk and complete OSM snapshot extent |
| Q26 education indicator and pilot school map | Mandatory | server.py · education_and_schools | A26 | PCBS governorate figure and OSM pilot schools shown separately |
| Integrated 1 school siting | Mandatory where sources exist | server.py · find_residential_areas_outside_school_buffers | Local A15, live 500/800 m | PCBS rank and focus verified locally; RAG siting provisions outstanding |
| Integrated 2 pedestrian access | Conditional | Age shares and pedestrian routing | Partial | Full residential walking catchment and official connections unavailable |
| Integrated 3 clinic access | Conditional | Same buffer screening with clinic input | Spatial logic available, end-to-end pending | Verified locality crosswalk and plan health provisions |
| Integrated 4 green space | Conditional | compare_green_space | Mapped park overlap and measured plan coverage | Full-locality per-resident rate withheld where plan coverage is incomplete |
| Integrated 5 housing comparison | Conditional | compare_housing | Side-by-side PCBS counts and covered-area spatial measures | Published housing totals relate to entire localities; mapped areas depend on actual coverage |
| Integrated 6 candidate sites | Conditional | Point designation and distance primitives | Blocked as integrated workflow | Multi-site UI, compatible population context and applicable criteria |
| Read-only MCP protocol, discovery and metadata | Mandatory | server.py, agent.py | MCP tests and browser direct calls | Official Python SDK, local Windows stdio |
| LLM validated choices and follow-up | Mandatory | agent.py | Live Ollama checks in evidence/llm.json | Model installation and bounded schema |
| RAG index, metadata and grounding | Mandatory | rag.py, import_planning.py | Real national regulation and local legend retrieval; site provisions unresolved | Applicable plan PDF and reuse review |
| Study geometry and Arabic interface | Mandatory | app.py | Chrome English and Arabic evidence | Laptop browser |
| Source catalogue and PCBS import | Mandatory | prepare_data.py, data/sources.json, data/crosswalk.csv | Snapshot tests and PCBS checks | Two locality codes verified, vintage unconfirmed |
| Arabic acceptance and edge cases | Mandatory | acceptance.py, test_palgeo.py | 26 replays plus separate model tests | Acceptance CSV holds per-case results |
| QGIS reference comparison | Mandatory | qgis_check.py, verify_analysis.py | See evidence/qgis.json for all reference comparisons | EPSG:32636, synthetic fixtures and real inputs |
| Windows setup, report, single archive | Mandatory | setup.bat, run.bat, report/, evidence/portability.json | Archive and extracted browser evidence | Fresh environment needs Python and package access |

