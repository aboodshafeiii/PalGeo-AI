# Final requirements and source verification

Abd Alkareem Shafie · Bushra Hourani · Sofyan Alawneh  
An-Najah National University · Spatial Data Analysis

## Newly available operations

- **Occupied apartments.** PCBS 2017 census, Table 20, PDF page 119 gives Al Bireh 8,220 occupied apartments out of 10,102 occupied housing units. Page 120 gives Ramallah 7,280 out of 8,918. The app computes 81.37% and 81.63%. Codes and locality names are mapped through the existing PCBS table and the governorate total stays separate. [Official PCBS report](https://www.pcbs.gov.ps/Downloads/book2415.pdf)
- **Walking.** The existing dated OSM ways supply a directed pedestrian graph. Pedestrian permissions, private/restricted access, and pedestrian one-way tags are applied where known. Only shared same-level vertices connect. The route reports network length and two separate snap gaps. The gaps and entrances require field verification. The source lacks a complete sidewalk and entrance inventory, and mapped barrier nodes and safe crossing conditions are not guaranteed. Q13 is a shortest-path result on this documented graph. The full 15-minute residential catchment and official proposed walking links remain outside the verified scope.
- **Proposed roads.** The public municipal MapServer identified a separate proposed-road line layer, with 1,900 records in the service before spatial filtering. The importer requests its pilot intersection, WGS84, object IDs and project references. The pilot download retained 900 features. Whole-pilot clipping returned 56.114 km of unique intersecting linework. The operation clips linework and measures length; the layer publishes no verified road-corridor widths. It is cached locally after consent and excluded from the ZIP. [Official proposed roads](https://service.ramallah-gis.ps/arcgis/rest/services/Basemap/Proposed_roads/MapServer/0)
- **Planning retrieval.** Eleven reviewed bilingual entries cover three official sources: Ramallah’s structural-map legend, the consolidated Decision 6/2011, and Decision 15/2020. The index normalizes Arabic spelling and expands selected bilingual terms. Scoped retrieval distinguishes map legends, applicable local plans, and national regulatory context. The model identifies citations from the retrieved reviewed text and the interface renders the corresponding summaries with article or page references. Site lookup intersects the official zoning feature before retrieval. The municipal plan’s vintage and binding site provisions remain unverified. The local HTTP client received 403 from the two Gazette HTML endpoints. The official text was inspected using the public web index; the 2011 Gazette PDF and the municipal legal catalogue downloaded successfully. Full source PDFs and HTML are outside the archive. [Consolidated text](https://mjr.ogb.gov.ps/MergedLegislations/ViewText/141/) · [2020 amendment](https://mjr.ogb.gov.ps/Decrees/ViewText/31742/) · [Gazette 92](https://info.wafa.ps/userfiles/server/pdf/fact_92.pdf) · [Ramallah legal catalogue](https://ramallah-gis.ps/ar_page.aspx?id=rPGLYja1368620814arPGLYj)
- **Parcels and other boundaries.** The municipal directory lists RamallahParcels, RamallahParcels_NewDB, CanceldRoad and AlBirehUrbanMasterPlan. Their JSON directory queries returned ArcGIS error 499, “Token Required”. Beit Iba is outside the Ramallah pilot. No authorised Beit Iba parcel geometry or usable neighbourhood boundaries were verified. [Municipal directory](https://portal.ramallah-gis.ps/server/rest/services)

## Assessment

| Requirement groups | Delivered status |
|---|---|
| Brief 1–5 | Official land-use point lookup, clipping, classification areas/shares, multiple-use site summary and green polygons |
| Brief 6–7 | Parcel blocked. Proposed-road line intersection available after local retrieval |
| Brief 8–16 | OSM distances, counts, lengths, coverage, walking route and overlays; selected-road footprint analysis requires choosing a road from a map point |
| Brief 17–20 | Neighbourhood ranking and zoom lack verified neighbourhood boundaries. Site-linked contextual retrieval delivered; local binding provisions remain unverified |
| Brief 21–26 | PCBS lookup and growth, child share, locality-level apartment share, school rate, education and school map |
| Integrated question 1 | 500/800 m GIS, ranking and locality framing; binding school-siting criteria unverified |
| Integrated question 2 | School routing and locality age facts available; 15-minute polygon catchment and official planned connections outstanding |
| Integrated question 3 | Clinic buffers and locality projections can be queried; applicable site-specific health provisions unverified |
| Integrated questions 4–6 | Spatial and statistical building blocks available; full green-space/parks comparison, combined housing assessment, and two-site decision workflow not verified |
| MCP, RAG and Arabic interface | Genuine read-only MCP, scoped citation retrieval, bilingual map, chat, tables and charts |
| Verification and deployment | See separate deterministic MCP and live Qwen suites, QGIS comparisons, browser results and deployment verification |

Existing school-buffer and population baselines retain the original GeoMOLG, OSM and PCBS inputs. The new layers and statistics extend the analysis without replacing those inputs.

## Release evidence

The browser checks cover both interface languages, the threshold slider, separated growth rankings, the restored locality-level map framing, and actual CSV and GeoJSON downloads. The expanded live Qwen suite is reported separately from direct MCP commands. The campus emblem on the report cover comes from [An-Najah National University](https://www.najah.edu/en/about/history-and-traditions/).
