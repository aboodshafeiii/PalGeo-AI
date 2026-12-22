# Submission verification

These checks ran on 22 December 2026 in isolated Windows copies. Files directly under [evidence](../evidence/) record earlier project runs. The two files in [evidence/submission](../evidence/submission/) record the new acceptance runs. The dashboard, model, analysis code and original academic deliverables are unchanged.

## What was checked

| Check | Observation |
| --- | --- |
| Windows setup | Standard setup stopped at `ensurepip` with a temporary directory permission error. A fresh Python 3.13 environment populated from 80 locally cached wheels passed the lock verification and `pip check`. |
| Startup | The first run rebuilt the planning index and tested local Qwen generation. The default MCP subprocess pipe was denied by Windows. Using Python's Windows selector event loop for the test process allowed the existing SDK to use its fallback transport. The headless launcher then served a healthy Streamlit endpoint. |
| Automated tests | `run_tests.bat` passed 37 tests with the selector event loop, a writable temporary directory fixture and pytest caching disabled. The original default run had 30 passes, four subprocess failures and three temporary directory errors. These test settings are external to the application. |
| Dashboard | Streamlit AppTest rendered English and Arabic. The facility-count operation returned 79 schools, 59 parks and 10 playgrounds. CSV, GeoJSON and JSON export contents were parsed and checked in memory. Browser automation could not start in the restricted environment. |
| Data | The six published CSV and GeoJSON inputs matched the submission catalogue hashes. Public OSM contact tags were removed from distribution copies. Geometry and other properties matched. The three official layers used for the spatial checks came from the existing local cache dated 17 December. Fresh retrieval was not tested. |
| Spatial checks | All 10 QGIS comparisons passed, including the two school buffer distances. All 17 predefined dashboard operations returned an OK response when invoked through MCP with the relevant selections and local layers. |
| Demonstration | All four README queries selected the expected tools and arguments with local Qwen. The follow-up retained the school analysis and changed the distance to 800 m. The three focused model checks also passed. |

## Acceptance results

| Evaluation | Passed | Failed | Blocked |
| --- | ---: | ---: | ---: |
| [Direct MCP replay](../evidence/submission/acceptance.csv) | 24 | 0 | 2 |
| [Fresh live Qwen evaluation](../evidence/submission/llm_acceptance.json) | 17 | 10 | 2 |
| [Earlier live evaluation](../evidence/llm_acceptance.json) | 25 | 2 | 2 |

The direct replay supplies the tool and its arguments. The live evaluation asks Qwen to select them. The fresh run used all 26 Arabic and three English cases without retry flags. Arabic cases 1, 2, 4, 5, 9, 14, 20, 22, 23 and 24 failed due to invalid selections, arguments or mismatches with the expected parameters. For example, cases 23 and 24 omitted the locality in the question and the model chose Al Bireh. The English housing demonstration explicitly names Ramallah.

Cases 6 and 19 remain blocked because verified parcel geometry and binding site-specific planning provisions are unavailable. Review the tool inputs, geography and period before using a result. Direct operations provide a repeatable way to check supported analyses.

This run did not verify a first-time Python or Ollama installation, an empty model store, live official downloads, automatic browser opening or browser-based file downloads. See [the earlier deployment record](../evidence/portability.json) for the conditions of the original tests.
