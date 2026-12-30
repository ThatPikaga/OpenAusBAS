# OpenAusBAS one-line source installer for Windows (PowerShell 5.1+).
#
#   irm https://raw.githubusercontent.com/ThatPikaga/OpenAusBAS/master/packaging/install-windows.ps1 | iex
#
# What it does (no admin rights needed):
#   1. downloads the latest OpenAusBAS source zip from GitHub (or uses OPENBAS_SOURCE)
#   2. installs it to %LOCALAPPDATA%\Programs\OpenAusBAS
#   3. creates/updates a Python virtual environment and installs requirements.txt
#   4. writes OpenAusBAS.cmd (using pythonw.exe when available) and a Start Menu shortcut
#
# Safe to re-run to update or reinstall. Your data, backups and exports live in
# %USERPROFILE%\Documents\OpenAusBAS (or the folder you chose on first run).
#
# Optional environment overrides:
#   $env:OPENBAS_VERSION     tag to install, e.g. "v0.11.0" (default: master source)
#   $env:OPENBAS_SOURCE      local source .zip or source folder
#   $env:OPENBAS_INSTALL_DIR install folder (default: %LOCALAPPDATA%\Programs\OpenAusBAS)
$ErrorActionPreference = "Stop"

function Write-Step([string]$Message) {
    Write-Host ""
    Write-Host "==> $Message"
}

function Fail([string]$Message) {
    Write-Host ""
    Write-Host "ERROR: $Message" -ForegroundColor Red
    throw $Message
}

function Find-Python {
    param([string]$Exe, [string[]]$Prefix)
    if (-not (Get-Command $Exe -ErrorAction SilentlyContinue)) {
        return $null
    }
    $oldEap = $ErrorActionPreference
    try {
        $ErrorActionPreference = "Continue"
        $output = & $Exe @Prefix -c "import sys; print('%d.%d' % sys.version_info[:2]); sys.exit(0 if sys.version_info >= (3,9) else 1)" 2>$null
        $rc = $LASTEXITCODE
        if ($rc -ne 0 -or -not $output) {
            return $null
        }
        $line = ($output | Select-Object -First 1).ToString().Trim()
        if ($line -match '^\d+\.\d+$') {
            return [pscustomobject]@{ Exe = $Exe; Prefix = $Prefix; Version = $line }
        }
    } catch {
        return $null
    } finally {
        $ErrorActionPreference = $oldEap
    }
    return $null
}

