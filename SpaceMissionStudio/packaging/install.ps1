<#
.SYNOPSIS
    End-user Windows installer: creates a private virtualenv, installs
    spacemissionstudio (+ the 'gui' extra) into it, installs a vendored
    Basilisk wheel into the SAME venv if one is given, and drops a
    launcher + Start Menu shortcut.

    Windows/PowerShell counterpart of install.sh -- see that script's own
    header comment for the full design rationale (the "vendor a prebuilt
    Basilisk wheel pinned to a specific release/commit" install path, and
    why the spacemissionstudio-only path is fully supported/tested while the
    +Basilisk-wheel path is ordinary, non-spacemissionstudio-specific `pip`
    behavior). Most users on either platform can also just follow the
    main README's "Getting started" section directly (`python -m venv`,
    `pip install "bsk[all]"`, `pip install -e ".[dev,gui]"`) -- this
    script exists for a one-command install of a BUILT wheel, matching
    install.sh's role on Linux.

    NOT independently run against a real Windows 11 machine in this
    project's development sandbox (Linux-only, no Windows environment
    available here) -- written against documented, standard PowerShell/
    venv/pip/WScript.Shell behavior and install.sh's own already-verified
    logic (same structure, same flags, same fallback messages), but
    flagged here rather than claimed as verified end-to-end. Please
    report any issues running this on a real Windows 11 machine.

.PARAMETER Prefix
    Where to create the venv. Default: $env:LOCALAPPDATA\spacemissionstudio

.PARAMETER Python
    The Python to make the venv with: 3.14 or later (default: `py -3.14`
    if the Python launcher has it, else `python`). Checked before anything
    is installed.

.PARAMETER BasiliskWheel
    Path or URL to a prebuilt Basilisk wheel to vendor into the venv.
    Omit this and the script installs spacemissionstudio only, with a clear
    note that Run/Check Kernels/Monte Carlo won't work until a Basilisk
    build is added to the venv some other way.

.PARAMETER SpaceMissionStudioWheel
    Install this local wheel instead of building/fetching one (defaults
    to running build_wheel.ps1 next to this script).

.PARAMETER NoShortcut
    Skip creating a Start Menu shortcut.

.EXAMPLE
    .\install.ps1 -BasiliskWheel "bsk[all]==2.12.0"

.EXAMPLE
    .\install.ps1 -Prefix "C:\Tools\spacemissionstudio" -NoShortcut
#>

param(
    [string]$Prefix = "$env:LOCALAPPDATA\spacemissionstudio",
    [string]$Python = "",
    [string]$BasiliskWheel = "",
    [string]$SpaceMissionStudioWheel = "",
    [switch]$NoShortcut
)

$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ProjectDir = Split-Path -Parent $ScriptDir

# The Python first (audit 2026-12 BLD-04): before, a too-old Python built
# the wheel and the venv and only then stopped in pip, leaving both behind.
# The minimum is pyproject.toml's requires-python.
$MinPython = "3.14"
$Match = Select-String -Path (Join-Path $ProjectDir "pyproject.toml") -Pattern '^requires-python = ">=([0-9.]+)"$'
if ($Match) {
    $MinPython = $Match.Matches[0].Groups[1].Value
}
$PythonArgs = @()
if (-not $Python) {
    $Python = "python"
    if (Get-Command py -ErrorAction SilentlyContinue) {
        & py "-$MinPython" -c "pass" 2>$null
        if ($LASTEXITCODE -eq 0) {
            $Python = "py"
            $PythonArgs = @("-$MinPython")
        }
    }
}
if (-not (Get-Command $Python -ErrorAction SilentlyContinue)) {
    throw "$Python not found. SpaceMissionStudio needs Python $MinPython or later: install it and pass it with -Python PATH."
}
$Found = & $Python @PythonArgs -c "import sys; print(sys.version.split()[0])"
$MinParts = $MinPython.Split(".") | ForEach-Object { [int]$_ }
& $Python @PythonArgs -c "import sys; sys.exit(0 if sys.version_info >= ($($MinParts -join ',')) else 1)"
if ($LASTEXITCODE -ne 0) {
    throw ("$Python is Python $Found; SpaceMissionStudio needs Python $MinPython or later. Install Python " +
        "$MinPython and run again with -Python PATH, or use the setup program from the releases page, " +
        "which brings its own Python. Nothing was installed.")
}

