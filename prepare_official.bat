@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\streamlit.exe" call setup.bat
if errorlevel 1 exit /b 1
".venv\Scripts\python.exe" import_planning.py landuse --plan "Ramallah structural plan (service version undated)" --date undated --reuse "Public query for local educational analysis. Redistribution permission not established."
set "PLAN_STATUS=%ERRORLEVEL%"
".venv\Scripts\python.exe" import_localities.py
set "LOCALITY_STATUS=%ERRORLEVEL%"
".venv\Scripts\python.exe" prepare_data.py --offline
if not "%PLAN_STATUS%"=="0" echo GeoMOLG snapshot preparation failed. See the error above.
if not "%LOCALITY_STATUS%"=="0" echo Locality snapshot preparation failed. See the error above.
if not "%PLAN_STATUS%%LOCALITY_STATUS%"=="00" exit /b 1
echo Local sources prepared. Start or restart run.bat.
