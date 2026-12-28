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
# Sets up the crash evidence of test processes on a Windows CI runner
# (SRelD K-44, audit CQ-01), from SpaceMissionStudio/:
#
#     pwsh scripts/windows_crash_evidence.ps1
#
# - SMS_CRASH_EVIDENCE_DIR (for the later steps): crash-evidence/, where
#   each pytest process writes the order of its tests, faulthandler's
#   output and Qt's fatal message (tests/crash_evidence.py), and where
#   tests/crash_debugger.py writes its native stacks when it crashes;
# - no crash dialog waits for a click.
#
# Then a deliberate fail-fast must leave its native stack. If it does not,
# the script fails, and with it the job. Nothing is downloaded.
$ErrorActionPreference = "Stop"

$evidence = Join-Path (Get-Location) "crash-evidence"
New-Item -ItemType Directory -Force -Path $evidence | Out-Null
"SMS_CRASH_EVIDENCE_DIR=$evidence" | Out-File -FilePath $env:GITHUB_ENV -Append -Encoding utf8
New-ItemProperty -Path "HKLM:\SOFTWARE\Microsoft\Windows\Windows Error Reporting" -Name DontShowUI `
    -PropertyType DWord -Value 1 -Force | Out-Null

python tests/crash_evidence.py self-check (Join-Path $env:RUNNER_TEMP "crash-self-check")
if ($LASTEXITCODE -ne 0) { throw "a crashed test worker would leave no native stack" }
