@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"

rem 便携模式：程序目录里有 portable.txt，就把数据放在 data\ 下
if exist "%~dp0portable.txt" set "ZHUOJIAO_HOME=%~dp0data"

where pythonw >nul 2>nul
if not errorlevel 1 (
    start "" pythonw "%~dp0app.py"
    exit /b 0
)

where pyw >nul 2>nul
if not errorlevel 1 (
    start "" pyw "%~dp0app.py"
    exit /b 0
)

where python >nul 2>nul
if not errorlevel 1 (
    echo 正在用 python 启动（会保留这个窗口）...
    python "%~dp0app.py"
    pause
    exit /b 0
)

echo.
echo   没有找到 Python。
echo.
echo   请先安装 Python 3.8 或更新版本：https://www.python.org/downloads/
echo   安装时记得勾选 "Add python.exe to PATH"，以及 tcl/tk 组件。
echo.
pause