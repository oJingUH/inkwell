@echo off
rem Install (or refresh) Inkwell's autostart: copies autostart\Inkwell.vbs into the per-user Startup folder.
setlocal
set "SRC=%~dp0autostart\Inkwell.vbs"
set "DST=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\Inkwell.vbs"
if not exist "%SRC%" (
  echo Inkwell: autostart\Inkwell.vbs not found next to this script.
  exit /b 1
)
copy /y "%SRC%" "%DST%" >nul
if errorlevel 1 (
  echo Inkwell: could not copy to "%DST%".
  exit /b 1
)
echo Inkwell autostart installed: %DST%
echo It starts the dashboard hidden at every logon (log: %LOCALAPPDATA%\Inkwell\inkwell.log).
endlocal