$VenvDir = Join-Path $Prefix "venv"
# A failed install removes what this run created (the venv, the built
# wheel), so a second attempt starts clean; a folder that was there before
# is left as it was.
$Created = @()
if (-not (Test-Path $VenvDir)) { $Created += $VenvDir }
if (-not (Test-Path (Join-Path $Prefix "dist"))) { $Created += (Join-Path $Prefix "dist") }
trap {
    if ($Created.Count -gt 0) {
        Write-Host "Installation failed; removing what it created: $($Created -join ', ')"
        foreach ($Path in $Created) {
            if (Test-Path $Path) { Remove-Item -Recurse -Force $Path }
        }
    }
    break
}

Write-Host "Creating virtualenv at $VenvDir with Python $Found ..."
& $Python @PythonArgs -m venv $VenvDir
if ($LASTEXITCODE -ne 0) {
    throw "python -m venv failed (exit code $LASTEXITCODE)"
}

$VenvPython = Join-Path $VenvDir "Scripts\python.exe"
& $VenvPython -m pip install --quiet --upgrade pip
if ($LASTEXITCODE -ne 0) {
    throw "pip upgrade failed (exit code $LASTEXITCODE)"
}

if (-not $SpaceMissionStudioWheel) {
    Write-Host "No -SpaceMissionStudioWheel given -- building one with build_wheel.ps1 ..."
    $DistDir = Join-Path $Prefix "dist"
    & (Join-Path $ScriptDir "build_wheel.ps1") $DistDir
    # Newest-BUILT, not lexicographically-last -- same reasoning as
    # install.sh's own comment: re-running this script against the same
    # -Prefix after a version bump would otherwise leave old and new
    # wheels side by side, and a plain name sort ("spacemissionstudio-1.10.0"
    # sorting before "spacemissionstudio-1.9.0") would silently pick the OLDER
    # one. Sort by LastWriteTime instead.
    $SpaceMissionStudioWheel = Get-ChildItem (Join-Path $DistDir "spacemissionstudio-*.whl") |
        Sort-Object LastWriteTime -Descending |
        Select-Object -First 1 -ExpandProperty FullName
    if (-not $SpaceMissionStudioWheel) {
        throw "build_wheel.ps1 did not produce a spacemissionstudio-*.whl in $DistDir"
    }
}

Write-Host "Installing spacemissionstudio (+ gui extra) from $SpaceMissionStudioWheel ..."
# The tested dependency versions, each file checked against the SHA-256
# recorded in constraints-hashes.txt (audit M14; packaging/README.md,
# "Pinned and hash-checked dependencies"); the wheel with its own SHA-256.
$WheelItem = Get-Item $SpaceMissionStudioWheel
$WheelUri = ([System.Uri]$WheelItem.FullName).AbsoluteUri
$WheelSha256 = (Get-FileHash $WheelItem.FullName -Algorithm SHA256).Hash.ToLower()
$RequirementFile = Join-Path $Prefix "spacemissionstudio-requirement.txt"
Set-Content -Encoding ascii -Path $RequirementFile -Value "spacemissionstudio[gui] @ $WheelUri --hash=sha256:$WheelSha256"
& $VenvPython -m pip install --quiet --require-hashes -c (Join-Path $ScriptDir "constraints-hashes.txt") -r $RequirementFile
if ($LASTEXITCODE -ne 0) {
    throw "pip install spacemissionstudio failed (exit code $LASTEXITCODE)"
}

