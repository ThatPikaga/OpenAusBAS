<#
.SYNOPSIS
  Sign and package OpenAusBAS for Windows from the PyInstaller executable.

.DESCRIPTION
  Reads dist\pyinstaller\OpenAusBAS.exe (made by packaging\build.py) and writes, in $env:DIST
  (default dist\release):
    OpenAusBAS-<version>-windows-<arch>.msi              per-user installer with a setup wizard (WiX v5)
    OpenAusBAS-<version>-windows-<arch>-portable.zip     OpenAusBAS.exe, portable.txt, licence and readme

  The exe is signed first, then packed into the MSI and the portable zip, and the MSI is signed.
  Signing is delegated to sign.ps1 and is skipped with a warning when no signing secrets are set.

  Needs: the Windows SDK (signtool.exe, only when signing) and WiX v5:
    dotnet tool install --global wix --version 5.0.2
    wix extension add -g WixToolset.UI.wixext/5.0.2 WixToolset.Util.wixext/5.0.2

.EXAMPLE
  pwsh packaging/windows/package.ps1 -Arch x64
  pwsh packaging/windows/package.ps1 -Arch arm64
#>
param(
  [ValidateSet('x64', 'arm64')] [string] $Arch = 'x64'
)
$ErrorActionPreference = 'Stop'
$Root = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$AppName = 'OpenAusBAS'
$Exe = "$AppName.exe"

function Invoke-Native([string] $What, [scriptblock] $Block) {
  Write-Output "==> $What"
  & $Block
  if ($LASTEXITCODE -ne 0) { throw "$What failed with exit code $LASTEXITCODE" }
}

# ---- version -----------------------------------------------------------------------------------
# The desktop version lives in one place: [project] version in pyproject.toml (packaging\version.py).
$Version = $env:OPENAUSBAS_VERSION
if ($Version) { $Version = $Version.TrimStart('v') }
else { $Version = (& python (Join-Path $Root 'packaging\version.py')).Trim() }
if (-not $Version) { throw 'could not read the version' }
# MSI ProductVersion is numeric (major.minor.build); a pre-release tag is dropped there.
$MsiVersion = ($Version -split '-')[0]

$Dist = if ($env:DIST) { $env:DIST } else { Join-Path $Root 'dist\release' }
$Src = Join-Path $Root "dist\pyinstaller\$Exe"
$Work = Join-Path $Root "build\windows-package\$Arch"
$Stage = Join-Path $Work 'stage'
$Icon = Join-Path $Root 'open_ausbas\assets\icon.ico'
New-Item -ItemType Directory -Force -Path $Dist | Out-Null
if (-not (Test-Path -LiteralPath $Src)) { throw "$Src is missing; run python packaging\build.py first" }

Write-Output "$AppName $Version for Windows $Arch"

# Check the PE header before packaging: the machine type must match -Arch (an x64 build can
# never ship labelled arm64), and the subsystem must be GUI (2) so no console window opens.
function Get-PeHeader([string] $Path) {
  $bytes = [System.IO.File]::ReadAllBytes($Path)
  $pe = [BitConverter]::ToInt32($bytes, 0x3C)
  return @{ Machine = [BitConverter]::ToUInt16($bytes, $pe + 4); Subsystem = [BitConverter]::ToUInt16($bytes, $pe + 0x5C) }
}
$Machine = switch ($Arch) { 'x64' { 0x8664 } 'arm64' { 0xAA64 } }
$h = Get-PeHeader $Src
if ($h.Machine -ne $Machine) { throw "$Exe is for machine 0x$('{0:X}' -f $h.Machine), expected 0x$('{0:X}' -f $Machine) ($Arch)" }
if ($h.Subsystem -ne 2) { throw "$Exe has PE subsystem $($h.Subsystem), expected 2 (Windows GUI)" }
Write-Output "ok ${Exe}: $Arch, PE subsystem $($h.Subsystem)"

# ---- stage and sign the exe ----------------------------------------------------------------------
Remove-Item -Recurse -Force $Work -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force -Path $Stage | Out-Null
Copy-Item -LiteralPath $Src -Destination $Stage
Copy-Item -LiteralPath (Join-Path $Root 'LICENSE') -Destination (Join-Path $Stage 'LICENSE.txt')
$StagedExe = Join-Path $Stage $Exe
& (Join-Path $PSScriptRoot 'sign.ps1') $StagedExe

