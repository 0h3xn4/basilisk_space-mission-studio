; SpaceMissionStudio Windows installer -- Inno Setup script.
;
; A setup wizard: Welcome -> License -> Disclaimer -> install location -> Install, then a
; Start Menu (and optional Desktop) shortcut that starts the GUI.
;
; Self-contained: the setup program carries a private CPython 3.14 with
; Basilisk, SpaceMissionStudio and every Python package installed, plus the
; support data (SPICE kernels, magnetic field model) and the Earth
; orientation files -- the folder packaging/bundle_python.py builds. All of
; it is compiled with GCC: no file of Microsoft's Visual C++ runtime is in
; it or needed (decision WIN-3, packaging/windows/gcc/README.md). Installing needs no Python on the
; machine and no internet. Data whose redistribution terms are unclear
; (two gravity fields, the albedo maps, the atmosphere tables, the space
; weather files) are left out; the app fetches them on first start, with
; the user's consent (audit Q-02, docs/legal/DATA_TERMS.md). The PDF editions of the
; documents (docs\pdf\SMS-*.pdf) go to {app}\docs, with a Start Menu
; shortcut to that folder (decision PDF-29).
;
; Building this installer (on Windows, with Inno Setup 6,
; https://jrsoftware.org/isinfo.php; ISCC.exe on PATH), from SpaceMissionStudio\:
;
;   1. Build SpaceMissionStudio's wheel:
;        powershell -File packaging\build_wheel.ps1 packaging\windows\dist
;   2. Build the bundled Python into packaging\windows\python\ (needs
;      Python 3.14 or later to run the script, and internet access):
;        python packaging\bundle_python.py --platform windows --dest packaging\windows\python ^
;            --wheel packaging\windows\dist\spacemissionstudio-<version>-py3-none-any.whl
;   3. Compile this script:
;        ISCC packaging\windows\spacemissionstudio.iss
;      -> packaging\windows\Output\spacemissionstudio-<version>-setup.exe
;
; Verification: .github/workflows/spacemissionstudio-release.yml and
; spacemissionstudio-windows-installer.yml build it on a Windows runner,
; install it silently and run the installed tool; packaging/README.md
; records the results. The wizard has not been clicked through by hand on
; a real Windows 10/11 machine.

#define MyAppName "SpaceMissionStudio"
#define MyAppVersion "2.39.0"
#define MyAppPublisher "SpaceMissionStudio contributors"
; This app's own repository: its issues are where users get support
; (audit 2026-12 BLD-11; it pointed at upstream Basilisk, which does not
; support this app).
#define MyAppURL "https://github.com/0h3xn4/basilisk_space-mission-studio"
#define MySupportURL "https://github.com/0h3xn4/basilisk_space-mission-studio/issues"
; The bundled Python folder; CI passes a short path (ISCC /DPythonDir=...)
; to stay clear of Windows' 260-character path limit while building.
#ifndef PythonDir
  #define PythonDir "python"
#endif
; The C compiler of firmware in the loop (packaging\bundle_zig.py, slice
; FIL-22); CI passes a short path too (ISCC /DZigDir=...).
#ifndef ZigDir
  #define ZigDir "zig"
#endif
; The committed PDF editions (scripts/build_pdf_docs.py --list names them;
; the release workflow checks the installed set with packaging/pdf_editions.py).
#ifndef PdfDir
  #define PdfDir "..\..\docs\pdf"
#endif

[Setup]
; A fixed, random GUID identifying this application across upgrades --
; do not reuse for a different app. Regenerated for the missionStudio ->
; SpaceMissionStudio rename (the original was
; {B96F3E9D-6C0B-4C61-9C1E-8B9E3E5B6F7A}) -- this is a new application
; identity, not an in-place upgrade of the old one, since no end user has
; ever installed the old missionStudio build via this installer (it was
; never run on a real Windows machine -- see this file's own header
; comment).
AppId={{D9A6194C-1034-4A25-946A-689B2B13E86D}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MySupportURL}
; Installs under the current user's local app data by default -- no admin
; rights/UAC prompt needed, matching install.ps1's own default
; ($env:LOCALAPPDATA\spacemissionstudio) and philosophy (a per-user tool, not
; a system-wide one).
DefaultDirName={localappdata}\SpaceMissionStudio
DefaultGroupName=SpaceMissionStudio
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
LicenseFile=..\..\LICENSE
; The owner's approved sentences (spacemissionstudio/legal.py, DISCLAIMER), after the licence.
InfoBeforeFile=disclaimer.txt
OutputDir=Output
OutputBaseFilename=spacemissionstudio-{#MyAppVersion}-setup
; About 1.5 GB of files (Qt WebEngine, Basilisk, de430.bsp): LZMA2 in a
; separate process with several block threads keeps the build time down.
Compression=lzma2/max
SolidCompression=yes
LZMAUseSeparateProcess=yes
LZMANumBlockThreads=4
WizardStyle=modern
; The application icon (gui/icons.py, packed by packaging/make_ico.py) for
; the setup program, its shortcuts and its entry under Apps.
SetupIconFile=spacemissionstudio.ico
UninstallDisplayIcon={app}\spacemissionstudio.ico
; Basilisk publishes wheels for Windows 10/11 (x86_64) specifically (see
; ../../docs/source/Install.rst's "Prebuilt wheel availability" table) --
; this installer targets the same.
MinVersion=10.0
; Explorer reads the "Open with" entry below without a sign-in again.
ChangesAssociations=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a &desktop shortcut"; GroupDescription: "Additional shortcuts:"; Flags: unchecked

[Files]
; The bundled Python (packaging\bundle_python.py), copied as it is.
Source: "{#PythonDir}\*"; DestDir: "{app}\python"; Flags: ignoreversion recursesubdirs createallsubdirs
; The C compiler, found by the app at {app}\compiler\zig\zig.exe.
Source: "{#ZigDir}\*"; DestDir: "{app}\compiler\zig"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "spacemissionstudio.ico"; DestDir: "{app}"; Flags: ignoreversion
; The PDF editions of the documents (decision PDF-29).
Source: "{#PdfDir}\SMS-*.pdf"; DestDir: "{app}\docs"; Flags: ignoreversion

[InstallDelete]
; A fresh copy on every install or upgrade, and what setups up to 1.1.0
; left: a virtual environment built at install time, the wheel, the
; bootstrap script and the constraints file.
Type: filesandordirs; Name: "{app}\python"
Type: filesandordirs; Name: "{app}\compiler"
; Only this release's PDF editions: none of an older set is left.
Type: filesandordirs; Name: "{app}\docs"
Type: filesandordirs; Name: "{app}\venv"
Type: filesandordirs; Name: "{app}\dist"
Type: files; Name: "{app}\bootstrap_env.ps1"
Type: files; Name: "{app}\constraints.txt"

[Icons]
; pythonw.exe, the windowless interpreter, so no console window opens;
; -I isolates it from any PYTHONPATH or user site-packages.
Name: "{group}\SpaceMissionStudio"; Filename: "{app}\python\bin\pythonw.exe"; Parameters: "-I -m spacemissionstudio.cli gui"; WorkingDir: "{app}"; IconFilename: "{app}\spacemissionstudio.ico"
; The folder of the PDF editions, opened in Explorer.
Name: "{group}\SpaceMissionStudio Documents (PDF)"; Filename: "{app}\docs"
Name: "{group}\Uninstall SpaceMissionStudio"; Filename: "{uninstallexe}"
Name: "{autodesktop}\SpaceMissionStudio"; Filename: "{app}\python\bin\pythonw.exe"; Parameters: "-I -m spacemissionstudio.cli gui"; WorkingDir: "{app}"; IconFilename: "{app}\spacemissionstudio.ico"; Tasks: desktopicon

[Registry]
; "Open with > SpaceMissionStudio" for scenario files (.json), for this
; user only (audit 2026-12 X-01). The app is offered, not made the default
; for every .json file: the user chooses it in Explorer. Removed on
; uninstall.
Root: HKCU; Subkey: "Software\Classes\SpaceMissionStudio.Scenario"; ValueType: string; ValueName: ""; ValueData: "SpaceMissionStudio scenario"; Flags: uninsdeletekey
Root: HKCU; Subkey: "Software\Classes\SpaceMissionStudio.Scenario\DefaultIcon"; ValueType: string; ValueName: ""; ValueData: "{app}\spacemissionstudio.ico"
Root: HKCU; Subkey: "Software\Classes\SpaceMissionStudio.Scenario\shell\open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\python\bin\pythonw.exe"" -I -m spacemissionstudio.cli gui ""%1"""
Root: HKCU; Subkey: "Software\Classes\.json\OpenWithProgids"; ValueType: string; ValueName: "SpaceMissionStudio.Scenario"; ValueData: ""; Flags: uninsdeletevalue

[Run]
; Bytecode for the folder chosen here, so tracebacks name the installed
; files rather than the build machine's (the setup program does not know
; the folder when it is built). Unchecked hashes: valid whatever times the
; files get. Nothing is downloaded.
Filename: "{app}\python\bin\python.exe"; Parameters: "-I -m compileall -q -f -j 0 -x \.tmpl\.py$ --invalidation-mode unchecked-hash ""{app}\python"""; StatusMsg: "Preparing the Python files..."; Flags: runhidden waituntilterminated
; The Earth orientation files' manifest records absolute paths; point
; them at the folder chosen here (the .deb gets this at build time,
; packaging\bundle_python.py's relocate_earth_orientation).
Filename: "{app}\python\bin\python.exe"; Parameters: "-I -c ""import json, pathlib, sys; d = pathlib.Path(sys.prefix, 'share', 'spacemissionstudio', 'earth_orientation'); m = d / 'manifest.json'; e = json.loads(m.read_text(encoding='utf-8')); m.write_text(json.dumps([dict(k, path=str(d / pathlib.Path(k['path']).name)) for k in e], indent=2), encoding='utf-8')"""; StatusMsg: "Preparing the Python files..."; Flags: runhidden waituntilterminated
Filename: "{app}\python\bin\pythonw.exe"; Parameters: "-I -m spacemissionstudio.cli gui"; WorkingDir: "{app}"; Description: "Launch SpaceMissionStudio now"; Flags: postinstall skipifsilent nowait unchecked

[UninstallDelete]
; Bytecode written by the step above is not in [Files]; zig's cache is
; outside {app} (fil.compilers.zig_cache_dir).
Type: filesandordirs; Name: "{app}\python"
