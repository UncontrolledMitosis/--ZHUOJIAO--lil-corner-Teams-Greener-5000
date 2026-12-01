@echo off
setlocal
cd /d "%~dp0"
set "PYTHONOPTIMIZE="
set "PY="
echo ZhuoJiao V2 - offline repair 2 - environment check
py -3.12 -c "import sys; sys.exit(0 if sys.maxsize > 2**32 else 1)" >nul 2>nul
if not errorlevel 1 set "PY=py -3.12"
if defined PY goto run
python -c "import sys; sys.exit(0 if sys.version_info >= (3,11) and sys.maxsize > 2**32 else 1)" >nul 2>nul
if not errorlevel 1 set "PY=python"
if defined PY goto run
py -3 -c "import sys; sys.exit(0 if sys.version_info >= (3,11) and sys.maxsize > 2**32 else 1)" >nul 2>nul
if not errorlevel 1 set "PY=py -3"
if defined PY goto run
echo No working 64-bit Python interpreter was found.
pause
exit /b 1
:run
set "REPORT=%APPDATA%\ZhuoJiao\environment-check.txt"
if not exist "%APPDATA%\ZhuoJiao" mkdir "%APPDATA%\ZhuoJiao"
%PY% -X utf8 -X faulthandler -u "%~dp0bootstrap.py" --check > "%REPORT%" 2>&1
set "CODE=%errorlevel%"
echo Exit code: %CODE%
echo Report: %REPORT%
start "" notepad.exe "%REPORT%"
echo This is a diagnostic window. Closing it does not launch the app.
pause
exit /b %CODE%
