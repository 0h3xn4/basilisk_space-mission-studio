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
# Prints the native stacks that tests/crash_debugger.py wrote for each
# crashed test process, from a folder (default crash-evidence/), on a
# Windows CI runner (SRelD K-44, audit CQ-01):
#
#     pwsh scripts/print_native_stacks.ps1 crash-evidence
#
# Exits 0 when there are none, so it can run after every test step.
param([string]$Folder = "crash-evidence")

$logs = @(Get-ChildItem -Path $Folder -Filter "*.native.log" -ErrorAction SilentlyContinue)
if ($logs.Count -eq 0) { Write-Output "No test process crashed."; exit 0 }
foreach ($log in $logs) {
    Write-Output "::group::Native stacks from $($log.Name)"
    Get-Content $log.FullName
    Write-Output "::endgroup::"
}
exit 0
