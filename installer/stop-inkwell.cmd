@echo off
rem Stop a running Inkwell started with --pidfile inkwell.pid (next to this script).
setlocal
set "PIDFILE=%~dp0inkwell.pid"
if exist "%PIDFILE%" (
  for /f "usebackq tokens=1" %%P in ("%PIDFILE%") do taskkill /PID %%P /T /F >nul 2>&1
  del /q "%PIDFILE%" >nul 2>&1
)
endlocal
