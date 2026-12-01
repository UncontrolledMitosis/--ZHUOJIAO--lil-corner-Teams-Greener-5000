@echo off
setlocal
rem V2 offline launcher. Runtime wheels are selected for this Python version.
cd /d "%~dp0"
set "PYTHONOPTIMIZE="
if exist "%~dp0portable.txt" set "ZHUOJIAO_HOME=%~dp0data"
set "PYW="
where pythonw >nul 2>nul && set "PYW=pythonw"
if defined PYW goto start_it
where pyw >nul 2>nul && set "PYW=pyw -3"
if defined PYW goto start_it
where python >nul 2>nul && goto console_python
where py >nul 2>nul && goto console_py
echo Python was not found. This package supports Python 3.11-3.14, 64-bit.
echo No packages will be installed or downloaded.
pause
exit /b 1
:start_it
start "" %PYW% "%~dp0bootstrap.py"
exit /b 0
:console_python
python "%~dp0bootstrap.py"
goto result
:console_py
py -3 "%~dp0bootstrap.py"
:result
set "CODE=%errorlevel%"
if not "%CODE%"=="0" pause
exit /b %CODE%
