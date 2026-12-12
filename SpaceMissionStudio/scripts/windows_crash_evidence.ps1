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
#   output and Qt's fatal message (tests/crash_evidence.py);
# - SMS_PROCDUMP: Sysinternals ProcDump, downloaded from Microsoft and
#   used only with a valid Microsoft signature. Each pytest process
#   attaches it to itself and gets a dump of an unhandled exception or a
#   fail-fast (Windows Error Reporting keeps none on the hosted runner,
#   decision K44-3);
# - no crash dialog waits for a click.
#
# Then a deliberate fail-fast must leave a dump. If it does not, the
# script fails, and with it the job: a crash would leave no native stack.
$ErrorActionPreference = "Stop"

$evidence = Join-Path (Get-Location) "crash-evidence"
New-Item -ItemType Directory -Force -Path $evidence | Out-Null
"SMS_CRASH_EVIDENCE_DIR=$evidence" | Out-File -FilePath $env:GITHUB_ENV -Append -Encoding utf8
New-ItemProperty -Path "HKLM:\SOFTWARE\Microsoft\Windows\Windows Error Reporting" -Name DontShowUI `
    -PropertyType DWord -Value 1 -Force | Out-Null

$tools = Join-Path $env:RUNNER_TEMP "procdump"
New-Item -ItemType Directory -Force -Path $tools | Out-Null
$zip = Join-Path $tools "Procdump.zip"
python scripts/retry_download.py -- curl.exe -fsSL -o "$zip" https://download.sysinternals.com/files/Procdump.zip
if ($LASTEXITCODE -ne 0) { throw "ProcDump download failed" }
Expand-Archive -Path $zip -DestinationPath $tools -Force
$procdump = Join-Path $tools "procdump64.exe"
$signature = Get-AuthenticodeSignature -FilePath $procdump
if ($signature.Status -ne "Valid" -or $signature.SignerCertificate.Subject -notmatch "O=Microsoft Corporation") {
    throw "ProcDump's signature is not a valid Microsoft one: $($signature.Status) $($signature.SignerCertificate.Subject)"
}
Write-Output "ProcDump $((Get-Item $procdump).VersionInfo.FileVersion), signed by $($signature.SignerCertificate.Subject)"
"SMS_PROCDUMP=$procdump" | Out-File -FilePath $env:GITHUB_ENV -Append -Encoding utf8

# Self-check: a deliberate fail-fast (as Qt's qFatal ends a process on
# Windows) must leave a dump; the dump is then deleted.
$env:SMS_PROCDUMP = $procdump
python tests/crash_evidence.py self-check (Join-Path $env:RUNNER_TEMP "dump-self-check")
if ($LASTEXITCODE -ne 0) { throw "no dump written: a crashed test worker would leave no native stack" }
