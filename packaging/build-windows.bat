@echo off
rem Build the OpenAusBAS Windows release files on this PC and copy them to your Downloads folder:
rem   OpenAusBAS-<version>-windows-<arch>.msi and -portable.zip
rem
rem Needs Python 3 from https://www.python.org/downloads/windows/ (tick "Add python.exe to PATH"),
rem .NET (for the WiX v5 tool, dotnet tool install --global wix --version 5.0.2) and network access
rem on the first run. The build virtualenv lives OUTSIDE this repository, in %LOCALAPPDATA%\OpenAusBAS-build.
setlocal
cd /d "%~dp0.."

set "VENV=%LOCALAPPDATA%\OpenAusBAS-build\venv"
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

echo Bundling OpenAusBAS with PyInstaller ...
"%VENV%\Scripts\python.exe" packaging\build.py
if errorlevel 1 (
    echo The PyInstaller build failed.
    pause
    exit /b 1
)

rem Sign (only when signing secrets are set), build the MSI and the portable zip.
set "ARCH=x64"
if /i "%PROCESSOR_ARCHITECTURE%"=="ARM64" set "ARCH=arm64"
powershell -NoProfile -ExecutionPolicy Bypass -File packaging\windows\package.ps1 -Arch %ARCH%
if errorlevel 1 (
    echo The packaging step failed. Check that WiX v5 is installed.
    pause
    exit /b 1
)

if not exist "%DOWNLOADS%" mkdir "%DOWNLOADS%"
set "FOUND="
for %%F in ("dist\release\OpenAusBAS-*-windows-%ARCH%*") do (
    copy /y "%%~fF" "%DOWNLOADS%\" >nul
    set "FOUND=%DOWNLOADS%\%%~nxF"
)
if not defined FOUND (
    echo The build did not produce dist\release\OpenAusBAS-*-windows-%ARCH%*
    pause
    exit /b 1
)

echo.
echo Built into %DOWNLOADS%: the .msi installer and the -portable.zip.
echo Double-click the .msi to install OpenAusBAS. SmartScreen may warn because the build is
echo unsigned: choose More info, then Run anyway.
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
