<#
.SYNOPSIS
    Windows installer from a source checkout: unpacks the Python that the
    setup program also ships (Python, Qt, NumPy, pandas and Basilisk,
    built with GCC), installs spacemissionstudio into it, and makes a
    launcher and a Start Menu shortcut.

    The Windows counterpart of install.sh. It needs no Python on the
    machine, and nothing it installs holds or needs a file of Microsoft's
    Visual C++ runtime (decision WIN-3). Most users want the setup program
    from the releases page instead.

.PARAMETER Prefix
    Where to install. Default: $env:LOCALAPPDATA\spacemissionstudio

.PARAMETER Stack
    The archive with Python and Basilisk, already on disk. Default: the
    one that packaging\bundle_python.py names, downloaded. Its SHA-256 is
    checked in both cases.

.PARAMETER SpaceMissionStudioWheel
    Install this wheel instead of one built from this checkout.

.PARAMETER NoShortcut
    Skip the Start Menu shortcut.

.EXAMPLE
    .\install.ps1

.EXAMPLE
    .\install.ps1 -Prefix "C:\Tools\spacemissionstudio" -NoShortcut
#>

param(
    [string]$Prefix = "$env:LOCALAPPDATA\spacemissionstudio",
    [string]$Stack = "",
    [string]$SpaceMissionStudioWheel = "",
    [switch]$NoShortcut
)

$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ProjectDir = Split-Path -Parent $ScriptDir

# The archive and its SHA-256: the "windows" entry of PYTHON_BUILDS in bundle_python.py.
$Builds = Get-Content -Raw (Join-Path $ScriptDir "bundle_python.py")
$Entry = [regex]::Match($Builds, '(?s)"windows": \(\s*((?:"[^"]*"\s*)+),\s*"([0-9a-f]{64})"')
if (-not $Entry.Success) { throw "packaging\bundle_python.py names no Windows archive" }
$StackUrl = -join ([regex]::Matches($Entry.Groups[1].Value, '"([^"]*)"') | ForEach-Object { $_.Groups[1].Value })
$StackSha256 = $Entry.Groups[2].Value
# Basilisk is in the archive; most of the packages that it needs are not.
$Basilisk = [regex]::Match($Builds, '(?m)^BASILISK_REQUIREMENT = "([^"]+)"').Groups[1].Value
if (-not $Basilisk) { throw "packaging\bundle_python.py names no Basilisk version" }

$PythonDir = Join-Path $Prefix "python"
# A failed install removes what this run created, so a second attempt
# starts clean; a folder that was there before is left as it was.
$Created = @($PythonDir, (Join-Path $Prefix "dist"), (Join-Path $Prefix "stack.tar.gz")) | Where-Object { -not (Test-Path $_) }
trap {
    if ($Created.Count -gt 0) {
        Write-Host "Installation failed; removing what it created: $($Created -join ', ')"
        foreach ($Path in $Created) {
            if (Test-Path $Path) { Remove-Item -Recurse -Force $Path }
        }
    }
    break
}
New-Item -ItemType Directory -Force -Path $Prefix | Out-Null

if (-not $Stack) {
    $Stack = Join-Path $Prefix "stack.tar.gz"
    Write-Host "Downloading $StackUrl ..."
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    (New-Object Net.WebClient).DownloadFile($StackUrl, $Stack)
}
$Actual = (Get-FileHash $Stack -Algorithm SHA256).Hash.ToLower()
if ($Actual -ne $StackSha256) { throw "${Stack}: SHA-256 $Actual, expected $StackSha256. Nothing was installed." }

# An earlier version's Python goes first: leftover files of it would mix with the new ones.
if (Test-Path $PythonDir) { Remove-Item -Recurse -Force $PythonDir }
Write-Host "Unpacking Python and Basilisk into $PythonDir ..."
& "$env:SystemRoot\System32\tar.exe" -xzf $Stack -C $Prefix
if ($LASTEXITCODE -ne 0) { throw "tar failed (exit code $LASTEXITCODE)" }
$DownloadedStack = Join-Path $Prefix "stack.tar.gz"
if (Test-Path $DownloadedStack) { Remove-Item $DownloadedStack }
$Python = Join-Path $PythonDir "bin\python.exe"

