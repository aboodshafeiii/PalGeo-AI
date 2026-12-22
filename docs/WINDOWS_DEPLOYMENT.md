# Windows deployment verification

PalGeo AI · An-Najah National University · Spatial Data Analysis  
Abd Alkareem Shafie · Bushra Hourani · Sofyan Alawneh

## First launch

Use File Explorer to extract the ZIP into a writable folder, then double-click `run.bat`. Follow any Python or Ollama installation prompts, and consent to local educational retrieval of official layers to enable the complete screening demo. The application opens a loopback URL in the default browser. Closing the launcher stops the application, and stops an Ollama worker only if the launcher started it.

The launcher checks for 64-bit Python 3.12 or 3.13 before offering the official Python 3.13 winget package. The project's Windows lock pins direct and transitive packages. The environment is isolated in `.venv`; package versions and dependency constraints are checked before the launcher records a success stamp. The same verification runs when the lock or installed versions change. The launcher checks Ollama locally, pulls the named model if absent, and tests generation before recording the tested digest. It verifies real MCP tool discovery and catalogue invocation through stdio before starting Streamlit.

The reviewed municipal legend can rebuild the planning index. The three official data importers only run for missing files after consent. The importer output is written atomically. If a source fails, the app continues with the available layers and prints the error. Reopening the launcher retries missing authorized data. `retry_setup.bat` repeats the model inference check and reoffers official retrieval if the user previously declined.

Windows Package Manager, Python and Ollama may require the regular installer approvals for that computer. Managed computers may block installations. The official [Python](https://www.python.org/downloads/windows/) and [Ollama](https://ollama.com/download/windows) installers are the documented alternatives. The normal application does not require QGIS, Git, Docker, Codex or a paid API key.

## Evidence

See `evidence/portability.json` for the fresh-extraction conditions, observed deployment steps and remaining unverified branches. The confirmation of official data use was supplied explicitly in browser automation to avoid waiting at the interactive prompt. The bundle excludes the generated setup state, virtual environment, model weights and GeoMOLG, UNDP and municipal proposed-road geometries.
