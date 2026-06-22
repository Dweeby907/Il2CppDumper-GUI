@echo off
rem ---------------------------------------------------------------------------
rem  Il2CppDumper GUI launcher
rem  Double-click this file to open the graphical front-end.
rem ---------------------------------------------------------------------------
cd /d "%~dp0"

rem Prefer pythonw (no console window); fall back to python.
where pythonw >nul 2>&1
if %errorlevel%==0 (
    start "" pythonw "Il2CppDumper_GUI.pyw"
    exit /b
)

where python >nul 2>&1
if %errorlevel%==0 (
    start "" python "Il2CppDumper_GUI.pyw"
    exit /b
)

py -3 --version >nul 2>&1
if %errorlevel%==0 (
    start "" py -3 "Il2CppDumper_GUI.pyw"
    exit /b
)

echo.
echo  Python 3 was not found on your PATH.
echo  Install it from https://www.python.org/downloads/
echo  (tick "Add python.exe to PATH" in the installer), then run this again.
echo.
pause
