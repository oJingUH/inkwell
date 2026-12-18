@echo off
rem Inkwell hidden launcher: start the dashboard server with no console window, logging to
rem %LOCALAPPDATA%\Inkwell\inkwell.log. Used by the Startup-folder shortcut (install-autostart.cmd).
setlocal
cd /d "%~dp0"

set "PY="
for /f "delims=" %%D in ('dir /b /ad /o-d "%LOCALAPPDATA%\hermes\tools\python-*" 2^>nul') do (
  if not defined PY if exist "%LOCALAPPDATA%\hermes\tools\%%D\python.exe" set "PY=%LOCALAPPDATA%\hermes\tools\%%D\python.exe"
)
if not defined PY (
  for /f "delims=" %%P in ('where python 2^>nul') do if not defined PY set "PY=%%P"
)
if not defined PY (
  echo Inkwell: no Python interpreter found ^(looked in %%LOCALAPPDATA%%\hermes\tools\python-* and PATH^).
  exit /b 1
)

if not exist "%LOCALAPPDATA%\Inkwell" mkdir "%LOCALAPPDATA%\Inkwell"
>>"%LOCALAPPDATA%\Inkwell\inkwell.log" echo [run-hidden] %DATE% %TIME% starting with "%PY%"
"%PY%" server.py >> "%LOCALAPPDATA%\Inkwell\inkwell.log" 2>&1
endlocal
