@echo off
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0" || exit /b 1
set "PYTHONUTF8=1"
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" -c "import sys; assert sys.version_info[:2] in {(3,12),(3,13)} and sys.maxsize > 2**32" >nul 2>nul
  if not errorlevel 1 goto :dependencies
)
echo [Python] Looking for Python 3.13 or 3.12, 64-bit.
call :discover
if not errorlevel 1 goto :dependencies
if defined PALGEO_BOOTSTRAP_NONINTERACTIVE goto :missing
where winget >nul 2>nul || goto :missing
choice /c YN /n /m "[Python] Install Python 3.13 from the official Python Software Foundation package using Windows Package Manager? [Y/N] "
if not errorlevel 1 goto :missing
if errorlevel 2 goto :missing
winget install --id Python.Python.3.13 --exact --source winget --scope user --accept-source-agreements --accept-package-agreements
if errorlevel 1 goto :missing
call :discover
if errorlevel 1 goto :missing
:dependencies
".venv\Scripts\python.exe" setup_environment.py
exit /b %errorlevel%

:discover
for %%V in (3.13 3.12) do (
  py -%%V -c "import sys; assert sys.maxsize > 2**32" >nul 2>nul
  if not errorlevel 1 (
    py -%%V -m venv .venv
    if not errorlevel 1 exit /b 0
  )
)
for %%P in (
  python.exe
  "%LOCALAPPDATA%\Programs\Python\Python313\python.exe"
  "%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
  "%ProgramFiles%\Python313\python.exe"
  "%ProgramFiles%\Python312\python.exe"
) do (
  "%%~P" -c "import sys; assert sys.version_info[:2] in {(3,12),(3,13)} and sys.maxsize > 2**32" >nul 2>nul
  if not errorlevel 1 (
    "%%~P" -m venv .venv
    if not errorlevel 1 exit /b 0
  )
)
exit /b 1

:missing
echo [Python] Compatible Python could not be started. Install 64-bit Python 3.13 from https://www.python.org/downloads/windows/ and run run.bat again.
echo [Python] If installation just finished, reopen run.bat from File Explorer to refresh the environment.
exit /b 1