try {
    try {
        $CurrentProtocol = [Net.ServicePointManager]::SecurityProtocol
        [Net.ServicePointManager]::SecurityProtocol = $CurrentProtocol -bor [Net.SecurityProtocolType]::Tls12
    } catch {
        # Older .NET may not have TLS 1.2; Invoke-WebRequest will still try its default.
    }

    $Python = Find-Python -Exe "py" -Prefix @("-3")
    if (-not $Python) { $Python = Find-Python -Exe "python" -Prefix @() }
    if (-not $Python) { $Python = Find-Python -Exe "python3" -Prefix @() }
    if (-not $Python) {
        Fail ("Python 3.9 or newer was not found.`n" +
              "Install Python 3 from https://www.python.org/downloads/windows/`n" +
              "(tick 'Add python.exe to PATH'), or run this in PowerShell:`n" +
              "  winget install -e --id Python.Python.3.12`n`n" +
              "Then close and reopen PowerShell and run the OpenAusBAS installer again.")
    }

    Write-Host "Using Python $($Python.Version) ($($Python.Exe))"

    $PyExe = $Python.Exe
    $PyArgs = @($Python.Prefix)

    if ($env:OPENBAS_INSTALL_DIR) {
        $AppDir = $env:OPENBAS_INSTALL_DIR
    } else {
        if (-not $env:LOCALAPPDATA) {
            Fail "LOCALAPPDATA is not set. Set OPENBAS_INSTALL_DIR to choose an install folder."
        }
        $AppDir = Join-Path $env:LOCALAPPDATA "Programs\OpenAusBAS"
    }

    $WorkDir = Join-Path ([IO.Path]::GetTempPath()) ("OpenAusBAS-install-" + [Guid]::NewGuid().ToString("N"))
    New-Item -ItemType Directory -Force -Path $WorkDir | Out-Null

    try {
        $SourceRoot = $null
        if ($env:OPENBAS_SOURCE) {
            $Src = $env:OPENBAS_SOURCE
            if (-not (Test-Path -LiteralPath $Src)) {
                Fail "OPENBAS_SOURCE was not found: $Src"
            }
            if (Test-Path -LiteralPath $Src -PathType Container) {
                Write-Step "Using local source folder $Src ..."
                $SourceRoot = (Resolve-Path -LiteralPath $Src).Path
            } else {
                if ([IO.Path]::GetExtension($Src).ToLowerInvariant() -ne ".zip") {
                    Fail "OPENBAS_SOURCE must be a .zip archive or a source folder."
                }
                Write-Step "Using local source archive $Src ..."
                $Archive = Join-Path $WorkDir "source.zip"
                Copy-Item -LiteralPath $Src -Destination $Archive -Force
                $Extract = Join-Path $WorkDir "extract"
                Expand-Archive -Path $Archive -DestinationPath $Extract -Force
            }
        } else {
            $Version = $env:OPENBAS_VERSION
            if ($Version -and $Version -ne "latest") {
                if ($Version -notmatch '^[vV]') { $Version = "v$Version" }
                $Url = "https://github.com/ThatPikaga/OpenAusBAS/archive/refs/tags/$Version.zip"
            } else {
                $Url = "https://github.com/ThatPikaga/OpenAusBAS/archive/refs/heads/master.zip"
            }
            Write-Step "Downloading OpenAusBAS source from $Url ..."
            $Archive = Join-Path $WorkDir "source.zip"
            try {
                Invoke-WebRequest -UseBasicParsing -Uri $Url -OutFile $Archive -ErrorAction Stop
            } catch {
                Fail "Could not download the OpenAusBAS source. Check your internet connection and try again. ($($_.Exception.Message))"
            }
            $Extract = Join-Path $WorkDir "extract"
            try {
                Expand-Archive -Path $Archive -DestinationPath $Extract -Force -ErrorAction Stop
            } catch {
                Fail "Could not unzip the downloaded OpenAusBAS source. ($($_.Exception.Message))"
            }
        }

        if (-not $SourceRoot) {
            if ((Test-Path (Join-Path $Extract "pyproject.toml")) -and (Test-Path (Join-Path $Extract "open_ausbas"))) {
                $SourceRoot = $Extract
            } else {
                $Candidate = Get-ChildItem -LiteralPath $Extract -Directory |
                    Where-Object { Test-Path (Join-Path $_.FullName "pyproject.toml") } |
                    Select-Object -First 1
                if ($Candidate) { $SourceRoot = $Candidate.FullName }
            }
        }
        if (-not $SourceRoot) {
            Fail "Could not find pyproject.toml and open_ausbas\ in the OpenAusBAS source."
        }
        if (-not (Test-Path (Join-Path $SourceRoot "requirements.txt"))) {
            Fail "The OpenAusBAS source is missing requirements.txt."
        }

        Write-Step "Installing OpenAusBAS source into $AppDir ..."
        New-Item -ItemType Directory -Force -Path $AppDir | Out-Null
        $AppSource = Join-Path $AppDir "app"
        $Stage = Join-Path $AppDir (".app.new-" + [Guid]::NewGuid().ToString("N"))
        New-Item -ItemType Directory -Force -Path $Stage | Out-Null
        try {
            Get-ChildItem -LiteralPath $SourceRoot -Force |
                Where-Object { @(".git", ".venv", "__pycache__") -notcontains $_.Name } |
                ForEach-Object {
                    Copy-Item -LiteralPath $_.FullName -Destination $Stage -Recurse -Force -ErrorAction Stop
                }
            Set-Content -LiteralPath (Join-Path $Stage ".openausbas-source-install") -Value "" -Encoding ASCII
        } catch {
            Fail "Could not copy the OpenAusBAS source files. ($($_.Exception.Message))"
        }

        $Old = Join-Path $AppDir (".app.old-" + [Guid]::NewGuid().ToString("N"))
        if (Test-Path -LiteralPath $AppSource) {
            try {
                Move-Item -LiteralPath $AppSource -Destination $Old -Force -ErrorAction Stop
            } catch {
                Fail "Could not replace the old OpenAusBAS files. Close OpenAusBAS and try again. ($($_.Exception.Message))"
            }
        }
        try {
            Move-Item -LiteralPath $Stage -Destination $AppSource -Force -ErrorAction Stop
        } catch {
            if (Test-Path -LiteralPath $Old) {
                Move-Item -LiteralPath $Old -Destination $AppSource -Force -ErrorAction SilentlyContinue
            }
            Fail "Could not install the new OpenAusBAS files. Close OpenAusBAS and try again. ($($_.Exception.Message))"
        }
        if (Test-Path -LiteralPath $Old) {
            Remove-Item -LiteralPath $Old -Recurse -Force -ErrorAction SilentlyContinue
        }

        $Venv = Join-Path $AppDir "venv"
        $VenvPython = Join-Path $Venv "Scripts\python.exe"
        $NeedVenv = $true
        if (Test-Path -LiteralPath $VenvPython) {
            $oldEap = $ErrorActionPreference
            try {
                $ErrorActionPreference = "Continue"
                & $VenvPython -c "import sys" 2>$null
                if ($LASTEXITCODE -eq 0) { $NeedVenv = $false }
            } catch {
                $NeedVenv = $true
            } finally {
                $ErrorActionPreference = $oldEap
            }
        }
        if ($NeedVenv) {
            Write-Step "Creating Python virtual environment in $Venv ..."
            if (Test-Path -LiteralPath $Venv) {
                Remove-Item -LiteralPath $Venv -Recurse -Force -ErrorAction SilentlyContinue
            }
            $ErrorActionPreference = "Continue"
            & $PyExe @PyArgs -m venv $Venv
            $VenvRc = $LASTEXITCODE
            $ErrorActionPreference = "Stop"
            if ($VenvRc -ne 0 -or -not (Test-Path -LiteralPath $VenvPython)) {
                Fail "Could not create a virtual environment. Reinstall Python 3 from python.org with the 'py' launcher and try again."
            }
        }

        Write-Step "Installing dependencies (PySide6, google-auth-oauthlib, certifi) ..."
        $ErrorActionPreference = "Continue"
        & $VenvPython -m pip install --disable-pip-version-check --quiet --upgrade pip
        $PipUpgradeRc = $LASTEXITCODE
        if ($PipUpgradeRc -ne 0) {
            Write-Host "Note: could not upgrade pip; continuing with the existing pip." -ForegroundColor Yellow
        }
        & $VenvPython -m pip install --disable-pip-version-check --quiet -r (Join-Path $AppSource "requirements.txt")
        $PipRc = $LASTEXITCODE
        $ErrorActionPreference = "Stop"
        if ($PipRc -ne 0) {
            Fail "Installing the OpenAusBAS dependencies failed. Check your internet connection and try again."
        }

        $Launcher = Join-Path $AppDir "OpenAusBAS.cmd"
        $LauncherText = @'
@echo off
setlocal
set "APP_DIR=%~dp0"
if "%APP_DIR:~-1%"=="\" set "APP_DIR=%APP_DIR:~0,-1%"
set "PYTHONPATH=%APP_DIR%\app;%PYTHONPATH%"
cd /d "%APP_DIR%\app"
if exist "%APP_DIR%\venv\Scripts\pythonw.exe" (
    start "" "%APP_DIR%\venv\Scripts\pythonw.exe" -m open_ausbas.gui_qt %*
) else (
    "%APP_DIR%\venv\Scripts\python.exe" -m open_ausbas.gui_qt %*
)
endlocal
'@
        $LauncherText = $LauncherText -replace "`r?`n", "`r`n"
        [IO.File]::WriteAllText($Launcher, $LauncherText, [Text.Encoding]::ASCII)

        $IconSource = Join-Path $AppSource "open_ausbas\assets\icon.ico"
        $IconDest = Join-Path $AppDir "OpenAusBAS.ico"
        if (Test-Path -LiteralPath $IconSource) {
            Copy-Item -LiteralPath $IconSource -Destination $IconDest -Force
        }

        $ShortcutPath = $null
        if ($env:APPDATA) {
            $StartMenu = Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs"
            New-Item -ItemType Directory -Force -Path $StartMenu | Out-Null
            $ShortcutPath = Join-Path $StartMenu "OpenAusBAS.lnk"
            try {
                $WshShell = New-Object -ComObject WScript.Shell
                $Shortcut = $WshShell.CreateShortcut($ShortcutPath)
                $Shortcut.TargetPath = $Launcher
                $Shortcut.WorkingDirectory = $AppDir
                $Shortcut.WindowStyle = 7
                $Shortcut.Description = "OpenAusBAS - Australian BAS calculator and .qbs editor"
                if (Test-Path -LiteralPath $IconDest) {
                    $Shortcut.IconLocation = "$IconDest,0"
                }
                $Shortcut.Save()
            } catch {
                Write-Host "Warning: could not create the Start Menu shortcut: $($_.Exception.Message)" -ForegroundColor Yellow
                $ShortcutPath = $null
            }
        }

        $VersionText = "0.0.0"
        $InitFile = Join-Path $AppSource "open_ausbas\__init__.py"
        if (Test-Path -LiteralPath $InitFile) {
            $VersionLine = Select-String -LiteralPath $InitFile -Pattern '^__version__\s*=\s*"([^"]+)"' |
                Select-Object -First 1
            if ($VersionLine -and $VersionLine.Matches.Count -gt 0) {
                $VersionText = $VersionLine.Matches[0].Groups[1].Value
            }
        }

        Write-Host ""
        Write-Host "OpenAusBAS $VersionText installed from source." -ForegroundColor Green
        Write-Host "  Source:   $AppSource"
        Write-Host "  Venv:     $Venv"
        Write-Host "  Launcher: $Launcher"
        if ($ShortcutPath) {
            Write-Host "  Start Menu shortcut: $ShortcutPath"
        }
        Write-Host ""
        Write-Host "Open it from the Start Menu, or run:"
        Write-Host "  `"$Launcher`""
        Write-Host "Your data, backups and exports are kept in $env:USERPROFILE\Documents\OpenAusBAS"
        Write-Host "(or the folder you choose on first run)."
    } finally {
        if ($WorkDir -and (Test-Path -LiteralPath $WorkDir)) {
            Remove-Item -LiteralPath $WorkDir -Recurse -Force -ErrorAction SilentlyContinue
        }
    }
} catch {
    # Fail() already printed a clear message; rethrow so the script exits non-zero.
    throw
}
