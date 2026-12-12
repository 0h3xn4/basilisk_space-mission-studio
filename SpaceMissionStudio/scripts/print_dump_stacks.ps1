#
#  SpaceMissionStudio
#
#  Licensor: 0h3xn4 (https://github.com/0h3xn4)
#
#  Licensed under the EUPL
#
#  SPDX-License-Identifier: EUPL-1.2
#
#  The European Union Public Licence v. 1.2 is in the files LICENSE
#  (English) and LICENSE.de (German) of the SpaceMissionStudio folder and
#  of every package. Third-party components, each under its own licence,
#  are listed in THIRD_PARTY_NOTICES.
#
# Prints the native stacks of each crash dump in a folder (default
# crash-evidence/), with cdb from the Windows SDK and Microsoft's symbol
# server (Qt and Python show their exported names only), on a Windows CI
# runner (SRelD K-44, audit CQ-01):
#
#     pwsh scripts/print_dump_stacks.ps1 crash-evidence
#
# Exits 0 when there is no dump, so it can run after every test step.
param([string]$Folder = "crash-evidence")

$dumps = @(Get-ChildItem -Path $Folder -Filter "*.dmp" -ErrorAction SilentlyContinue)
if ($dumps.Count -eq 0) { Write-Output "No crash dump."; exit 0 }
$cdb = Join-Path ${env:ProgramFiles(x86)} "Windows Kits\10\Debuggers\x64\cdb.exe"
if (-not (Test-Path $cdb)) {
    Write-Output "::warning::cdb.exe not found; the dumps are in the crash-evidence artifact"
    exit 0
}
$symbols = "srv*$(Join-Path $env:RUNNER_TEMP 'symbols')*https://msdl.microsoft.com/download/symbols"
foreach ($dump in $dumps) {
    Write-Output "::group::Native stacks from $($dump.Name) ($($dump.Length) bytes)"
    & $cdb -z $dump.FullName -y $symbols -c ".exr -1; .ecxr; kn 60; !analyze -v; ~*kn 30; q" 2>&1 |
        Select-Object -Last 2500
    Write-Output "::endgroup::"
}
exit 0