if ($BasiliskWheel) {
    Write-Host "Installing vendored Basilisk wheel from $BasiliskWheel ..."
    # Basilisk's own dependencies at the tested versions (constraints.txt,
    # audit M14), but not its bsk pins, so any Basilisk wheel is accepted.
    # Not hash-checked: a wheel you supply is your own build.
    $DepsConstraints = Join-Path $Prefix "constraints-without-bsk.txt"
    Get-Content (Join-Path $ScriptDir "constraints.txt") | Where-Object { $_ -notmatch '^bsk' } | Set-Content -Encoding utf8 $DepsConstraints
    & $VenvPython -m pip install --quiet -c $DepsConstraints $BasiliskWheel
    if ($LASTEXITCODE -ne 0) {
        throw "pip install '$BasiliskWheel' failed (exit code $LASTEXITCODE)"
    }
    $BasiliskStatus = "Basilisk was installed into this venv from: $BasiliskWheel"

    # SpaceMissionStudio never accesses the network at runtime (real user
    # requirement: "the app must be completely closed off and offline,
    # only exception is the installation process") -- this is that one
    # exception. See install.sh's own matching comment for the full
    # reasoning; same non-fatal treatment here, since this script's own
    # Basilisk wheel is itself optional.
    Write-Host "Pre-fetching SPICE kernels and other support data (one-time, needs internet access) ..."
    & $VenvPython -c "
from spacemissionstudio.engine import kernels
kernels.require_kernels()
" 2>$null
    if ($LASTEXITCODE -eq 0) {
        $KernelStatus = "Support data pre-fetched -- SpaceMissionStudio will not need network access again."
    } else {
        $KernelStatus = "Could not pre-fetch support data (no internet access right now?) -- run " +
            "'spacemissionstudio kernels-status' once WITH internet access before your first real run."
        # The installation itself is good: without this line, a caller that reads
        # $LASTEXITCODE takes the failed download for a failed installation.
        $global:LASTEXITCODE = 0
    }
} else {
    $BasiliskStatus = "No Basilisk wheel was provided (-BasiliskWheel) -- 'spacemissionstudio validate' and the " +
        "GUI will open, but Run/Check Kernels/Monte Carlo need a Basilisk build on this venv's " +
        "PYTHONPATH. Re-run this script with -BasiliskWheel, or 'pip install' one into " +
        "$VenvDir yourself, once you have one."
    $KernelStatus = ""
}

# spacemissionstudio.exe already exists in $VenvDir\Scripts (pip installs the
# [project.scripts] entry point there automatically), but this thin
# launcher matches install.sh's own launcher role: a single stable path
# outside the venv that a Start Menu shortcut/PATH entry can point at
# without the caller needing to know venv internals.
$Launcher = Join-Path $Prefix "spacemissionstudio.bat"
$VenvSpaceMissionStudioExe = Join-Path $VenvDir "Scripts\spacemissionstudio.exe"
@"
@echo off
"$VenvSpaceMissionStudioExe" %*
"@ | Set-Content -Path $Launcher -Encoding ASCII

if (-not $NoShortcut) {
    $StartMenuDir = Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs"
    New-Item -ItemType Directory -Force -Path $StartMenuDir | Out-Null
    $ShortcutPath = Join-Path $StartMenuDir "SpaceMissionStudio.lnk"
    $WshShell = New-Object -ComObject WScript.Shell
    $Shortcut = $WshShell.CreateShortcut($ShortcutPath)
    $Shortcut.TargetPath = $Launcher
    $Shortcut.Arguments = "gui"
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
Write-Host "Installed spacemissionstudio to $VenvDir"
Write-Host $ShortcutStatus
Write-Host $BasiliskStatus
if ($KernelStatus) {
    Write-Host $KernelStatus
}
Write-Host ""
Write-Host "Launch it with: $Launcher gui"
Write-Host "(or: $VenvDir\Scripts\Activate.ps1 ; spacemissionstudio gui)"
