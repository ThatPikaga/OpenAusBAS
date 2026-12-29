@echo off
rem Build OpenAusBAS-Desktop for Windows and copy the .exe into your Downloads folder.
rem
rem Needs Python 3 from https://www.python.org/downloads/windows/ (tick
rem "Add python.exe to PATH") and network access on the first run. The build
rem virtualenv lives OUTSIDE this repository, in %LOCALAPPDATA%\OpenAusBAS-Desktop-build.
setlocal
cd /d "%~dp0.."

set "VENV=%LOCALAPPDATA%\OpenAusBAS-Desktop-build\venv"
set "DOWNLOADS=%USERPROFILE%\Downloads"

rem Prefer the py launcher, fall back to python.exe on PATH.
set "PYEXE=py -3"
%PYEXE% -c "import sys" >nul 2>nul
if errorlevel 1 set "PYEXE=python"
%PYEXE% -c "import sys" >nul 2>nul
if errorlevel 1 goto :nopython
%PYEXE% -c "import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)" >nul 2>nul
if errorlevel 1 goto :oldpython

if not exist "%VENV%\Scripts\python.exe" (
    echo Creating the build virtualenv in %VENV% ...
    %PYEXE% -m venv "%VENV%"
    if errorlevel 1 (
        echo Could not create the virtualenv.
        pause
        exit /b 1
    )
)

echo Installing build dependencies ...
"%VENV%\Scripts\python.exe" -m pip install --quiet --upgrade pip
"%VENV%\Scripts\python.exe" -m pip install --quiet -r requirements.txt -r requirements-build.txt
if errorlevel 1 (
    echo Installing the build dependencies failed.
    pause
    exit /b 1
)

echo Building OpenAusBAS-Desktop ...
"%VENV%\Scripts\python.exe" packaging\build.py
if errorlevel 1 (
    echo The build failed.
    pause
    exit /b 1
)

if not exist "%DOWNLOADS%" mkdir "%DOWNLOADS%"
set "FOUND="
for %%F in ("dist\OpenAusBAS-Desktop-Windows-*.exe") do (
    copy /y "%%~fF" "%DOWNLOADS%\" >nul
    set "FOUND=%DOWNLOADS%\%%~nxF"
)
if not defined FOUND (
    echo The build did not produce dist\OpenAusBAS-Desktop-Windows-*.exe
    pause
    exit /b 1
)
set "ARTIFACT=%FOUND%"

echo.
echo Built: %ARTIFACT%
echo Double-click that file to run OpenAusBAS-Desktop. SmartScreen may warn because the
echo app is unsigned: choose More info, then Run anyway.
pause
exit /b 0

:nopython
echo Python 3 was not found.
echo Install it from https://www.python.org/downloads/windows/ and tick
echo "Add python.exe to PATH", then run this file again.
pause
exit /b 1

:oldpython
echo Python 3.9 or newer is required. Install a current Python 3 from
echo https://www.python.org/downloads/windows/ and run this file again.
pause
exit /b 1
