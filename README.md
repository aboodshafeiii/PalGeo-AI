# PalGeo AI

**An-Najah National University** · **Spatial Data Analysis — Final Project**

PalGeo AI is a bilingual planning assistant for a pilot area in Ramallah, Palestine. Ask a question in Arabic or English, select a location on the map, or run an analysis directly. The dashboard shows the result alongside its sources and coverage limits.

**[Watch the dashboard demo on Google Drive](https://drive.google.com/file/d/1BKK2Yn-eNUdXm43yVWe3tnpuiaZT9wJr/view?usp=sharing)** · [Final report (PDF)](report/PalGeo_AI_Final_Report.pdf) · [Report (Word)](report/PalGeo_AI_Final_Report.docx) · [Presentation (PowerPoint)](docs/PalGeo_AI_Presentation.pptx)

## Quick start on Windows

1. Open [PalGeo-AI on GitHub](https://github.com/aboodshafeiii/PalGeo-AI), select **Code → Download ZIP**, and save the file.
2. Right-click the ZIP, choose **Extract All**, and extract it into a writable folder such as `Documents\PalGeo`. Open the extracted folder containing `README.md` and `run.bat`.
3. Double-click **`run.bat`**. Keep the console open. If prompted, approve the Python and Ollama installations. The first launch can take several minutes.
4. For the school screening demo, answer **Y** when asked to retrieve official layers for local educational use. The launcher downloads and validates them. Declining leaves analyses that depend on those layers unavailable.
5. Wait for **PalGeo AI** to open in your browser. If it does not open automatically, copy the full `http://127.0.0.1:…` address printed in the console. The port can change on each launch.

**Try a first result without chat.** Expand **Direct analysis tools**, choose **Ramallah projection 2026**, and click **Run analysis**. The published projection is **46,528 people**. For a map result, choose **Mapped schools, parks and playgrounds**.

Close the launcher when finished. Double-click `run.bat` again to return. No Git commands are needed.

### System requirements and setup

- Use 64-bit Windows, a modern web browser, and 64-bit Python 3.13 or 3.12. Python 3.13 is the version used for the project’s Windows validation.
- Connect to the internet for the initial package installation, local model download (about **2 GB**), and official data retrieval. Allow extra disk space for Python, Ollama, dependencies and data.
- The launcher looks for an existing Python installation. When Windows Package Manager is available it can offer to install missing software. Alternatively, install [Python for Windows](https://www.python.org/downloads/windows/) and [Ollama for Windows](https://ollama.com/download/windows), then reopen `run.bat`.
- Setup creates `.venv`, checks the versions in [the Windows lock file](requirements-windows.lock.txt), prepares data, starts or reuses Ollama, pulls `qwen2.5:3b` if needed and checks inference. It verifies MCP tool discovery before serving the dashboard on this computer.
- Normal use requires no paid API key, Git, Docker or QGIS. Leave [`.env.example`](.env.example) unchanged for local use. An optional OpenAI-compatible endpoint can be configured in an untracked `.env`. A remote provider receives submitted questions and analysis context.

**If setup is interrupted**, reopen `run.bat` to retry missing downloads. Use `retry_setup.bat` to revisit an earlier refusal of official data or repeat the model check. In the sidebar, open **Data and service status** and select **Check MCP and LLM**. If Ollama is unavailable, direct tools still work with the available data. MCP must start for the launcher to proceed.

## The planning problem

Which planned residential areas are more than a given distance from a mapped school? Answering this requires a land-use plan, school geometries and a consistent way to measure distance. Understanding the result also requires knowing which population figures and planning documents apply to the area.

PalGeo AI combines these sources in one workflow. It clips planned residential land to the study area, merges buffers around mapped schools and measures the land left outside them. A follow-up can change the distance. Published population and housing figures retain their original geographic scope.

## Try the demonstrated questions

Select **العربية** for the Arabic interface. Ask questions 1 and 2 in the **same chat**, with the official land-use layer available. Question 2 is a contextual follow-up that repeats the school analysis at 800 metres.

1. اعرض المناطق السكنية المخططة التي تبعد أكثر من 500 متر عن المدارس.
2. غير المسافة إلى 800 متر.
3. What is the projected population of Ramallah in 2026?
4. What percentage of occupied housing units in Ramallah were apartments according to the 2017 PCBS census?

With the project’s original pilot data and no drawn boundary, the area beyond school buffers fell from **1,711.72 dunams** at 500 m to **963.40 dunams** at 800 m. Newly downloaded plan geometry may differ. For question 4, the 2017 census lists 7,280 apartments among 8,918 occupied housing units in Ramallah, or **81.63%**.

![Arabic dashboard showing the Ramallah map, school buffers and planning assistant at 500 metres](evidence/school_screening.png)

[View the 800 m follow-up](evidence/school_followup.png) · [View English facility counts](evidence/english.png)

## Dashboard features

| Task | How to use it |
| --- | --- |
| Choose a study area | Click a point, draw a polygon or use the default Ramallah pilot window. Clear the selection to return to the pilot. |
| Explore facilities | Count mapped schools, parks and playgrounds, find nearby schools or locate the nearest clinic or hospital. |
| Analyse land and roads | Inspect land use, calculate areas, measure road lengths, check building coverage or intersect a drawn boundary with proposed road lines. |
| Compare accessibility | Adjust the straight-line threshold for residential screening. For a separate network calculation, select a point and use **Walk to a school**. |
| Explore statistics | Compare 2020–2026 population growth, inspect housing indicators or view governorate enrolment alongside a separate map of schools. |
| Export results | Download **CSV** for each available table, **GeoJSON** for mapped features and **Analysis summary** for JSON containing rows, sources, warnings and analysis CRS. |

The **Direct analysis tools** menu runs 17 predefined operations without a language model. For example, choose **Residential school screening**, change **Straight-line threshold (m)** and click **Run analysis**. For **Buildings near selected road**, mark a point within 30 m of a mapped road and select **Use nearest road to the marked point**.

## System architecture

```mermaid
flowchart TD
    UI["Streamlit dashboard · Arabic / English"]
    UI -->|Question and prior context| Agent["Python agent"]
    Agent <-->|Tool selection| Model["Ollama · Qwen 2.5 3B"]
    Agent -->|Validated arguments| MCP["Read-only MCP server · stdio"]
    UI -->|Direct analysis| MCP
    MCP --> GIS["GIS and walking routes"]
    MCP --> Stats["PCBS tables"]
    MCP --> RAG["Planning document retrieval"]
    GIS --> Result["Features, tables, sources and warnings"]
    Stats --> Result
    RAG --> Result
    Result --> UI
```

### Technology and methods

- **Interface** — Streamlit, Folium, streamlit-folium, pandas and Plotly render the bilingual map, tables and charts.
- **Local AI** — [`agent.py`](agent.py) uses Qwen 2.5 3B through Ollama at `127.0.0.1:11434`. It validates tool arguments against discovered JSON schemas. The dashboard supplies map coordinates. The tools calculate the figures and the agent formats replies from their results.
- **GIS** — [`gis.py`](gis.py) uses Shapely and pyproj. GeoJSON uses WGS84 (EPSG:4326). Metric calculations use WGS84 / UTM zone 36N (EPSG:32636). Overlapping footprints are merged before area measurement. One dunam equals 1,000 m². [`routing.py`](routing.py) builds a pedestrian graph from mapped road vertices and access tags.
- **Statistics** — [`pcbs.py`](pcbs.py) matches published codes, indicators and periods. Census counts, administrative statistics and projections are reported separately.
- **Regulatory retrieval (RAG)** — [`rag.py`](rag.py) normalizes Arabic text, expands selected bilingual terms and ranks passages by keyword matches and scope. The index contains reviewed map-legend notes and national regulatory summaries with page or article references. The launcher rebuilds it from [the reviewed source entries](data/planning_legend.json). [`import_planning.py`](import_planning.py) also supports indexing reviewed text PDFs with metadata via pypdf.

### Model Context Protocol tools

[`server.py`](server.py) exposes 25 read-only tools through the Python MCP SDK. The client discovers them over local standard input and output.

| Responsibility | Tools |
| --- | --- |
| Discover layers and study geometry | `list_layers`, `get_layer_metadata`, `select_study_area`, `get_feature_geometries` |
| Inspect planning designations and geometry | `query_land_use`, `calculate_land_use_areas`, `calculate_buffer`, `intersect_polygons` |
| Find and count facilities | `find_nearby_facilities`, `find_nearest_facility`, `count_facilities` |
| Screen residential land and routes | `find_residential_areas_outside_school_buffers`, `walking_route` |
| Measure buildings and roads | `calculate_building_coverage`, `calculate_road_lengths`, `planned_road_intersection` |
| Retrieve population, census and education figures | `get_population_projection`, `get_pcbs_indicator`, `compare_population_growth`, `education_and_schools` |
| Compare localities where coverage permits | `aggregate_by_locality`, `compare_housing`, `compare_green_space` |
| Retrieve cited planning context | `search_planning_documents` |
| Report unavailable parcel coverage | `parcel_lookup` |

## Data sources and attribution

| Included data | Source and scope |
| --- | --- |
| Facilities, roads and buildings | © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL 1.0. Pilot extracts from 10 December 2026 include 684 facilities, 6,720 road features and 10,661 building footprints. Extracts extend beyond the analysis window. The submission omits phone, fax and email tags. |
| Population, housing and education | Palestinian Central Bureau of Statistics (PCBS). [Table 701](https://microdata.pcbs.gov.ps/statisticsIndicatorsTables.aspx?lang=en&table_id=701), [2017 census tables 2 and 20](https://www.pcbs.gov.ps/Downloads/book2415.pdf) and additional published tables identified in [pcbs.csv](data/pcbs.csv). See [PCBS terms of use](https://www.pcbs.gov.ps/en/reference/terms-of-use/). The project team is responsible for derived analyses. |
| Planning text and geographic matching | Reviewed summaries of the Ramallah structural-map legend, Decision 6/2011 and Decision 15/2020. The [crosswalk](data/crosswalk.csv) records code matches for Ramallah and Al Bireh. |

### Official layers retrieved on your computer

Redistribution permission for the three geometry snapshots below remains unconfirmed. For local educational analysis, connect to the internet, run `run.bat` and accept the data prompt. The launcher executes the corresponding importers for missing files and saves their validated output under `data/`. No manual file conversion is needed.

| Service | Importer and expected output | Used for |
| --- | --- | --- |
| [GeoMOLG land use](https://service.ramallah-gis.ps/arcgis/rest/services/GEOMOLG/LANDUSE/MapServer/0) | `import_planning.py` → `landuse.geojson` | Zoning, planned residential screening and land-use areas |
| [UNDP GeoSmart localities](https://geosmarthosting.undp.org/arcgis/rest/services/Hosted/Administative_boundaries/FeatureServer/0) | `import_localities.py` → `localities.geojson` and `crosswalk.csv` | Locality overlays and rates |
| [Ramallah proposed roads](https://service.ramallah-gis.ps/arcgis/rest/services/Basemap/Proposed_roads/MapServer/0) | `import_planned_roads.py` → `planned_roads.geojson` | Proposed-road intersection length |

If a service fails, check the launcher message and reopen `run.bat` when the service is available. For an unattended launch after reviewing the terms, `run.bat --headless --accept-official` grants the same data consent and prints the local URL. It skips interactive installer prompts. See [data and verification](docs/DATA_AND_VERIFICATION.md) and [Windows deployment](docs/WINDOWS_DEPLOYMENT.md).

## Repository guide

```text
PalGeo-AI/
├── run.bat, setup.bat, retry_setup.bat       Windows entry points
├── launch.py, deployment.py, setup_environment.py
├── requirements.txt, requirements-windows.lock.txt
├── .streamlit/config.toml, .env.example      Theme and optional endpoint template
├── app.py, presentation.py                   Dashboard and bilingual labels
├── agent.py, tool_vocabulary.py, server.py   Model and MCP integration
├── gis.py, routing.py, pcbs.py, rag.py       Analysis and retrieval
├── prepare_data.py, fetch_osm_buildings.py   Snapshot preparation
├── import_*.py, prepare_official.bat         Official data utilities
├── data/                                     Reviewed inputs and provenance
├── docs/                                     Presentation and technical notes
├── report/                                   Final report in PDF and Word
├── evidence/                                 Original screenshots and verification records
├── run_tests.bat, test_*.py                  Automated tests
└── acceptance.py, verify_*.py, qgis_check.py  Additional checks
```

## Testing and reproducibility

[Submission verification](docs/SUBMISSION_CHECKS.md) details the Windows test conditions and results. The direct replay passed 24 of 26 cases, with two blocked. The fresh live Qwen run passed 17 of 29 cases, with ten failures and two blocked.

After setup, double-click `run_tests.bat` or run the following commands in **Command Prompt** from the extracted project folder. Use a separate copy for the optional checks because they write results to `evidence/`.

```bat
run_tests.bat
.venv\Scripts\python.exe acceptance.py
.venv\Scripts\python.exe verify_analysis.py --llm
.venv\Scripts\python.exe verify_llm_acceptance.py
.venv\Scripts\python.exe verify_browser.py --exports-only
```

- **Automated suite** covers geometry, published PCBS figures, routing, retrieval, deployment and real MCP calls.
- **Direct replay** runs 26 Arabic cases with predefined arguments. Inspect [acceptance.csv](evidence/acceptance.csv) for each outcome. Full spatial coverage requires the official layers.
- **Live model checks** require a running Ollama service with the model installed. Review [the focused checks](evidence/llm.json) and [the broader evaluation](evidence/llm_acceptance.json) separately. A completed script can still record failed or blocked cases.
- **Browser checks** use Playwright and installed Google Chrome. The export check downloads and parses CSV and GeoJSON. Running `verify_browser.py` without flags also exercises Arabic chat when land use is available.
- **Optional QGIS comparison** uses [these instructions](docs/DATA_AND_VERIFICATION.md#verification-evidence). The original [QGIS results](evidence/qgis.json) identify the inputs and tolerances.

## Offline use and known limitations

- After setup, the local model and analysis tools can use installed packages and cached data without a remote model provider. Turn off **Online base map** to avoid tile requests. Browser map assets may still require connectivity. Fresh installations, new downloads and source links need internet access.
- The Ramallah pilot rectangle is an analysis window. PCBS locality and governorate values cannot be assigned to arbitrary polygons or buffers. Locality boundary vintage remains unconfirmed.
- School buffers measure straight-line distance. Mapped facilities, routes, entrances and crossings may be incomplete. Proposed road lines support length measurements only.
- Authoritative parcel geometry, neighbourhood rankings and binding site-specific provisions remain unavailable. Planning citations provide context for preliminary review.
- Model choices can vary. Include the locality and period explicitly. The [live evaluations](docs/SUBMISSION_CHECKS.md#acceptance-results) show that missing details can lead to the wrong locality. Check the displayed results and use direct tools to repeat an analysis when available.

## Project team

| Name | Role |
| --- | --- |
| **Abd Alkareem Shafie** | **Team Leader** |
| Bushra Hourani | Team Member |
| Sofyan Alawneh | Team Member |
