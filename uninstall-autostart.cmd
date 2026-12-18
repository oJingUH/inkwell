@echo off
rem Remove Inkwell's autostart shortcut from the per-user Startup folder.
setlocal
set "DST=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\Inkwell.vbs"
if exist "%DST%" del "%DST%" && echo Inkwell autostart removed. || echo Nothing to remove.
endlocal
