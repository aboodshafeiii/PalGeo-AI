@echo off
call "%~dp0run.bat" --retry
exit /b %errorlevel%