if (-not $SpaceMissionStudioWheel) {
    Write-Host "No -SpaceMissionStudioWheel given -- building one with build_wheel.ps1 ..."
    $DistDir = Join-Path $Prefix "dist"
    & (Join-Path $ScriptDir "build_wheel.ps1") $DistDir -Python $Python
    # The newest BUILT one: "1.10.0" sorts before "1.9.0" by name.
    $SpaceMissionStudioWheel = Get-ChildItem (Join-Path $DistDir "spacemissionstudio-*.whl") |
        Sort-Object LastWriteTime -Descending |
        Select-Object -First 1 -ExpandProperty FullName
    if (-not $SpaceMissionStudioWheel) {
        throw "build_wheel.ps1 did not produce a spacemissionstudio-*.whl in $DistDir"
    }
}

Write-Host "Installing spacemissionstudio (+ gui extra) from $SpaceMissionStudioWheel ..."
# The tested dependency versions, each file checked against the SHA-256 in
# constraints-hashes.txt; the wheel with its own. The archive already has
# Qt for Python, at another version than the pinned one.
$WheelItem = Get-Item $SpaceMissionStudioWheel
$WheelUri = ([System.Uri]$WheelItem.FullName).AbsoluteUri
$WheelSha256 = (Get-FileHash $WheelItem.FullName -Algorithm SHA256).Hash.ToLower()
$RequirementFile = Join-Path $Prefix "spacemissionstudio-requirement.txt"
Set-Content -Encoding ascii -Path $RequirementFile -Value $Basilisk, "spacemissionstudio[gui] @ $WheelUri --hash=sha256:$WheelSha256"
$Pins = Join-Path $Prefix "constraints-hashes.txt"
Get-Content (Join-Path $ScriptDir "constraints-hashes.txt") | Where-Object { $_ -notmatch '^(PySide6|shiboken6)' } |
    Set-Content -Encoding ascii $Pins
& $Python -I -m pip install --quiet --only-binary=:all: --require-hashes -c $Pins -r $RequirementFile
if ($LASTEXITCODE -ne 0) {
    throw "pip install spacemissionstudio failed (exit code $LASTEXITCODE)"
}

# The app needs no network when it runs; its reference data are fetched here once.
Write-Host "Fetching SPICE kernels and other support data (one time, needs internet access) ..."
& $Python -I -c "from spacemissionstudio.engine import kernels; kernels.require_kernels()" 2>$null
if ($LASTEXITCODE -eq 0) {
    $KernelStatus = "Support data fetched: SpaceMissionStudio does not need the network again."
} else {
    $KernelStatus = "Could not fetch the support data (no internet access right now?). Run " +
        "'spacemissionstudio kernels-status' once with internet access before your first real run."
    # The installation itself is good: without this line, a caller that reads
    # $LASTEXITCODE takes the failed download for a failed installation.
    $global:LASTEXITCODE = 0
}

# One stable command that a shortcut or a PATH entry can point at.
$Launcher = Join-Path $Prefix "spacemissionstudio.bat"
@"
@echo off
"$Python" -I -m spacemissionstudio.cli %*
"@ | Set-Content -Path $Launcher -Encoding ASCII

if (-not $NoShortcut) {
    $StartMenuDir = Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs"
    New-Item -ItemType Directory -Force -Path $StartMenuDir | Out-Null
    $ShortcutPath = Join-Path $StartMenuDir "SpaceMissionStudio.lnk"
    $WshShell = New-Object -ComObject WScript.Shell
    $Shortcut = $WshShell.CreateShortcut($ShortcutPath)
    $Shortcut.TargetPath = Join-Path $PythonDir "bin\pythonw.exe"
    $Shortcut.Arguments = "-I -m spacemissionstudio.cli gui"
    $Shortcut.WorkingDirectory = $Prefix
    $Shortcut.Description = "Mission-analysis GUI built on the Basilisk astrodynamics framework"
    # The application icon as a Windows .ico (gui/icons.py, packed by
    # packaging/make_ico.py; the setup program uses the same file). A .lnk's
    # IconLocation needs an .ico/.exe/.dll, not a .png. Non-fatal: without
    # the file the shortcut keeps the launcher's own icon.
    $IconSource = Join-Path $ScriptDir "windows\spacemissionstudio.ico"
    if (Test-Path $IconSource) {
        $IconPath = Join-Path $Prefix "spacemissionstudio.ico"
        Copy-Item -Force $IconSource $IconPath
        $Shortcut.IconLocation = "$IconPath,0"
    }
    $Shortcut.Save()
    $ShortcutStatus = "Start Menu shortcut installed to $ShortcutPath"
} else {
    $ShortcutStatus = "Start Menu shortcut skipped."
}

Write-Host ""
Write-Host "Installed spacemissionstudio to $PythonDir"
Write-Host $ShortcutStatus
Write-Host $KernelStatus
Write-Host ""
Write-Host "Launch it with: $Launcher gui"
