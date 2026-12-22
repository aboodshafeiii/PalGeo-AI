@echo off
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0" || exit /b 1
set "PYTHONUTF8=1"
set "PALGEO_BOOTSTRAP_NONINTERACTIVE="
for %%A in (%*) do if /i "%%~A"=="--headless" set "PALGEO_BOOTSTRAP_NONINTERACTIVE=1"
call setup.bat
if errorlevel 1 goto :error
".venv\Scripts\python.exe" launch.py %*
if errorlevel 1 goto :error
exit /b 0
:error
if not defined PALGEO_BOOTSTRAP_NONINTERACTIVE pause
exit /b 1
