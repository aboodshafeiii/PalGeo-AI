@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\pytest.exe" call setup.bat
if errorlevel 1 exit /b 1
".venv\Scripts\python.exe" -m pytest -q %*
exit /b %errorlevel%
