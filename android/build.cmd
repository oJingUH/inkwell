@echo off
setlocal
set "INKWELL_JAVA_HOME=C:\Users\Rubixcube\tools\jdk21"
set "INKWELL_SDK_ROOT=C:\Users\Rubixcube\Android\Sdk"
python "%~dp0build.py" %*
if errorlevel 1 exit /b %errorlevel%