# ---- setup wizard art ----------------------------------------------------------------------------
# Both images are 24-bit BMPs, as WiX requires. Drawn from the app icon so the wizard shows OpenAusBAS
# rather than WiX's stock bitmaps. Dialog 493x312 (Welcome and Finish backdrop, white text sits on
# the right); banner 493x58 (across the top of the inner pages, the title is drawn over the left).
function New-InstallerArt([string] $BannerOut, [string] $DialogOut) {
  Add-Type -AssemblyName System.Drawing
  $ink = [System.Drawing.ColorTranslator]::FromHtml('#0b2c3d')
  $gold = [System.Drawing.ColorTranslator]::FromHtml('#d9a441')
  $mark = [System.Drawing.Image]::FromFile((Join-Path $Root 'open_ausbas\assets\icon_256.png'))
  try {
    foreach ($spec in @(@($BannerOut, 493, 58), @($DialogOut, 493, 312))) {
      $bmp = New-Object System.Drawing.Bitmap $spec[1], $spec[2], ([System.Drawing.Imaging.PixelFormat]::Format24bppRgb)
      $g = [System.Drawing.Graphics]::FromImage($bmp)
      $panel = New-Object System.Drawing.SolidBrush $ink
      $stripe = New-Object System.Drawing.SolidBrush $gold
      try {
        $g.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
        $g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
        $g.Clear([System.Drawing.Color]::White)
        if ($spec[2] -eq 58) {
          $g.FillRectangle($panel, 405, 0, 88, 58)
          $g.FillRectangle($stripe, 405, 0, 2, 58)
          $g.DrawImage($mark, 430, 9, 40, 40)
        } else {
          $g.FillRectangle($panel, 0, 0, 164, 312)
          $g.FillRectangle($stripe, 162, 0, 2, 312)
          $g.DrawImage($mark, 30, 40, 104, 104)
        }
      } finally { $panel.Dispose(); $stripe.Dispose(); $g.Dispose() }
      $bmp.Save($spec[0], [System.Drawing.Imaging.ImageFormat]::Bmp)
      $bmp.Dispose()
    }
  } finally { $mark.Dispose() }
}
$Banner = Join-Path $Work 'installer-banner.bmp'
$Dialog = Join-Path $Work 'installer-dialog.bmp'
New-InstallerArt $Banner $Dialog

# ---- MSI -----------------------------------------------------------------------------------------
$Msi = Join-Path $Dist "$AppName-$Version-windows-$Arch.msi"
Remove-Item -Force -ErrorAction SilentlyContinue $Msi
Invoke-Native 'wix build' {
  wix build (Join-Path $PSScriptRoot "$AppName.wxs") -arch $Arch `
    -ext WixToolset.UI.wixext -ext WixToolset.Util.wixext `
    -culture en-US -loc (Join-Path $PSScriptRoot "$AppName.en-us.wxl") `
    -d "Version=$MsiVersion" -d "DisplayVersion=$Version" -d "BinDir=$Stage" -d "IconPath=$Icon" `
    -d "BannerBmp=$Banner" -d "DialogBmp=$Dialog" `
    -o $Msi
}
Invoke-Native 'MSI validation (ICE)' {
  wix msi validate $Msi -intermediateFolder (Join-Path $Work 'msi-validation')
}
# wix writes debug symbols next to the MSI; keep them out of the release files.
Remove-Item -Force -ErrorAction SilentlyContinue ([IO.Path]::ChangeExtension($Msi, '.wixpdb'))
& (Join-Path $PSScriptRoot 'sign.ps1') $Msi

# ---- portable zip --------------------------------------------------------------------------------
$PortableName = "$AppName-$Version-windows-$Arch-portable"
$Portable = Join-Path $Work $PortableName
New-Item -ItemType Directory -Force -Path $Portable | Out-Null
Copy-Item -LiteralPath $StagedExe -Destination $Portable
Copy-Item -LiteralPath (Join-Path $Stage 'LICENSE.txt') -Destination $Portable
Copy-Item -LiteralPath (Join-Path $Root 'README.md') -Destination $Portable
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'portable.txt') -Destination $Portable
$Zip = Join-Path $Dist "$PortableName.zip"
Remove-Item -Force -ErrorAction SilentlyContinue $Zip
Compress-Archive -Path $Portable -DestinationPath $Zip

foreach ($f in $Msi, $Zip) {
  if (-not (Test-Path -LiteralPath $f) -or (Get-Item $f).Length -eq 0) { throw "expected $f was not written" }
}
Get-Item $Msi, $Zip | Format-Table Name, Length
