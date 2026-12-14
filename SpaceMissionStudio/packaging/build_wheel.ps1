<#
.SYNOPSIS
    Builds spacemissionstudio's own wheel + sdist -- the Basilisk-independent
    part of packaging. Windows/PowerShell counterpart of build_wheel.sh;
    see that script's own header comment for the two real bugs already
    found and fixed on the Linux side, both of which apply here unchanged
    since they're about setuptools/`python -m build`, not the shell:

      1. spacemissionstudio/scenarios/*.json (data with no __init__.py) needs
         pyproject.toml's [tool.setuptools.package-data] entry, or it's
         silently missing from the built wheel.
      2. `python -m build`'s own temp ./build/ output directory (gitignored)
         shadows the installed `build` package on the next Python process
         if left behind (`python` inserts the current directory at the
         front of sys.path for both `-c` and `-m`) -- this script cleans
         it first, same as build_wheel.sh.

    NOT independently run against a real Windows machine in this project's
    development sandbox (Linux-only, no Windows environment available
    here) -- written against documented, standard `python -m build`/pip
    behavior and this same logic already verified on the Linux side, but
    flagged here rather than claimed as verified. Please report any
    issues building on a real Windows 11 machine.

.PARAMETER DistDir
    Output directory for the built wheel + sdist. Default: <project root>\dist
#>

param(
    [string]$DistDir = ""
)

$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ProjectDir = Split-Path -Parent $ScriptDir
if (-not $DistDir) {
    $DistDir = Join-Path $ProjectDir "dist"
}

Set-Location $ProjectDir

$BuildDir = Join-Path $ProjectDir "build"
if (Test-Path $BuildDir) {
    Remove-Item -Recurse -Force $BuildDir
}

# The build tools come pinned and hash-checked (constraints-build-hashes.txt,
# audit 2026-12 BLD-06) into a private environment, and the build runs
# there without isolation: the release is built with exactly these
# setuptools and build versions.
$ToolsDir = Join-Path ([System.IO.Path]::GetTempPath()) ("sms-build-tools-" + [guid]::NewGuid())
try {
    python -m venv (Join-Path $ToolsDir "venv")
    if ($LASTEXITCODE -ne 0) {
        throw "python -m venv failed (exit code $LASTEXITCODE)"
    }
    $ToolsPython = Join-Path $ToolsDir "venv\Scripts\python.exe"
    & $ToolsPython -m pip install --quiet --disable-pip-version-check --require-hashes --only-binary :all: `
        --no-deps -r (Join-Path $ScriptDir "constraints-build-hashes.txt")
    if ($LASTEXITCODE -ne 0) {
        throw "installing the pinned build tools failed (exit code $LASTEXITCODE)"
    }

    Write-Host "Building spacemissionstudio wheel + sdist into $DistDir ..."
    & $ToolsPython -m build --no-isolation --wheel --sdist --outdir $DistDir
    if ($LASTEXITCODE -ne 0) {
        throw "python -m build failed (exit code $LASTEXITCODE)"
    }
} finally {
    if (Test-Path $ToolsDir) {
        Remove-Item -Recurse -Force $ToolsDir
    }
}

Write-Host ""
Write-Host "Built:"
Get-ChildItem (Join-Path $DistDir "spacemissionstudio-*") | ForEach-Object { Write-Host $_.Name }
# Release checksums (security_analysis.md S-07), in sha256sum's format.
Get-ChildItem (Join-Path $DistDir "spacemissionstudio-*") | ForEach-Object {
    "{0}  {1}" -f (Get-FileHash $_.FullName -Algorithm SHA256).Hash.ToLower(), $_.Name
} | Set-Content -Encoding ascii (Join-Path $DistDir "SHA256SUMS")
Write-Host "Checksums: $(Join-Path $DistDir 'SHA256SUMS')"
