# Data and verification

PalGeo AI · An-Najah National University · Spatial Data Analysis  
Abd Alkareem Shafie · Bushra Hourani · Sofyan Alawneh

## Data provenance and geographic scope

The map starts in a rectangular Ramallah pilot window. The statistical tables use published locality or governorate geography. The UNDP GeoSmart locality layer was matched to PCBS by code, governorate and bilingual locality names. The dated edit metadata does not establish boundary vintage. The source polygons are retrieved locally because redistribution permission is unresolved. A spatial overlap or locality-name similarity alone is insufficient to allocate population to a neighbourhood, site or buffer.

- **OpenStreetMap.** Dated Overpass snapshots and a four-tile public OSM map API building snapshot record stable OSM identifiers, analysis tags, WGS84 geometries, timestamps, coverage and checksums in `data/sources.json`. The submission excludes email, phone and fax fields. Snapshots are distributed under ODbL 1.0 with attribution to © OpenStreetMap contributors. Points inside like-tagged facility grounds are deduplicated when names agree or are absent. Road lengths are mapped line lengths. Relation-only geometries and unmapped facilities may be missing. The building fallback uses closed OSM ways from four small bounding boxes, deduplicated by way ID. The regional PBF was tried locally but was not used to produce the delivered building snapshot. [Copyright and licence](https://www.openstreetmap.org/copyright)
- **GeoMOLG.** The official Ramallah MapServer exposes polygon layer 0 in Palestine 1923 / Palestine Grid (EPSG:28191). The server reported 2,136 features, a maximum of 3,000 per response, and pagination support. The service publishes `LAND_USE_TXT` and the coded `MAJER_ZONES` field. Public ArcGIS JSON queries succeeded. Direct GeoJSON requests returned ArcGIS error 400, and a long object-ID URL returned HTTP 404. The importer pages the JSON response, checks object IDs and output CRS, repairs polygon rings and preserves the original labels. The pilot query returned 1,861 identifiers. The importer retained 1,837 polygon features and recorded 24 unusable geometries. The service version date and permission to redistribute its snapshot were unresolved. [Official layer](https://service.ramallah-gis.ps/arcgis/rest/services/GEOMOLG/LANDUSE/MapServer/0) · [Official municipal map terms](https://www.arcgis.com/home/item.html?id=0fd256a1448b492298fce0ec238f1f39)
- **PCBS.** Projections are mid-year modelled counts. Census age indicators use table 2 in the governorate summary, locality rows on PDF pages 50–51. Education uses the 2024/2025 all-authorities, both-sexes governorate total of 78,357 students. The mapped school layer is a separate source and geography. [PCBS table 701](https://microdata.pcbs.gov.ps/statisticsIndicatorsTables.aspx?lang=en&table_id=701) · [Census summary](https://www.pcbs.gov.ps/Downloads/book2415.pdf) · [Basic-stage enrolment](https://pcbs.gov.ps/Portals/_Rainbow/Documents/Basic_Students_en.html)
- **Planning text.** The municipal 2023 structural map and the joint planning factsheet were located. Applicability of statutory provisions to the service’s undated polygons requires confirmation. The published map legend alone cannot establish specific siting or construction requirements. [Municipal GIS catalogue](https://ramallah-gis.ps/) · [Joint urban planning factsheet](https://molg.pna.ps/uploads/files/RAB%20Urban%20Area%20Factsheet_sj_01aa8fd9652a4ea8873070c21d114906.pdf)

## Spatial method

WGS84 is used for map and export interchange. WGS84 / UTM zone 36N (EPSG:32636) is used for metric operations. It contains the pilot longitude and avoids relying on an unverified local legacy datum transformation inside the analysis engine. ArcGIS transforms its own EPSG:28191 source into EPSG:4326 at retrieval. Distances and areas are computed in metres and square metres. One dunam equals 1,000 square metres. School buffers use a planar approximation with 24 segments per quadrant. Full buffer margins are checked against extract bounds. Overlapping footprints and within-category polygons are unioned before area measurement. Distinct land-use categories can overlap and may sum above the total covered area.

## Verification evidence

The evidence directory preserves the original Arabic acceptance results, live model results, QGIS comparison and Chrome screenshots. The machine-specific pytest XML is excluded. Run `run_tests.bat` for the current suite. Acceptance replay operates through MCP with manually specified parameters. Live model checks use Ollama and are reported separately. QGIS checks use known test geometry unless an evidence row explicitly identifies a real-data input.

To reproduce all ten comparisons, first complete setup and retrieve the official layers. Generate the optional deduplicated school input in the project folder with this PowerShell command. It uses the same facility selection as the dashboard. Without this file the QGIS script skips the two school screening comparisons.

```powershell
@'
from pathlib import Path
from gis import layer, categories, deduplicate, feature
import json
schools = deduplicate(categories(layer("facilities")[0], ["school"]))
target = Path("data/raw/qgis_schools.geojson")
target.parent.mkdir(parents=True, exist_ok=True)
target.write_text(json.dumps({"type": "FeatureCollection", "features": [feature(g, {"osm_id": p["osm_id"]}) for g, p in schools]}), encoding="utf-8")
'@ | .\.venv\Scripts\python.exe -
```

Then run these commands in Command Prompt, adjusting the QGIS installation path if needed. Inspect the status of each comparison in `evidence/qgis.json`.

```bat
"C:\Program Files\QGIS 3.44.15\bin\python-qgis-ltr.bat" qgis_check.py
.venv\Scripts\python.exe verify_analysis.py
```

The QGIS fixture compares area, intersection, clipping, distance, a school buffer and residential difference against Shapely in EPSG:32636. Reference and application values, absolute errors and the tolerance are in `evidence/qgis.json`.

## Conditional dependencies

Growth ranking with map focus and the school-rate tool use the code-matched UNDP localities. Compatible neighbourhood boundaries remain outstanding. The walking tool uses a graph of connected OSM road vertices. Sidewalk, entrance and crossing coverage is incomplete. Parcel lookup requires authoritative parcel and block layers. The planning index provides reviewed contextual summaries. Binding site-specific provisions remain unverified. Any unresolved dependency is shown in the traceability matrix.


The standalone QGIS verification subprocess releases provider-owned objects before shutting down QGIS. evidence/windows_runtime.json records the reproduced native teardown fault and the clean regression runs.
