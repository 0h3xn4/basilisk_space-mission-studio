# SpaceMissionStudio: Software Release Document (SRelD)

DRD: ECSS-E-ST-40C Annex G
Document: SMS-SRelD, issue 106, 2027-01-02. Remediation R14.

**Status:** release **2.41.0**, published 2027-01-02 (08:49 UTC) for Linux
and Windows, tag `spacemissionstudio-v2.41.0` on `b747d85`. 2.41.0 is a
minor release: it adds features.

It holds the comparison with other programs. The app now writes a complete
flight software in C, which template 58 flies. New settings change how the app
works.

**Six corrections change results.** The comparison found the faults:
- the gravity constants of Jupiter, Mercury, Mars and Venus (K-79);
- a Lambert transfer with whole turns (K-80);
- the heights of the US Standard Atmosphere 1976 (K-81);
- the Sun in the eclipses of an imported orbit and in a thermal case at a
  beta angle (K-82);
- the planner's windows of a target (K-83).

`docs/changes.md` has each change, and the owner accepted them on 2027-01-01. No other run
changes.

The scenario file stays at schema version 49, so 2.38.0, 2.39.0 and 2.40.0
open a file saved with 2.41.0. 2.37.0 and earlier do not. A spacecraft's budgets
section stays at its own version 4, and its thermal section at its own
version 12. The record of this release is in section 8, with those of the
earlier releases. The change record lists every release.

## Change record

The releases that this document has described, newest first. Section 8
has the record of each.

| Release | Published |
|---|---|
| 2.41.0 | 2027-01-02 (08:49 UTC) |
| 2.40.0 | 2027-01-01 (22:20 UTC) |
| 2.39.0 | 2026-12-31 (10:50 UTC) |
| 2.38.0 | 2026-12-30 (18:58 UTC) |
| 2.37.0 | 2026-12-30 (04:25 UTC) |
| 2.36.0 | 2026-12-29 (08:36 UTC) |
| 2.35.0 | 2026-12-28 (08:38 UTC) |
| 2.34.0 | 2026-12-27 (03:28 UTC); the Windows setup program at 23:47 UTC |
| 2.33.0 | 2026-12-26 (22:27 UTC) |
| 2.32.0 | 2026-12-26 (14:00 UTC) |
| 2.31.0 | 2026-12-25 (13:10 UTC) |
| 2.30.0 | 2026-12-19 (22:44 UTC) |
| 2.29.0 | 2026-12-18 (16:37 UTC) |
| 2.28.0 | 2026-12-17 (04:17 UTC) |
| 2.27.0 | 2026-12-16 (08:33 UTC) |
| 2.26.0 | 2026-12-15 (11:27 UTC) |
| 2.25.0 | Never (prepared 2026-12-11; released in 2.26.0) |
| 2.24.0 | 2026-12-09 (11:34 UTC) |
| 2.23.0 | 2026-12-08 (23:08 UTC) |
| 2.22.0 | 2026-12-08 (17:15 UTC) |
| 2.21.0 | 2026-12-08 (01:42 UTC) |
| 2.20.0 | 2026-12-07 (00:51 UTC) |
| 2.19.0 | 2026-12-01 (19:18 UTC) |
| 2.18.0 | 2026-11-30 (11:57 UTC) |
| 2.17.0 | 2026-11-30 (02:52 UTC) |
| 2.16.0 | 2026-11-25 (00:15 UTC) |
| 2.15.0 | 2026-11-24 (00:38 UTC) |
| 2.14.2 | 2026-11-23 (11:13 UTC) |
| 2.14.1 | 2026-11-23 (02:20 UTC) |
| 2.14.0 | 2026-11-22 (20:07 UTC) |
| 2.13.1 | 2026-11-20 (16:50 UTC) |
| 2.13.0 | 2026-11-20 (02:02 UTC) |
| 2.12.0 | 2026-11-18 (09:01 UTC) |
| 2.11.0 | 2026-11-17 (17:54 UTC) |
| 2.10.0 | 2026-11-17 (10:37 UTC) |
| 2.9.0 | 2026-11-16 (19:03 UTC) |
| 2.8.0 | 2026-11-16 (00:35 UTC) |
| 2.7.0 | 2026-11-11 (18:25 UTC) |
| 2.6.0 | 2026-11-10 (06:51 UTC) |
| 2.5.0 | 2026-11-08 (19:29 UTC) |
| 2.4.0 | 2026-11-05 (20:58 UTC) |
| 2.3.0 | 2026-11-05 (16:17 UTC) |
| 2.2.0 | 2026-11-05 (08:55 UTC) |
| 2.1.1 | 2026-11-04 (19:58 UTC) |
| 2.1.0 | 2026-11-04 (14:57 UTC) |
| 2.0.0 | 2026-11-03 (12:30 UTC) |
| 1.3.1 | 2026-10-27 (06:05 UTC) |
| 1.3.0 | 2026-10-26 (11:55 UTC) |
| 1.2.0 | 2026-10-21 (17:20 UTC) |
| 1.1.1 | 2026-10-21 |
| 1.1.0 | 2026-10-20 |

## 1 Introduction (G.2.1<1>)

This SRelD describes release 2.41.0 of SpaceMissionStudio in
`0h3xn4/basilisk_space-mission-studio`. It says what the release
contains, what changed since 2.40.0 (commit `5fed5df`), what is known to
be wrong, and how to use it.

## 2 Applicable and reference documents (G.2.1<2>)

| Ref. | Document |
|---|---|
| RD1 | `HISTORY.md`: the change log, with an entry per change |
| RD2 | SVR (`SVR.md`): the verification and validation results of this release |
| RD3 | SRF (`SRF.md`): the reused software baseline |
| RD4 | `compliance/deviations.md`, `compliance/human_actions.md` |
| RD5 | SUM (`SUM.md`) |

## 3 Terms, definitions and abbreviated terms (G.2.1<3>)

| Term | Meaning |
|---|---|
| SPR | Software problem report: here, a known open problem listed in 5.2 (no SPR system exists yet, H05) |
| SW&D | Software waiver and deviation: the deviations D-01 to D-13 |

## 4 Software release overview (G.2.1<4>)

| Item | Value |
|---|---|
| Configuration item | SpaceMissionStudio (`SpaceMissionStudio/` in the repository) |
| Baseline | `develop` after the 2.41.0 release pull request #696: the changes since the 2.40.0 tag, #690 to #695 (the comparison with other programs and its corrections (#690), the watch over the Linux test workers (#691), the record of the 2.40.0 publication (#692), the flight software in C with template 58 (#693), the documents compared with the app (#694), and the settings that change how the app works (#695)), and the release's records. Tagged `spacemissionstudio-v2.41.0` on `b747d85` (`b747d85801548ad41b2e991a4677256b78c3a6ef`) with the tag workflow. |
|  | 2.40.0's baseline was `develop` after the 2.40.0 release pull request #688: the changes since the 2.39.0 tag, #682 to #687 (the record of the 2.39.0 publication (#682), the three corrections that Basilisk 2.13.0 makes itself now (#683), the faster app (#684), the fixes of the end-to-end test (#685), the fixes of the visual review (#686), and the centre of mass in orbit-only runs with the message about a refused port (#687)), and the release's records. Tagged `spacemissionstudio-v2.40.0` on `5fed5df` (`5fed5dfefa22dfbc61f7ae0c58c9c962e1bc3533`) with the tag workflow. |
|  | 2.39.0's baseline was `develop` after the 2.39.0 release pull request #680: the changes since the 2.38.0 tag, #668 to #679 (the cFS commands that wait for the connection (#669), the record of the 2.38.0 publication (#670), the calmer card of values in the 3D view that fits the scenario (#671), Qt's classes made before the workers start (#672), the pace of the live 3D view in C++ (#674), the loops with device firmware in C++ (#676), the pointing error of target pointing and the values during a run (#677), the refresh of the documents and pictures (#679), and changes of the tests only (#668, #673, #675, #678)), and the release's records. Tagged `spacemissionstudio-v2.39.0` on `82d169e` (`82d169ee527c84e6a7ccb41212c1b9b3df68185e`) with the tag workflow. |
|  | 2.38.0's baseline was `develop` after the 2.38.0 release pull request #666: the changes since the 2.37.0 tag, #647, #655 to #658 and #660 to #665 (the test runs that share out their work (#647), the link to NASA cFS with template 56 (#655), the forms without JSON boxes (#656), the gallery of satellites (#657), the check that each template can be made from a blank scenario (#658), the attitude controllers with template 57 (#660), the record of the 2.37.0 publication (#661), the steps of a run in C++ in two parts (#662, #663), the faster test of the slow form pages (#664) and the ground tools of the link tests (#665)), and the release's records. Tagged `spacemissionstudio-v2.38.0` on `5d2b203` (`5d2b203459b3d903883d105f7214e80236118284`) with the tag workflow. |
|  | 2.37.0's baseline was `develop` after the 2.37.0 release pull request #654: the changes since the 2.36.0 tag, #637, #640 to #646 and #648 to #653 (the design of the ground link (#637), the record of the 2.36.0 publication (#640), quaternions with the scalar part last (#641), eight kinds of payload and template 55 (#643, #649) with the ground that the cameras see (#642), the ground link (#644) and its test that no Python runs in a step (#652) and its how-to for Windows (#653), a test of Basilisk's logger (#645), Home without a full check of each template (#646), the search for thermal contacts (#648), the sharper Earth and thicker lines (#650) and the design of a link to NASA's cFS (#651), a document only), and the release's records. Tagged `spacemissionstudio-v2.37.0` on `50bf473` (`50bf473a0a855af54b888bea0d101ec24dbdecff`) with the tag workflow. |
|  | 2.36.0's baseline was `develop` after the 2.36.0 release pull request #638: the changes since the 2.35.0 tag, #613 and #623 to #636 (the move to Basilisk 2.13.0 (#613), the record of the 2.35.0 publication (#623), the ground map's picture (#624), a crash debugger of the project's own for the Windows tests (#625), a detailed satellite in every template and new pictures (#626), a test of Basilisk's (#627), meshed thermal parts in a moved group (#628), the 3D view at the picked time and the first import of Basilisk (#629), arms and booms (#630), solar array drives on eight more satellites (#631), deployment, docking, contact studies, the guided approach, an arm that catches a spacecraft, the joint loads and templates 53 and 54 (#632), the colour of the ground track (#633), the orbit and attitude values in the 3D view (#634), the C++ page tests on three runners (#635) and the rule on time-critical features (#636)), and the release's records. Tagged `spacemissionstudio-v2.36.0` on `7823428` (`7823428d7433c78c10fa9d7157fa03995a2b0757`) with the tag workflow. |
|  | 2.35.0's baseline was `develop` after the 2.35.0 release pull request #620 and #622: the changes since the 2.34.0 tag, #596 to #612, #614 to #619 and #622 (a test of the **Results** area, the record of the 2.34.0 publication, the C++ part with the calculations, the plots, the 3D views, the look and the forms, the repository for beginners, the original Basilisk's new commits in the fork, the issue forms, the drag check around other bodies, the wheel rotor modes, the orbit tools GM-01 to GM-08, the pulsed thrusters on rkf45, the sources and disclaimer pages, the B-dot detumble with template 52, the Windows version built with GCC and its C++ parts, two backlog entries, the firmware evidence of a test with dropped steps, and the Earth picture of the app icon), and the release's records. Tagged `spacemissionstudio-v2.35.0` on `1bf506f` (`1bf506fa97be187a5a7a3742d7ee601dbb65e713`) with the tag workflow. |
|  | 2.34.0's baseline was `develop` after its release pull request #595: the changes since the 2.33.0 tag. #592 brought #581, #583, #584, #585, #588 and #589 together (the later flight software items SW-17 to SW-25, the radiation dose behind a shield, the gravity and magnetic fields beyond the Earth, the Earth's albedo and infrared pressure, the System Budget Studio merge, and the turning arrays of the ray-traced thermal model), with the notices of the libraries inside Basilisk. The others are the documents and pictures of 2.34.0 (#594), the record of the 2.33.0 publication (#593), and the release's records. Tagged `spacemissionstudio-v2.34.0` on `8de74d5` (`8de74d579f11c3f0ea154ce990b9e7a76974030c`) with the tag workflow. |
|  | 2.33.0's baseline was `develop` after its release pull request #590 and the correction #591: the changes since the 2.32.0 tag, #570 to #573, #575 to #580, #582, #586 and #587 (the parameter sweep and its pages, the DE440 ephemeris with the model choices in place, a test of the workspace lists, the rail's first frame, solving for values and its pages, the overrides with the attribute dispersion, a stored thermal solve read again, the lag fixes in two parts, Copy as script on Compare and Monte Carlo, the backlog refresh, and the forms of the firmware section), the record of the 2.32.0 publication (#574), and the release's records. Tagged `spacemissionstudio-v2.33.0` on `4ee1a22` (`4ee1a227539879081d37e45566a3bc2b1c47149e`) with the tag workflow. |
|  | 2.32.0's baseline was `develop` after its release pull request #569: the changes since the 2.31.0 tag, #539, #540, #543 to #546, #548, #549, #551, #552, #554, #555, #557, #558 and #560 to #568 (the script export with Copy as script, firmware in the loop phase 1 with the device interfaces and the SIL test tools, the debug run in two parts, the audit remnants, the sensors, attitude modes, slosh, atmosphere, facet shadowing and views from the review of NASA's 42, the subject workspaces with the Budgets area folded in, joints and glTF for STK, the thermal roadmap in two parts, the dynamics model page with task rates, the follow-ups of libration orbits, links, array drives and proximity, a toast test, rkf45's own tolerance, the trapped radiation belts, optical properties per face, and the reference-data cache and other fixes in CI), the record of the 2.31.0 publication (#556), and the release's records. Tagged `spacemissionstudio-v2.32.0` on `2270b6f` (`2270b6f69e6eb083ccd48c6ae4b27786415ce19d`) with the tag workflow. |
|  | 2.31.0's baseline was `develop` after its release pull request #550 and the cleanup #553: the changes since the 2.30.0 tag, #520, #522, #524, #526 to #538, #541, #542 and #547 (the Orbit and Power areas, the Model area's Overview, the spacecraft form cut by subject, two Monte Carlo and reproduction test races, the record of the 2.30.0 publication, full tests on every push to `develop`, attitude gains from bandwidth and damping, the `dp87` integrator, the mid-step environment for rkf78 and rkf45, the backlog refresh, the 3D model view tools, plots in the Earth-fixed or orbit frame, the thermal plots' read-out and zoom, the Monte Carlo later items, the Orbit area's sections and results, and the pillow advisory), and the release's records. Tagged `spacemissionstudio-v2.31.0` on `b071b6c` (`b071b6c3e74c647601fb578cad7d35efbfebdc88`) with the tag workflow. |
|  | 2.30.0's baseline was `develop` after its release pull request #525: the changes since the 2.29.0 tag, #500 to #519, #521 and #523 (a closed 3D model editor that does not wait for its job, CI shards by measured time, the record of the 2.29.0 publication and its screenshots, the thermal Solve monitor, one Thermal workspace, the thermal 3D readouts, the mesh workbench, Sun-tracking solar arrays, links with Doppler and template 49, the attitude timeline, wheel imbalance jitter, Results › Sky View, Results › Relative Motion, the attitude gains read-out with control margins and actuator sizing, libration-point orbits and template 50, the Overview without body cards, the workspace kit and rail order, the Model area, the Comms area and the Attitude area), and the release's records. Tagged `spacemissionstudio-v2.30.0` on `c445c89` (`c445c89e1d7fd7847412ab1e096df75b1592c087`) with the tag workflow. |
|  | 2.29.0's baseline was `develop` after its release pull request #497: the changes since the 2.28.0 tag, #482 to #499 (the record of the 2.28.0 publication and the screenshots, the release Windows smoke test stopped from outside, the flight software built in the app with the timing tab and the remembered SIL choices, thermal wave 2, the 3D model editor slices S5 to S12, Home in about 1 s, two test races, the live SIL panel with SIL run records and replay, meshed thermal models and the Generate dialog, the template recreatability fixes, the lifetime against altitude the meshed solver off the BLAS thread pool and the Generate dialog's preview stopped on close), and the release's records. Tagged `spacemissionstudio-v2.29.0` on `6c8a70a` (`6c8a70a214231a0f0198f3f038f2b2a9a23eede8`) with the tag workflow. |
|  | 2.28.0's baseline was `develop` after its release pull request #481: the changes since the 2.27.0 tag, #467 to #480 (the record of the 2.27.0 publication, two Windows test races, the release guard without Issues, the visual sweep fixes, the new Home, the style-sheet swap test, the detailed templates in three waves, template 48, the spacing grid, the Export menu and the plasma scale, commands in sentence case and the theme-switch crash), and the release's records. Tagged `spacemissionstudio-v2.28.0` on `aa49263` (`aa4926302d8534aac6b24de6f3f19c6eaa1f0cf3`) with the tag workflow. |
|  | 2.27.0's baseline was `develop` after its release pull request #466: the changes since the 2.26.0 tag, #449 to #465 (the release guard, the records of the 2.26.0 publication, the documentation for 2.26.0, records as files, the SIL fixes, the thermal fixes and the Thermal and Software areas, the 3D model editor's undo, forms, typed units and picking, a 3D model for every template, the visual comfort fixes and the Visual Studio lookup), and the release's records. Tagged `spacemissionstudio-v2.27.0` on `7fb5fe2` (`7fb5fe25dcf706190743782826f283c40f54a144`) with the tag workflow. |
|  | 2.26.0's baseline was `develop` after its release pull request #448: the fixes of the December 2026 audit (#427 to #447, without #430; the record is `docs/audit/2026-12/AUDIT.md`), firmware in the loop slice FIL-02 (#424, the compiler setting only), the density timestamp of SIM-06 and the release's records, on top of the work prepared for 2.25.0 (#430). Tagged `spacemissionstudio-v2.26.0` on `29b6ae2` (`29b6ae2db8e92229830783d4e37796f77bf4c100`) with the tag workflow. |
|  | 2.25.0 was prepared on `develop` after its release pull request #430 (the changes since the 2.24.0 tag: #400, the build journal of the whole build; #401, CI once per commit, in shards; #402, the `pipeline` command, `pipeline.json`, the field-usage map, the Run › Pipeline table, Explain's Simulation section and the Inspector's Used by table; #403, the timing tests; #404, "Configured by" from the build journal; #408, the record of the 2.24.0 publication; #413 with #423, the User Manual in 18 chapters; #414, #417 and #420, the designs of firmware in the loop and NEPTUNE (parked); #419, the lane graph, the module inspector, the build before a run, the manual window and the PDF editions in the installers; #421 and #426, the records of R2; #422, the documents of R2; #425, the help window's screenshots; and the release's records), and never tagged. |
|  | Previous release: 2.40.0, commit `5fed5df` (`5fed5dfefa22dfbc61f7ae0c58c9c962e1bc3533`), tagged `spacemissionstudio-v2.40.0`. |
| Reused software baseline | Basilisk 2.13.0 (PyPI), numpy, sgp4, pyerfa, PySide6, plotly (RD3); the tested versions are pinned in `packaging/constraints.txt`. |
|  | Bundled with the GUI as files, not packages: Inter 4.1 and JetBrains Mono 2.304 (SIL OFL 1.1), 58 Lucide icons from lucide-static 1.52.0 (ISC), and for the 3D View three.js 0.187.0 (MIT, one bundle built from the pinned npm packages) and resized copies of NASA's Blue Marble (also under the 2D map and in the app icon) and Deep Star Maps 2020 (public domain), with versions, sources and checksums in `docs/THIRD_PARTY_ASSETS.md`. |
|  | The installers also carry CPython 3.14.8 (python-build-standalone 20261013, SHA-256 pinned) with every installed package and the reference data; each build lists them in its `SPACEMISSIONSTUDIO_RUNTIME.json`, and `docs/THIRD_PARTY_ASSETS.md` ("In the installers") gives their licences |
| Platform | The installers: Linux x86_64 with glibc 2.34 or newer (`.deb`), Windows 10/11 x64; no Python needed. From source: Python 3.14 (3.11 to 3.13 are no longer supported; Basilisk 2.13.0 and PySide6 6.11 do not install on 3.15 yet) |
| Delivery | Attached to the GitHub release by the release workflow (`.github/workflows/spacemissionstudio-release.yml`): the wheel and sdist, the Debian package `spacemissionstudio_2.41.0_amd64.deb`, the Windows setup program `spacemissionstudio-2.41.0-setup.exe` (not signed, D-13), each installer's bill of materials (`spacemissionstudio_2.41.0_amd64.cdx.json`, `spacemissionstudio-2.41.0-setup.cdx.json`, CycloneDX 1.6), `SHA256SUMS-linux` and `SHA256SUMS-windows`. The sources of the Windows version's libraries are in the prerelease `windows-stack-2`; since 2.7.0, the complete source of the LGPL-3.0 Qt libraries the installers carry (`qt-everywhere-src-6.11.2.tar.xz`, `pyside-setup-everywhere-src-6.11.2.tar.xz`, checked against the size and SHA-256 Qt publishes, `packaging/legal/qt-sources.json`) with `SHA256SUMS-sources`, and a Sigstore-signed build provenance of every built file (`gh attestation verify`); 11 files in all. From 2.21.0 to 2.24.0 the release also attached the 22 PDF editions of `docs/pdf/` (decisions PDF-23 to PDF-25), 33 files in all. From 2.25.0 no PDF is attached (decision PDF-29, the owner, 2026-12-09): the installers carry the 22 PDF editions (the `.deb` in `/usr/share/doc/spacemissionstudio/pdf/`, the Windows setup in the `docs` folder of the installation), and the release workflow stops when an installer lacks one or holds one that differs from `docs/pdf/` |
| Documentation | SUM and `USER_MANUAL.md`; the documents in `compliance/docs/` |
| Basilisk framework | No Basilisk source, module or test changed. |
|  | Since 2.24.0 these files changed outside `SpaceMissionStudio/` (`git diff --name-only 12cc900`): `.github/workflows/spacemissionstudio.yml`, which runs once per commit of a branch, runs pre-commit and splits the tests into shards (#401, decisions CI-1 and CI-3); `spacemissionstudio-licences.yml`, whose push runs are on `develop` only (CI-1); `spacemissionstudio-release.yml` and `spacemissionstudio-windows-installer.yml`, which check that each installer holds the PDF editions and attach no PDF (#419, PDF-29); and the front-page `README.md`, whose version badge and Version line the record of the 2.24.0 publication (#408) set to 2.24.0. Basilisk's own "Pull Request" workflow is turned off in the repository settings, not in its file (CI-2); "Nightly Wheels" stays on. |
|  | Since 2.25.0 was prepared, the audit fixes changed these files outside `SpaceMissionStudio/`: every workflow and composite action that uses a GitHub Action now pins it to a commit (BLD-07, #440), `.github/dependabot.yml` updates them weekly, and three workflows are new: `spacemissionstudio-crash-loop.yml` (CQ-01, #427), `spacemissionstudio-install-scripts.yml` (BLD-05) and `spacemissionstudio-latest-deps.yml` (BLD-02, #440). No Basilisk source, module or test changed. |
|  | Since 2.33.0 one file changed outside `SpaceMissionStudio/` (`git diff --name-only 4ee1a22`): the front-page `README.md`, set to 2.33.0 by the record of its publication (#593) and brought up to date by #594. The release pull request #595 also changed `.github/workflows/spacemissionstudio-release.yml` (a release without the Windows setup program, WIN-1) and one row of the front-page `README.md`. No Basilisk source, module or test changed. |
|  | Since 2.34.0 these files changed outside `SpaceMissionStudio/` (`git diff --name-only 8de74d5`): Basilisk's own folders, which #602 brought up to the original repository (its 248 commits to `5a0d0a7bb`, decision CI-11). The app does not use them: it installs Basilisk 2.12.0. The app's own files there are the issue forms (#603), the front-page `README.md` (#597, #601, #610, #615), the new workflows `spacemissionstudio-cpp.yml` and `spacemissionstudio-windows-stack.yml` with two actions, and changes of the release, installer, install script, crash loop and SIL stress workflows (#598, #612, #614, #615). |
|  | Since 2.35.0 these files changed outside `SpaceMissionStudio/` (`git diff --name-only 1bf506f`): the front-page `README.md`, three issue forms, seven workflows of the app and the action `sms-windows-stack` (#613, #623, #625, #626, #631, #632, #635). One test of Basilisk's own changed too: `test_multipleInterfaces.py` counts the kernels that other tests loaded before it (#627, KRN-1). No Basilisk source or module changed. The app does not use these folders: it installs Basilisk 2.13.0. |
|  | Since 2.36.0 these files changed outside `SpaceMissionStudio/` (`git diff --name-only 7823428`): `.gitattributes`, the front-page `README.md`, two issue forms, the action `sms-windows-cpp`, and the workflows for C++ and licences (#640 to #650). The release pull request adds a check of the ground link to the workflows of the release and of the Windows installer (GL-67). No Basilisk source, module or test changed. |
|  | Since 2.37.0 these files changed outside `SpaceMissionStudio/` (`git diff --name-only 50bf473`): the front-page `README.md`, two issue forms, the pull request form, the action `sms-windows-cpp`, the new workflow `spacemissionstudio-cfs.yml`, which builds the real cFS and tests the link with it (CFS-21), and eight workflows of the app (#647 to #663). No Basilisk source, module or test changed. |
|  | Since 2.40.0 these files changed outside `SpaceMissionStudio/` (`git diff --name-only 5fed5df`): the front-page `README.md`, two issue forms, `docs/upstream/README.md`, and the workflows `spacemissionstudio.yml` and `spacemissionstudio-cpp.yml` (#691 to #694). No Basilisk source, module or test changed. |
|  | 2.41.0 gives Basilisk the gravity constant of a planet that is the central body, from JPL's DE440 (#690, EXV-4). A planet that pulls from far away keeps Basilisk's. A Lambert transfer with whole turns asks Basilisk for both solutions and flies the smaller burn (EXV-5). The heights of Basilisk's table of the US Standard Atmosphere 1976 are turned from geopotential altitudes into heights (EV-10). The golden output of template 30 is written again, and that of template 58 is new. |
|  | Since 2.39.0 these files changed outside `SpaceMissionStudio/` (`git diff --name-only 82d169e`): the front-page `README.md` and two issue forms (#682). No Basilisk source, module or test changed. |
|  | 2.40.0 takes three workarounds for Basilisk 2.12 away (#683, decisions B213-12 to B213-14). The gravity model reads the planet's orientation from the message of SPICE, and Basilisk turns it inside a step. Basilisk's atmosphere models get the equatorial and the polar radius of WGS-84 and calculate the geodetic altitude. The app no longer stops a request of Basilisk to github.com at the import, because Basilisk 2.13.0 makes none. The golden outputs of all templates are written again. In an orbit-only run, the hub's `r_BcB_B` is zero (#687, E2E-D9). |
|  | Since 2.38.0 these files changed outside `SpaceMissionStudio/` (`git diff --name-only 5d2b203`): the front-page `README.md`, two issue forms and the workflow `spacemissionstudio-cpp.yml` (#670 to #679). No Basilisk source, module or test changed. |
|  | 2.39.0 adds modules to two extensions of the app's own: the probe of the live 3D view in `cpp/step_modules` (CFS-79), and the exchange with device firmware and its plants from `cpp/firmware` in the extension of the ground link (CFS-80). A run on a computer without them uses the Python ones. One more recorder of Basilisk works in a run with Target pointing (VAL-11). The golden outputs of the templates do not change, but for the new series of template 15. |
|  | 2.38.0 adds two extensions of Basilisk of the app's own, built with `bsk-sdk` 2.13.0 as the ground link is: `cpp/step_modules`, the app's modules that work in each step (STEP-1 to STEP-14), and `cpp/controller`, a user's own attitude controller (CTL-7). The extension of the ground link also has the modules of the link to cFS (CFS-20) and the exchange with a flight software program (CFS-45). A run on a computer without them uses the Python modules, but for the links and a controller of the user's own, which it refuses. The golden outputs of the templates do not change. Templates 56 and 57 are new. |
|  | 2.37.0 adds an extension of Basilisk of the app's own, `cpp/ground_link`, built with Basilisk's build kit `bsk-sdk` 2.13.0. The kit is not in a package (GL-12). A run has the extension's modules only with the ground link or with `sil --telemetry-port`. They read messages and change no result. The golden outputs of the templates do not change. Template 55 is new. |
|  | 2.36.0 uses more Basilisk interfaces, each only when a scenario asks for it: `spinningBodyNDOFStateEffector` and `linearTranslationNDOFStateEffector` with the profilers `prescribedRotation1DOF` and `prescribedLinearTranslation` for arms and booms (MB-1 to MB-12), `constraintDynamicEffector` for a docked pair (MB-13 to MB-18), `inertialCartFeedback` with `extForceTorque` for the guided approach (MB-25 to MB-29), and `MJScene` with the MuJoCo library for a contact study, which is beside the run (MB-19 to MB-24). The golden outputs of many templates change, by the decisions B213-1 to B213-11, SM-1 to SM-12 and SAD-13 (`docs/changes.md`). Templates 53 and 54 are new. |
|  | 2.35.0 uses more Basilisk interfaces, each only when a scenario asks for it: `extForceTorque` for a finite burn (FB-3), and `tamComm`, the `MtbEffector` and a magnetometer of its own for the detumble (BD-1 to BD-8). Runs with pulsed thrusters use rkf45 in place of rkf78 (TPI-1). The golden outputs of templates 11, 12 and 17 change by that decision (`docs/changes.md`, 2026-12-27). Template 52 is new. The others are byte for byte the same. |
|  | From 2.35.0 the Windows setup program carries CPython 3.14.11 and Qt 6.12.1 from MSYS2, and Basilisk 2.12.0, NumPy and pandas built from their sources with GCC (WIN-3, `packaging/windows/gcc/README.md`). The setup program added to 2.34.0 is built the same way, without the C++ parts of the app (WIN-9). |
|  | From 2.36.0 it carries Basilisk 2.13.0, built the same way (`windows-stack-2`, WIN-11). |
|  | From 2.37.0 both installers also carry the ground link's C++ part and about 90 MB of pictures of the Earth: NASA's Blue Marble: Next Generation, with the sea floor from GEBCO (GLB-2). They are in the wheel too. |
|  | From 2.38.0 both installers also carry the two new extensions, and the pictures and facts of the satellite gallery (1.4 MB, drawn by the app, GAL-2). No package has code of cFS, and the build stops when it finds some (CFS-69). |
|  | 2.34.0 uses more Basilisk interfaces, each only when a scenario asks for it: `earthRadiationModel` for the Earth's albedo and infrared (ERP-1), `magneticFieldCenteredDipole` for Mercury and Jupiter (GF-1 to GF-6), and more modules of its flight software library (FCM-1 to FCM-8). The gravity files of the Moon, Venus, Mercury and Jupiter are in the app, in Basilisk's file format. The golden outputs of the templates do not change. |
|  | From 2.34.0 the installers name the eleven open-source libraries inside Basilisk's packages, each with its licence text: MuJoCo, CSPICE, Eigen, Protocol Buffers, ZeroMQ, cppzmq, OpenCV, FlatBuffers, libjpeg, libpng and zlib (LIC-1). The installers before had these libraries without the notices. |
|  | Since 2.32.0 one file changed outside `SpaceMissionStudio/` (`git diff --name-only 2270b6f`): the front-page `README.md`, set to 2.32.0 by the record of its publication (#574). The release pull requests #590 and #591 change no file outside `SpaceMissionStudio/`. No Basilisk source, module or test changed. |
|  | 2.33.0 uses more of Basilisk's public interface, each part only when a scenario asks for it. A run can load NAIF's `de440.bsp` in place of `de430.bsp` (EPH-1 to EPH-5). An override sets a module attribute after the build, or puts an app module in the producer's place in its task (OV-1 to OV-26). The golden outputs of the templates do not change. |
|  | Since 2.31.0 these files changed outside `SpaceMissionStudio/` (`git diff --name-only b071b6c`): the new action `.github/actions/sms-reference-data/`, which keeps the reference data in the Actions cache (#560, decision CI-9); `spacemissionstudio.yml`, `spacemissionstudio-crash-loop.yml`, `spacemissionstudio-latest-deps.yml` and `spacemissionstudio-install-scripts.yml`, which use it or install the Qt libraries with a time limit and retries (#558, CI-8); `spacemissionstudio-release.yml` and `spacemissionstudio-windows-installer.yml`, which also add the C compiler to the installers (#540, FIL-22) and use the cache (#565, CI-10); and the front-page `README.md`, set to 2.31.0 by the record of its publication (#556). The 2.32.0 release pull request changes no file outside `SpaceMissionStudio/`. No Basilisk source, module or test changed. |
|  | 2.32.0 uses more Basilisk interfaces, each only when a scenario asks for it: the VSCMG effector with its velocity steering (ATM-1 to ATM-8), the linear spring-mass-damper and the spherical pendulum for slosh (SL-1 to SL-6), and tasks of their own for the environment and the flight software (TRATE-1 to TRATE-7). The Jacchia-Roberts atmosphere (JR-1), the shaded facets (FS-1), the motor drive and the bench models of firmware in the loop are the app's own modules. The run values in the golden outputs of templates 01 to 50 do not change. Some templates get new events, new series or another propellant budget (`docs/changes.md`, 2026-12-25). Template 51 is new. |
|  | The installers also carry a C compiler from 2.32.0: zig 0.17.1, cut to the host, with its licence texts (FIL-22, `packaging/bundle_zig.py`). |
|  | Since 2.30.0 these files changed outside `SpaceMissionStudio/` (`git diff --name-only c445c89`): `.github/workflows/spacemissionstudio.yml`, which runs the full tests on every push to `develop` (#529, decision CI-7); and the front-page `README.md`, set to 2.30.0 by the record of its publication (#528). The 2.31.0 release pull request changes no file outside `SpaceMissionStudio/`. No Basilisk source, module or test changed. |
|  | 2.31.0 uses one more Basilisk interface: `dp87` runs on `svIntegratorAdaptiveRungeKutta` with the Prince-Dormand table (LRI-1). With `dp87`, `rkf78` and `rkf45` the app's own module `engine/mid_step.py` gives the eclipse model, the atmosphere's geodetic proxy and the wind model the state moved half a step on (MSE-1, MSE-4). The golden outputs of 41 of the 50 templates change by these decisions (`docs/changes.md`, 2026-12-20). |
|  | Since 2.29.0 these files changed outside `SpaceMissionStudio/` (`git diff --name-only 6c8a70a`): `.github/workflows/spacemissionstudio.yml`, which splits the Linux tests into four shards shared out by their measured time, runs them with `--dist worksteal` and one BLAS thread per process, and reports each test's time (#501, #502, decision CI-5); and the front-page `README.md`, set to 2.29.0 by the record of its publication (#503). The 2.30.0 release pull request changes no file outside `SpaceMissionStudio/`. No Basilisk source, module or test changed. |
|  | 2.30.0 adds no Basilisk module of its own. The solar array drives, the attitude timeline's reference and the control margin stage are Python modules of the app given to the builders; the libration-point orbits start on the real Sun and Moon with the gravity that the app already builds; the wheel jitter uses Basilisk's `JitterSimple` wheel model. The golden outputs of the existing templates are byte for byte the same, apart from the new blinding outputs of template 32 (`docs/changes.md`, 2026-12-19). |
|  | Since 2.28.0 these files changed outside `SpaceMissionStudio/` (`git diff --name-only aa49263`): `.github/workflows/spacemissionstudio.yml`, which installs the optional `step` extra so that CI tests the STEP reader (#491, decision ST-1); `spacemissionstudio-release.yml`, whose Windows smoke step runs `packaging/gui_smoke.py` and stops the window's process from outside (#483, F12-22); and the front-page `README.md`, set to 2.28.0 by the record of its publication (#482). The 2.29.0 release pull request changes no file outside `SpaceMissionStudio/`. No Basilisk source, module or test changed. |
|  | 2.29.0 adds no Basilisk interface that changes a run of the flight dynamics. The meshed thermal models, the case flights and the ray-traced radiation are in the app's own thermal solver; a case flown at its own epoch or attitude builds a short run with the modules that the app already builds (TW-05). The golden outputs of templates 33, 34 and 48 change by the decisions in `docs/changes.md` (2026-12-17); every other template's are byte for byte the same. |
|  | Since 2.27.0 these files changed outside `SpaceMissionStudio/` (`git diff --name-only 7fb5fe2`): `.github/workflows/spacemissionstudio-release-guard.yml`, which opens its issue only where Issues are on (#469, decisions GUARD-6 and GUARD-7), and the front-page `README.md`, set to 2.27.0 by the record of its publication (#467). The 2.28.0 release pull request changes no file outside `SpaceMissionStudio/`. No Basilisk source, module or test changed. |
|  | 2.28.0 adds no Basilisk interface. The detailed templates set more of the modules that the app already builds: the catalog sensors' noise and the navigation errors, four reaction wheels, degree-80 gravity and the albedo on the coarse sun sensors (TD-W1-1 to TD-W2-4). The thermal models of templates 23, 26, 35, 36 and 48 use the app's own thermal solver. The golden outputs of 14 templates change by the decisions in `docs/changes.md` (2026-12-16). |
|  | Since 2.26.0 these files changed outside `SpaceMissionStudio/` (`git diff --name-only 29b6ae2`): `.github/workflows/spacemissionstudio-release-guard.yml`, new (#449, decision GUARD-1); `.github/workflows/spacemissionstudio.yml`, which runs `packaging/records.py check` and no longer compares the three listings that the release refreshes (#458, REC-1 and REC-4); and the front-page `README.md`, set to 2.26.0 by the record of its publication (#450). The 2.27.0 release pull request changes no file outside `SpaceMissionStudio/`. No Basilisk source, module or test changed. |
|  | 2.27.0 adds no Basilisk interface. The 3D models change the mass properties and facets that the app already sets on Basilisk's hub and its drag and SRP models (decisions MDL-1 to MDL-3); the SIL debug mode only removes the app's own time limits. |
|  | The 2.26.0 release pull request changed no file outside `SpaceMissionStudio/`. The record of the 2.26.0 publication sets the front-page `README.md`'s version badge and Version line to 2.26.0, which the owner allows. |
|  | 2.26.0 adds one Basilisk interface use that changes a run: each ground station's `groundLocation` has `minimumElevation` −90 deg, and the app's module `engine/geodetic_access.py` publishes its access messages again with `hasAccess` from the geodetic elevation (SIM-08). The other fields stay Basilisk's. The eclipse, solar-panel, battery net-power and atmosphere-density series are stamped one step earlier from the recorders' times (SIM-06); the module order and the forces do not change. The golden outputs of the 47 templates change by the decisions in `docs/changes.md` (2026-12-12 to 2026-12-15). |
|  | 2.25.0 adds no Basilisk interface that changes a run: the golden outputs of the 47 templates are unchanged. The build journal still calls no Basilisk function. It copies the values that the build sets, now on every module that a template builds (3311 of 3311 attributes in the 46 templates that build, TR-96). The app's run, the `run` command and `api.run` now build with it on (TR-99); a Monte Carlo case and a long run's segments build without it. |
|  | The pipeline snapshot reads the same connection graph (`GetMessageConnectionGraph`) once per run, now at the end of `initialize()`, before the run starts, so that the build summary is logged (TR-97). The command `pipeline` and Run › Pipeline's build before a run build the simulation with `build(initialize=False)` and read the graph without `InitializeSimulation` and without a run (TR-97). Run › Pipeline does this in a spawned child process, because Basilisk is not thread-safe and the SPICE kernel pool is one per process (TR-106). |
|  | The module inspector and the Inspector's Used by table read the `pipeline.json` record and the field-usage map, not the simulation (TR-102, TR-105). |
|  | 2.24.0 added Basilisk interfaces that only read, and no run changed: the pipeline snapshot read more keys of the same connection graph and each module's Python class (`SimBaseClass.TaskList[...].TaskModels`, TR-86); the reader reads a module's public attributes and a linked message's payload (TR-89), with the C types and units of Basilisk's vendored headers (TR-91). |
|  | 2.23.0 added no Basilisk interface. Its traces read values that the run or the analyses already computed. |
|  | 2.22.0 sets the drawn Monte Carlo errors on Basilisk 2.12.0's own attributes, with one Basilisk dispersion per device: a thruster's `MaxThrust` and `thrDir_B` in its `THRSimConfig` (MC-45), a wheel's `fCoulomb` in its `RWConfigPayload` (MC-46), the fuel tank model's `propMassInit` and the hub's `r_BcB_B` (MC-47). |
|  | Its own modules do the rest: the Mission Sequence flies each burn with its drawn errors (`engine/burn_errors.py`, MC-42), and `engine/wheel_torque_bias.py` adds a wheel's torque bias to its commanded torque, because Basilisk 2.12.0 has no motor torque bias (MC-46). A Latin hypercube gives a one-number dispersion its value through a wrapper of Basilisk's dispersion, which Basilisk calls with the simulation after the creation function (MC-51). |
|  | The deep trace builds the run again and adds Basilisk recorders on the output messages that feed the module, from the snapshot of the connection graph that the lineage reads (`engine/deep_trace.py`, TR-60). |
|  | 2.21.0 added no Basilisk interface. The measured pointing errors read the attitude error angle that the run recorded (`engine/pointing_budget.py`, PE-27). The project file copies the app's own files. |
|  | 2.20.0 added no Basilisk interface that changes a run. The lineage reads Basilisk 2.12.0's connection graph once per run, after the run (`SimBaseClass.GetMessageConnectionGraph(includeRecorders=False)`, in `engine/pipeline.py`; TR-16). |
|  | The trace of an orbital element calls the same Basilisk functions as the run, `orbitalMotion.rv2elem` and `orbitalMotion.clMeanOscMap` (`engine/point_trace.py`; TR-18). |
|  | 2.20.0 gives each sun-sensor copy of the Sun-heading estimate its sensor's seed through `seeds.link_seeds`, as 2.19.0 did for a faulted sensor (SF-5). |
|  | 2.19.0 added no Basilisk interface: the flight software's copies of a faulted sensor take the fault through the same Basilisk 2.12.0 attributes that the sensor uses (`faultState` and the fault values, in `fsw._set_css_fault` and `fsw._set_magnetometer_fault`). |
|  | `seeds.link_seeds` sets the copy's `RNGSeed` before `Reset`. |
|  | 2.18.0 added none either: the operations form edits the app's own scenario section, and the gyroscope's angle error is the app's own calculation in `engine/pointing_budget.py`. |
|  | 2.17.0 added none either: its window paths call the app's own functions that the commands call. |
|  | Monte Carlo phase A uses Basilisk 2.12.0's own interfaces as in 2.14.0: `RetentionPolicy.addRetentionFunction` for the outcomes and data files, and `SimulationExecutor.applyModification` to apply a case's `run<N>.json`. |
|  | Phase B adds no Basilisk interface: the batch seed reseeds in the app's creation function, which Basilisk 2.12.0's `Controller.SimulationExecutor.__call__` calls after its own seeding and before the draws (read in the installed wheel, not changed; K-49). |
|  | The density dispersion adds no Basilisk interface either: the app's own module `engine/density_scale.py` reads the atmosphere model's `AtmoPropsMsg` and writes it on with the density times the scale, for the drag to read; Basilisk 2.12.0 has no density scale that all three atmosphere models take. |
|  | Basilisk's `UniformDispersion.generate` divides by the half-width of the bounds; the app's subclass gives the value for equal bounds (MC-41), and the framework is not changed. |
|  | CI's "Windows (MAX Python)" job, in Basilisk's own "Pull Request" workflow, fails the framework test `LambertInputValidation.RejectsCollinearityBeforeLambdaAndTimeScaling` on GitHub's runner image 20261111 (MSVC 19.52.37029; it passed on 20261103, MSVC 19.51); by the owner's decision of 2026-11-19 SpaceMissionStudio's pull requests are merged with that check red, and the framework is not changed (K-45). |
|  | The Linux installer carries Basilisk 2.13.0 from PyPI, and the Windows one builds the same version with GCC. Neither carries this repository's framework. Both add Basilisk's support data next to the installed package, in the folder its own `dataFetcher` reads |

## 5 Status of the software configuration item

### 5.1 Evolution since previous version (G.2.1<5.1>)

`CHANGELOG.md` 2.41.0 lists the changes since 2.40.0 (commit
`5fed5df`). RD1 runs from "Release 2.40.0 published" to "Release 2.41.0
prepared". The owner asked for all three parts. The comparison with
trusted programs and the flight software in C are of 2027-01-01. The settings,
and the documents that match the app, are of 2027-01-02. The owner
accepted the six corrections that change results on 2027-01-01.

The decisions are in `docs/DECISIONS.md`. `docs/changes.md` gives each
result that changes, with its cause.

`CHANGELOG.md` 2.40.0 lists the changes from 2.39.0 (commit
`82d169e`) to 2.40.0. RD1 runs from "Release 2.39.0 published" to "Release 2.40.0
prepared". The owner asked on 2026-12-31 to take the workarounds away, and
accepted the changed results on 2027-01-01. On that day, the owner also asked
for a test of the whole app, more speed and a better look before this release.

The decisions are in `docs/DECISIONS.md`. `docs/changes.md` gives each
result that changes, with its cause.

`CHANGELOG.md` 2.39.0 lists the changes from 2.38.0 (commit
`5d2b203`) to 2.39.0. RD1 runs from "Release 2.38.0 published" to "Release 2.39.0
prepared". The calm card with the values that fit the scenario, the pointing
error and the values during a run are the owner's wishes of 2026-12-30. The
two C++ parts are the last milestone of the plan of the link to cFS, which
the owner approved on 2026-12-29.

The decisions are in `docs/DECISIONS.md`. `docs/changes.md` says that no
result changes, and names the new series.

`CHANGELOG.md` 2.38.0 lists the changes from 2.37.0 (commit
`50bf473`) to 2.38.0. RD1 runs from "Release 2.37.0 published" to "Release 2.38.0
prepared". The owner gave the brief of the link to cFS on 2026-12-27 and
approved its design on 2026-12-29. The controllers, the gallery, the forms
without JSON boxes and the C++ steps are the owner's wishes of 2026-12-29
and 2026-12-30. The owner accepted the changed results on 2026-12-30.

The decisions are in `docs/DECISIONS.md`. `docs/changes.md` gives each
result that changes, with its cause.

`CHANGELOG.md` 2.37.0 lists the changes from 2.36.0 (commit
`7823428`) to 2.37.0. RD1 runs from "Release 2.36.0 published" to "Release 2.37.0
prepared". The owner gave the brief of the ground link on 2026-12-27 and
approved its design on 2026-12-29. The payloads, the view of the cameras,
the sharper Earth and the order of quaternions are the owner's wishes of
2026-12-29.

The decisions are in `docs/DECISIONS.md`. `docs/changes.md` says for each
schema step that no number changes.

`CHANGELOG.md` 2.36.0 lists the changes from 2.35.0 (commit
`1bf506f`) to 2.36.0. RD1 runs from "Release 2.35.0 published" to "Release 2.36.0
prepared". The owner asked for Basilisk 2.13.0 on 2026-12-27. The other
large changes are the owner's wishes of 2026-12-27 and 2026-12-28. They are
the satellites, their arrays, the multi-body simulation and the 3D view.

The decisions are in `docs/DECISIONS.md`. `docs/changes.md` gives each
result that changes, with its cause.

`CHANGELOG.md` 2.35.0 lists the changes from 2.34.0 (commit
`8de74d5`) to 2.35.0. RD1 runs from "Release 2.34.0 published for Linux" to
"Release 2.35.0 prepared". The C++ parts answer the owner's report that
the app was slow. The Windows version follows the owner's rule that
nothing proprietary is in it. The orbit tools are the ideas GM-01 to
GM-08 of the review of NASA's GMAT, which the owner chose on 2026-12-27.
The detumble and the rotor modes are from the second review of NASA's 42.

The decisions are in `docs/DECISIONS.md`. `docs/changes.md` gives the
results that change (K-59), and says for each schema step that no number
changes.

`CHANGELOG.md` 2.34.0 lists the changes from 2.33.0 (commit
`4ee1a22`) to 2.34.0. RD1 runs from "Release 2.33.0 published" to "Release 2.34.0
prepared". They are the planned items that the owner put into this
release on 2026-12-26, before the rebuild in C++.

The decisions are in `docs/DECISIONS.md` and, for the budgets, in
`docs/developer/system-budget-decisions.md`. `docs/changes.md` gives the
one thermal result that changes, and says for each schema step that no
number changes.

`CHANGELOG.md` 2.33.0 lists the changes from 2.32.0 (commit
`2270b6f`) to 2.33.0. RD1 runs from "Release 2.32.0 published" to "Release 2.33.0
prepared". The lag fixes answer the owner's report of 2026-12-26 that
the app was slow. The sweep, the solve and the overrides finish the
audit's and the transparency design's planned work.

The decisions are in `docs/DECISIONS.md`.
`docs/changes.md` says for each schema step that no number changes.

`CHANGELOG.md` 2.32.0 lists the changes from 2.31.0 (commit
`b071b6c`) to 2.32.0. RD1 runs from "Release 2.31.0 published" to "Release 2.32.0
prepared". Most changes finish the reviews of December 2026: firmware
in the loop, transparency, NASA's 42, the 3D model editor, thermal,
workspaces and the audit. The trapped radiation page and rkf45's own
tolerance were agreed with the owner.

The decisions are in `docs/DECISIONS.md`.
`docs/changes.md` gives every change of a computed result with its
values before and after.

`CHANGELOG.md` 2.31.0 lists the changes from 2.30.0 (commit
`c445c89`) to 2.31.0. RD1 runs from "Release 2.30.0 published" to "Release 2.31.0
prepared". Most changes come from the reviews of December 2026:
workspaces, NASA's 42, the 3D model editor, thermal and transparency.
The integrator `dp87` was the owner's request, for ten-year orbit runs.
The others come from the backlog.

The decisions are in `docs/DECISIONS.md`.
`docs/changes.md` gives every change of a computed result with its
values before and after.

`CHANGELOG.md` 2.30.0 lists the changes from 2.29.0 (commit
`6c8a70a`) to 2.30.0. RD1 runs from "Release 2.29.0 published" to "Release 2.30.0
prepared". Reviews of December 2026 led to them: the thermal coherence
review, the review of NASA's 42 simulator and the workspaces review.
Their decisions are in `docs/DECISIONS.md`. `docs/changes.md` gives every
change of a computed result with its values before and after.

`CHANGELOG.md` 2.29.0 lists the changes from 2.28.0 (commit
`aa49263`) to 2.29.0. RD1 runs from "Release 2.28.0 published" to "Release 2.29.0
prepared". Reviews of December 2026 led to them: thermal, the 3D
model editor, flight software and SIL, and the start-up time. Their
decisions are in `docs/DECISIONS.md`. `docs/changes.md` gives every
change of a computed result with its values before and after.

`CHANGELOG.md` 2.28.0 lists the changes from 2.27.0 (commit
`7fb5fe2`) to 2.28.0. RD1 runs from "Release 2.27.0 published" to "Release 2.28.0
prepared". The reviews of December 2026 behind them (template detail,
Home, the visual sweep and UX/UI) give their findings in their decisions in `docs/DECISIONS.md`; `docs/changes.md` gives every
change of a computed result with its values before and after.

`CHANGELOG.md` 2.27.0 lists the changes from 2.26.0 (commit
`29b6ae2`) to 2.27.0. RD1 runs from "Release 2.26.0 published" to "Release 2.27.0
prepared". Four reviews of December 2026 led to them: thermal, the 3D
model editor, flight software and SIL, and visual comfort. Their
decisions are in `docs/DECISIONS.md`. `docs/changes.md` gives every
change of a computed result with its values before and after.

`CHANGELOG.md` 2.26.0 and 2.25.0 list the changes from 2.24.0 (commit
`12cc900`) to 2.26.0. RD1 runs from "Release 2.24.0 published" to "Release 2.26.0
prepared". The audit's 81 findings, each with its status and pull
request, are in `docs/audit/2026-12/AUDIT.md`; `docs/changes.md` gives
every change of a computed result with its values before and after.
The R2 slices have no entries of their own in RD1. Their story is in
`docs/DECISIONS.md` (TR-92 to TR-107), in `BACKLOG.md` ("Done") and in
the descriptions of the pull requests. In summary:

- **See the pipeline, R2 complete** (#400, #402, #404, #419, #422;
  TR-R2-05 to -09 and -12 to -22; decisions TR-92 to TR-107; design
  `docs/developer/transparency-design.md`, R2):
  - The build journal records each attribute that a template's build
    sets, 3311 of 3311, with its source and unit (TR-R2-05 to -09).
  - `spacemissionstudio pipeline` prints the pipeline as text, JSON or
    DOT; `run --out-dir` and `monte-carlo --case N --out-dir` write
    `pipeline.json`; the Log has a build summary (TR-R2-12).
  - Run › Pipeline has a table and a lane graph by spacecraft and
    task. Above 300 modules it shows one spacecraft at a time. It has
    the module inspector and a build before the run in a child process
    (TR-R2-13 to -17).
  - Explain's Simulation section (TR-R2-18); the field-usage map and
    the Inspector's Used by table (TR-R2-19, -20); "Configured by" of a
    series from the build journal (TR-R2-21); the model page, the
    how-to and the User Manual's parts (TR-R2-22).
- **The User Manual restructured** (#413, #423; DOC-50) into 18
  task-first chapters, in a **redesigned Help window** (#419; UI-57):
  the contents and a search, one chapter at a time, Back and Forward,
  Find in page; long contents titles wrap. The help window's
  screenshots show the new manual (#425).
- **The PDF editions in the installers** (#419; PDF-29). A release has
  11 files again.
- **CI and process:** CI runs once per commit of a branch, with
  pre-commit and the tests in shards. R2 has one release, at its end
  (#401; CI-1 to CI-4). Timing limits in the tests are
  the best of three runs (#403; TEST-1).
- **Designs and records:** firmware in the loop, its design and the
  owner's answers (#414, #420, #426; FIL-1 to FIL-12); the NEPTUNE plan,
  parked (#417); the records of R2 (#421, #426); the 2.24.0 publication
  (#408).

**Unchanged:** what runs compute. The golden outputs of the 47 templates
are unchanged, with the build journal on. Every scenario field, the
batch summary (format 1) and the project file's manifest (version 1)
are unchanged. `trace.json` keeps its format and keys.

**Changed in the interface** (ICD change record, 2.25.0): the new
command `pipeline` and the new file `pipeline.json` (ICD 5.3.3.12,
format 1). The `configured_by` list of a series in `trace.json` now
names what the build set on its module (TR-99). `api.run` builds with
the build journal and gives the same results.

**File format,** checked on the code with `git diff
spacemissionstudio-v2.24.0` (the tag, on `12cc900`):
- The scenario file stays at schema version 9. In
  `spacemissionstudio/schema/` only comments and field help changed
  (they name the manual's new chapters), and `field_usage.json` and
  `fields.used_by` were added. The 47 templates,
  `tests/data/scenario_hashes.json` and the 47 golden files are
  unchanged.
- `packaging/` adds `pdf_editions.py` (the check that an installer holds
  the PDF editions) and changes `build_deb.sh`, the Inno Setup script,
  `release_check.py` and `release_notes.py` for PDF-29.
  `packaging/constraints.txt` and `packaging/constraints-dev.txt` are
  unchanged, so the installers carry the same packages as 2.24.0.

**Compatibility:** the scenario file stays at schema version 9, so
2.24.0 and 2.25.0 open each other's files.

**Tests** on the release's code, Linux, Python 3.14:
- The test files that read the changed documents passed on the final
  files, `tests/test_pdf_docs.py` among them.
- The full suite was not run locally for this release. CI runs it on
  the release pull request and on `develop`, on Linux and Windows, and
  it is the reference.

Coverage was not measured again for this release.

**Still open:** K-19 (about 0.4 s), K-22, K-23 (smaller), K-24 (fixed
when a seed is set). Also K-25 to K-28, K-30, K-31 and K-34 to K-39.
Also K-41 to K-45 (K-44 partly fixed), K-47 to K-51 and K-56.

**Changes users notice:**
- Run › Pipeline with its table, graph, module inspector and build
  before a run;
- the command `pipeline` and `pipeline.json` in a run folder;
- the Inspector's Used by table and Explain's Simulation section;
- "Configured by" in the Calculation panel names what the build set;
- the User Manual's 18 chapters in the redesigned Help window;
- the PDF editions in the installation (Help › PDF Documents), not on
  the release page.

### 5.2 Known problems and limitations (G.2.1<5.2>)

**Known problems (no SPR system exists, so these stand in for SPRs):**

| # | Problem | Effect | Ref. |
|---|---|---|---|
| K-01 | Closed: the drag figures published before F-07 and F-09 (5-year runs, re-entry from 300 km, launch-delay sweep, altitude trade, disposal, templates 05 and 21) were re-measured on Basilisk 2.12.0. | – | `compliance/drag_remeasure.md`; HISTORY.md |
|  | Station-keeping and trade figures fall 12-20 %; HISTORY, the template 05 and 21 descriptions, the template 21 claim test and the drag make-up docstring now give the new values. |  |  |
|  | The bundled space weather has also changed since some were published, and the re-measurement does not separate the two; the disposal figures move both ways, not explained |  |  |
| K-02 | The drag case of V-04 has an unexplained 1.6 % decay difference from GMAT (within tolerance) | Drag results carry it | `phase3_log.md` |
| K-03 | The time argument is TDB, not TAI (F-05) | About 0.1 m/day in LEO | `phase3_log.md` |
| K-04 | Radius part closed (2026-10-19): Basilisk put the body's radius in place of the field file's (F-03), which scaled Mars's GGM2B J2 by 4.8e-4 and Earth's by 1e-7. | GM: 1.4e-8 (Earth) and 1.4e-6 (Mars) on the harmonic terms | `phase3_log.md` F-03 |
|  | The tool now rescales the coefficients so that the file's field is applied (`engine/gravity_field.py`, `tests/test_gravity_field.py`). |  |  |
|  | The field's GM is still the body's (D-07) |  |  |
| K-05 | Closed in 2.7.0 (#247): the tool no longer streams to an external viewer, so no live stream and no listening viewer exist. | – | security analysis S-06 (retired 2026-11-10) |
|  | Before: during a live stream the external viewer, a separate program, listened on port 5556; the tool opened no port. |  |  |
|  | Earlier issues of the security analysis wrongly said Basilisk binds 5556 and 5570 on all interfaces |  |  |
| K-06 | The Windows setup program has not been run by hand on a Windows machine; 1.1.0 to 1.3.0 ship it, built, installed silently and run on a GitHub Windows runner (K-12) | Unknown for interactive use | SValP 9 |
| K-07 | Closed (decision 19): SRS-P-09 and SRS-R-02 measured and met on the reference PC | – | SVR; `compliance/performance.md` |
| K-10 | Closed: the test suite failed on Windows (34 tests) and macOS (10 tests) in CI run 20. Four causes were tool defects (F-09 to F-12, fixed); the rest were tests that assumed Linux. Since commit `41b73b1c3` the suite passes on all three (2259 passed, 11 skipped, 0 failed; run 37854361784). The GUI has not been used by hand on Windows or macOS | – | SVR 4.6; `review_log.md` |
| K-11 | F-09, fixed: parallel runs could read a half-written space-weather file. Altitude trades with more than one worker and Monte Carlo runs with NRLMSISE-00 drag, made before the fix, may have used wrong solar activity | Those results are to be re-run | `review_log.md` F-09 |
| K-08 | Closed: the PNG/SVG export polled the page with overlapping asynchronous queries; a late timer tick read the cleared state (the CI tracebacks), and several answers could save the file twice. One query at a time now, late answers ignored (F-12) | – | `review_log.md` F-12 |
| K-09 | Closed (2026-10-19): 1054 of the 2314 unit and integration test functions had no docstring. Every one now has a docstring stating what it checks, read from its body; no test code changed (each file's syntax tree without docstrings equals the one before) | – | `SUITP_test_cases.md`; HISTORY.md |
| K-12 | The Windows setup program is built, installed silently and the installed tool run on a GitHub Windows runner (1.1.1: with an empty support-data cache, the GUI opened offscreen); the wizard has not been clicked through by hand and the GUI not opened on a real Windows machine, and an upgrade over an installed 1.1.0 has not been tried. | Unknown for interactive use on Windows | `docs/audit/2026-10/AUDIT.md` sections 5 and 6; `packaging/README.md` |
|  | The graceful SIL close (M15) has not run on Windows |  |  |
| K-13 | Closed: the bundled CelesTrak space weather (observations to 2025-07-20) was refreshed for this release: observations to 2026-10-11, updated 2026-10-12. | Drag on dates after 2026-12-06 uses CelesTrak's forecast until the file is fetched | `spacemissionstudio/data/spaceweather/README.md` |
|  | Refreshed again on 2026-10-19 for the next release: observations to 2026-10-18, CelesTrak's daily forecast to 2026-12-02, updated 2026-10-19 20:34 UTC. |  |  |
|  | Refreshed for 1.3.0 on 2026-10-26: observations to 2026-10-24, daily forecast to 2026-12-07, updated 2026-10-25 23:32 UTC (CelesTrak revised its values from 2026-09-09 and the monthly forecast's 2027-01 and 2027-02). |  |  |
|  | Results of drag runs dated after 2025-07-20 change, because observed solar activity replaces the earlier forecasts. |  |  |
|  | Not refreshed for 2.0.0, 2.1.0, 2.1.1, 2.2.0, 2.3.0, 2.4.0, 2.5.0 nor 2.6.0: on 2026-11-03, twice on 2026-11-04, three times on 2026-11-05, on 2026-11-08 and on 2026-11-09 CelesTrak reset or refused every connection from the environment the release was prepared in, so 2.0.0 to 2.6.0 carry 1.3.0's file (observations to 2026-10-24, forecast to 2026-12-07). |  |  |
|  | Refreshed for 2.7.0 on 2026-11-10: observations to 2026-11-09, daily forecast to 2026-12-24, updated 2026-11-10 21:33 UTC (CelesTrak revised its observed values from 2026-09-17 and NOAA the monthly forecast's 2027-01 to 2031-09, which no run uses while an MSFC prediction is there); drag on dates from 2026-09-17 to 2026-12-24 changes, no template does. |  |  |
|  | Refreshed for 2.8.0 on 2026-11-15: observations to 2026-11-14, daily forecast to 2026-12-29, updated 2026-11-15 20:37 UTC (CelesTrak reset the first two connections from this environment and answered the third); drag on dates from 2026-11-10 to 2026-12-29 changes, no template does (the golden outputs pass unchanged). |  |  |
|  | Not refreshed for 2.9.0: on 2026-11-16 CelesTrak reset all three connections from this environment, so 2.9.0 carries 2.8.0's file. |  |  |
|  | Not refreshed for 2.10.0: on 2026-11-17 CelesTrak reset the connection again, so 2.10.0 carries the same file. |  |  |
|  | Not refreshed for 2.11.0: later on 2026-11-17 CelesTrak reset the connection again, so 2.11.0 carries the same file. |  |  |
|  | Not refreshed for 2.12.0: the release was prepared without a refresh (not tried), so 2.12.0 carries the same file. |  |  |
|  | Refreshed for 2.13.0 on 2026-11-19: observations to 2026-11-18, daily forecast to 2027-01-02, updated 2026-11-19 17:33 UTC (CelesTrak answered the first connection; it revised its 81-day averages from 2026-10-08, and its monthly forecast now starts in February 2027, so the file has no row from 2027-01-03 to 2027-01-31, which NASA MSFC's prediction covers); drag on dates from 2026-10-08 to 2027-01-02 changes, no template does (the golden outputs pass unchanged). |  |  |
|  | NASA MSFC's November 2026 prediction is still the latest issue (checked on 2026-11-19). |  |  |
|  | Not refreshed for 2.13.1: it was refreshed for 2.13.0 the day before, so 2.13.1 carries 2.13.0's file. |  |  |
|  | Not refreshed for 2.14.0: on 2026-11-22 CelesTrak reset all three connections from this environment (the TLS handshake, `curl` error 35), so 2.14.0 carries 2.13.0's file; NASA MSFC's November 2026 prediction is still the latest issue (its page, checked on 2026-11-22, links `nov2026f10-prd.txt`). |  |  |
|  | Not refreshed for 2.14.1: on 2026-11-22 at 23:16 UTC CelesTrak again reset all three connections from this environment (`curl` error 35), so 2.14.1 carries 2.13.0's file; NASA MSFC's page still links `nov2026f10-prd.txt`, the bundled prediction. |  |  |
|  | Not refreshed for 2.14.2: on 2026-11-23 from 04:27 to 04:28 UTC CelesTrak again reset all three connections from this environment (`curl` error 35), so 2.14.2 carries 2.13.0's file; NASA MSFC's page still links `nov2026f10-prd.txt`. |  |  |
|  | Not refreshed for 2.15.0: on 2026-11-23 at 18:45 UTC CelesTrak again reset all three connections from this environment (`curl` error 35), so 2.15.0 carries 2.13.0's file; NASA MSFC's page, checked at the same time, still links `nov2026f10-prd.txt`, the bundled prediction. |  |  |
|  | Not refreshed for 2.16.0: on 2026-11-24 at 20:58 UTC CelesTrak reset the one connection tried from this environment (`curl` error 35; not tried again), so 2.16.0 carries 2.13.0's file. |  |  |
|  | Not refreshed for 2.17.0: on 2026-11-29 at 23:33 UTC CelesTrak reset the one connection tried from this environment (`curl` error 35; not tried again), so 2.17.0 carries 2.13.0's file; Scenario › Environment now names the file a run will read. |  |  |
|  | Not refreshed for 2.18.0: on 2026-11-30 at 07:23 UTC CelesTrak reset the one connection tried from this environment (`curl` error 35; not tried again), so 2.18.0 carries 2.13.0's file. |  |  |
|  | Not refreshed for 2.19.0: on 2026-12-01 at 09:36 UTC CelesTrak reset the one connection tried from this environment (`curl` error 35; not tried again), so 2.19.0 carries 2.13.0's file. |  |  |
|  | Refreshed for 2.20.0 on 2026-12-06: observations to 2026-12-05, daily forecast to 2027-01-19, updated 2026-12-06 19:32 UTC (CelesTrak answered the first connection, at 20:03 UTC; it revised its values from 2026-10-10, and its monthly forecast starts in February 2027, so the file has no row from 2027-01-20 to 2027-01-31, which NASA MSFC's prediction covers); drag on dates from 2026-10-10 to 2027-01-19 changes, no template does (the golden outputs pass unchanged). |  |  |
|  | NASA MSFC's December 2026 prediction (`dec2026f10-prd.txt`) was published before 2.20.0 was prepared; it is not bundled (K-55). |  |  |
|  | Refreshed for 2.21.0 on 2026-12-07: observations to 2026-12-06, daily forecast to 2027-01-20, updated 2026-12-07 18:35 UTC (CelesTrak answered the first connection, at 18:57 UTC; it revised its values from 2026-10-27 and the 81-day means of its monthly forecast for February to April 2027; the file has no row from 2027-01-21 to 2027-01-31, which NASA MSFC's prediction covers); drag on dates from 2026-10-27 to 2027-04-30 changes, no template does (the golden outputs pass unchanged). |  |  |
|  | NASA MSFC's December 2026 prediction is bundled from 2.21.0 (K-55, closed). |  |  |
|  | Not refreshed for 2.22.0: on 2026-12-08 from 06:49 to 06:50 UTC CelesTrak reset all three connections from this environment (`curl` error 35), so 2.22.0 carries 2.21.0's file. |  |  |
|  | Refreshed for 2.23.0 on 2026-12-08: observations to 2026-12-07, daily forecast to 2027-01-21, updated 2026-12-08 15:34 UTC (CelesTrak answered the first connection, at 15:57 UTC; it revised its values from 2026-10-28 and the monthly forecast to 2027-04); the golden outputs of the 47 templates pass unchanged. |  |  |
|  | Not refreshed for 2.24.0: 2.23.0's file was one day old. |  |  |
|  | Not refreshed for 2.25.0: on 2026-12-11 CelesTrak reset all three connections from this environment (`curl` error 35, the last two at 12:20 and 12:21 UTC), so 2.25.0 carries 2.23.0's file (observations to 2026-12-07, daily forecast to 2027-01-21). |  |  |
|  | Users fetch the current one in the app (Home's reference-data card, **Settings › Reference data**) or with `spacemissionstudio spaceweather-download` |  |  |
| K-14 | Addressed, under watch: platform test failures. | Windows: an altitude trade with several workers may have failed with an unexplained error; a recurrence now names the error. macOS: the wide-screen layout was not checked in CI until PR #73 | PR #64 and #65 comments |
|  | On Windows, two tests fail intermittently in CI (PR #64, 2026-10-14; each passed on the same commit in another run). |  |  |
|  | `test_the_altitude_trade_runs_its_altitudes_in_parallel_processes`: a worker hit a Basilisk error whose exception cannot be pickled, so its message is lost (cause not yet known; suspected: the cached space-weather file opened by one worker while another replaces it). |  |  |
|  | `test_a_step_without_deadline_waits_while_earlier_steps_are_still_answered`: its fake flight software went over the 0.3 s step timeout on a loaded runner (a test margin). |  |  |
|  | On macOS (PR #65, 2026-10-14), `test_forms_stay_at_a_readable_width` and `test_a_template_row_keeps_its_customize_button_close` fail their own precondition: Qt's `cocoa` platform fits the 2560 x 1440 test window to the runner's screen, so the page is 618 px wide and there is no wide screen to check (a test set-up problem, not the layout). |  |  |
|  | Fixed on the ROE branch (PR #73, commit `f601576c1`, 2026-10-18): the test window is laid out with `WA_DontShowOnScreen`, which the screen does not constrain, and the fixture asserts its 2560 x 1440 size; macOS CI then passed both (3347 passed, 0 failed, 11 skipped, run 39165811899). |  |  |
|  | On the release commit `f288e0c73` (run 38633749308) Windows passed (3224 passed, 16 skipped) and macOS failed these two (3229 passed, 2 failed, 11 skipped). |  |  |
|  | By the user's decision 1.0.0 is a Linux release; Windows and macOS are fixed and released later. |  |  |
|  | Windows pair addressed on 2026-10-18 (after PR #73): the SIL test's step timeout is 1 s against 30 ms answers (it was 0.3 s against 20 ms), and the altitude trade's lost message is a confirmed bug, now fixed: Basilisk's `BasiliskError` cannot be pickled (its module `_bskLogging` does not import by that name), so any Basilisk error in a worker arrived as a pickling error. |  |  |
|  | Workers now send such an error as a `BudgetError` with its type, message and traceback. |  |  |
|  | The suspected cause is removed too: a complete space-weather file is no longer replaced by a second worker's copy, which on Windows could meet the first worker opening it. |  |  |
|  | The Basilisk error behind the 2026-10-14 failure was never seen, so its cause is not confirmed; if it recurs, its message now shows. macOS, 2026-10-19 (PR #75, run 39218996167): `test_the_keys_work_where_results_has_the_focus` timed out waiting for its window to become active (passed on the PR's previous commit). |  |  |
|  | On macOS activation is per application, and the parallel test workers are separate processes whose windows can keep it from this one; the test now sets Qt's active window itself (`QApplication.setActiveWindow`), which is what the shortcut map checks. |  |  |
|  | Not reproducible on Linux (offscreen activates every shown window); confirmed only by the next macOS CI runs. |  |  |
|  | Windows, 2026-10-19 (PR #76, job 118026573080): `test_thousands_of_dropped_steps_never_block_the_link[tcp]` failed with "the flight software took no STEP for 10 s" at step 16172 of 20000; the other Windows job on the same commit and the one re-run passed. |  |  |
|  | The fake flight software was waiting to read when the link closed, so the simulation side's send found the socket not writable for 10 s, or did not run for that long. |  |  |
|  | Cause not confirmed: not reproduced on Linux in 60 runs under CPU overload. |  |  |
|  | A related defect was confirmed and fixed: `SocketTransport.send` gave up as soon as its time had run out, before trying the socket again, so a stall of the simulation's own process counted as the flight software's silence. |  |  |
|  | The send now counts its time from the last bytes the peer took and tries once more without waiting before it gives up (`test_a_stall_of_this_process_is_not_the_peers_silence`, which fails on the previous code). |  |  |
|  | Whether this was the Windows failure is confirmed only if it does not recur. |  |  |
|  | It recurred on 2026-10-21 (PR #90, job 119083739177, on the 1.1.1 release commit `9dca37d5f`): the same message at step 10907 of 20000, and again the fake flight software was waiting to read when the link closed. |  |  |
|  | So the send's stall handling was not the cause, and the cause is still not known. |  |  |
|  | Not a Basilisk thread holding Python's interpreter lock: a Basilisk run in a second thread let the other thread run at least every 0.03 s (measured on Linux). |  |  |
|  | Only this test has shown it (20000 steps, every one dropped, over TCP on a Windows runner); it may also stop a Windows SIL session that drops thousands of steps, with "the flight software took no STEP for 10 s". |  |  |
|  | Not reproduced since (PR #91, 2026-10-21): the test alone passed 240 times on `windows-latest` (four workers side by side, two processes keeping the CPU busy) and the whole suite passed seven times on Windows (six runs of the new workflow "SpaceMissionStudio SIL stress (Windows)" and the platforms job). |  |  |
|  | On a stall the test now fails with the state of both ends of the link: frames sent and dropped, bytes received and not read, the socket buffer sizes, what the fake flight software last did, when, and its stack, and the last `select()` calls of the send. |  |  |
|  | The next recurrence names its cause. |  |  |
|  | It recurred three times on 2026-10-27 (runs 40526819275 and 40543074495, twice) and named it: every `select()` of the stalled send saw the socket readable and not writable, the fake flight software alive and reading its backlog (12462 frames sent, 4568 read). |  |  |
|  | The send's 10 s limit counted only bytes the peer took, and Windows reopens a full receive window only once the reader has freed much of it, so a peer that was answering looked silent. |  |  |
|  | Fixed in 2.0.0 (#128): bytes the peer sends count too (`SocketTransport.send`); `test_a_peer_that_keeps_answering_is_not_silent` fails without the fix |  |  |
| K-15 | Fixed (2026-10-19): a run around, or with a third body, `mars` or `jupiter` passed validation and then failed. | A scenario with `mars` or `jupiter` could not be run, and in the GUI closed the app; no result was ever produced with them | `tests/test_central_bodies.py`; HISTORY.md |
|  | The bundled DE430 ephemeris has the Mars and Jupiter system barycentres, not the planets: a `mars` run stopped the whole process with `SPICE(SPKINSUFFDATA)` (the GUI runs in its own process, so the app closed), and Basilisk has no body named `jupiter`. |  |  |
|  | The schema now offers `mars barycenter` and `jupiter barycenter` (Basilisk gives them the planet's mass and radius) and refuses the two old names with the one to use; a test flies every offered body |  |  |
| K-16 | Fixed (2026-10-19): a thermal sensor's heat balance used the solar flux at Earth's distance from the Sun on the epoch, whatever the central body. | Thermal sensors around the Sun, Mercury or Venus ran too cold, and around Mars, Jupiter or Eros too hot: around Mars on 2030-01-01 they absorbed 1408 W/m^2 instead of 713 W/m^2. Runs around Earth or the Moon are unchanged | `tests/test_sensor_thermal_flux.py`; HISTORY.md |
|  | Basilisk's `sensorThermal` assumes 1366 W/m^2 at any distance, and the tool's correction of it took Earth's flux. |  |  |
|  | The flux is now the one at the spacecraft's own distance from the Sun when the run starts (SPICE), for every central body |  |  |
| K-17 | Fixed (2026-10-19): coarse sun sensors read the Sun in the planet's shadow. | In eclipse, sun-sensor telemetry was as in sunlight (template 14: 0.73 in Earth's shadow, now 0.0), and the CSS sun-heading estimate kept the true Sun direction, which real sensors cannot see. Runs that never enter a shadow are unchanged | `tests/test_template_claims.py::test_14_css_estimate_settles_on_the_sun_axis_and_is_lost_in_the_shadow`; HISTORY.md |
|  | Basilisk's `coarseSunSensor` takes the eclipse as an optional input and, with it unlinked, counts itself fully lit; the tool linked it for thermal sensors and solar panels but not for sun sensors. |  |  |
|  | Both the per-sensor telemetry and the cluster behind the CSS sun-heading estimate now take the spacecraft's eclipse message |  |  |
| K-18 | Fixed in 1.1.0 (2026-10-20, before its publication): a Monte Carlo batch started from the GUI with `thread_count` 1 (the default, and template 09) failed every run. | In 1.0.0 and the first 1.1.0 candidate, GUI batches with one thread produced no results ("N of N runs failed"). The command line runs batches on its main thread and is not affected; with more than one thread each case runs in a pool process, so GUI batches should not have been affected either (read from the controller, not re-run on 1.1.0). Found by the UI screenshot harness | `tests/gui/test_run_worker.py::test_monte_carlo_worker_runs_a_single_thread_batch`; HISTORY.md |
|  | Basilisk's `MonteCarlo.Controller` calls `signal.signal()` at the start of each case, which Python allows only on a process's main thread, and with one thread the controller runs the cases in the calling process: the GUI's worker `QThread`. |  |  |
|  | The GUI now runs the batch in a spawned child process (`gui/monte_carlo_process.py`); Basilisk is unchanged |  |  |
| K-19 | Limitation (2026-10-20, re-measured 2026-10-22): applying a theme (Settings › Appearance, or a change of the desktop's scheme with System) took about 2.0-2.1 s on a main window with template 23 open, against 6.1 s for the interface before the overhaul on the same machine (`docs/ui/BEFORE_AFTER.md`). Re-measured 2026-12-25 (audit LIM-2, offscreen on one idle Linux container): 0.65-0.9 s on the empty window, 1.2 s with template 01 or 07 open. | The window does not respond for that time after a theme change | `docs/DECISIONS.md` M1, M9; `docs/ui/BEFORE_AFTER.md` |
|  | Re-measured 2026-10-26 after a fix (every switch set the Fusion style again, a second restyle of every widget): 1.0-1.2 s with the same probe, against 2.0-2.2 s for the code before the fix in the same session; about 0.5 s in a session that has not opened the spacecraft editor dialog. |  |  |
|  | After 1.3.0 (2026-10-26), the hidden spacecraft form kept for messages' titles (about 1,000 widgets) is no longer kept: 359 ms against 532 ms with every template opened, then template 23. |  |  |
|  | The overhaul brief's target is 0.1 s. |  |  |
|  | Qt re-polishes every widget under the application style sheet, shown or not, at a fixed cost per widget (a one-rule sheet takes about 0.3 s of it) |  |  |
| K-20 | Fixed in 1.1.1 (2026-10-20): the 1.1.0 installers built a virtual environment while installing. | 1.1.0: no install on a Windows machine without Python 3.11 on `PATH`; no offline install; Linux users other than root had to download the kernels | `packaging/README.md`, "The bundled Python"; HISTORY.md |
|  | The setup program stopped before its wizard when no Python 3.11 was on `PATH` ("SpaceMissionStudio needs Python 3.11 or later, which was not found"), and both needed internet access. |  |  |
|  | The `.deb`'s `postinst` also fetched the SPICE kernels as root, into root's own cache (`~/.cache/bsk_support_data` of root), so every other user had no kernels until they downloaded them. |  |  |
|  | The 1.1.1 installers carry their own Python and the data, in the folder Basilisk's `dataFetcher` reads for every user |  |  |
| K-21 | Fixed (2026-10-21): `test_autosave.py::test_read_with_no_recovery_file_returns_none` failed now and then on Windows CI (PR #89). | None for users | `docs/ui/TEST_CHANGES.md`; HISTORY.md |
|  | A main window an earlier GUI test had left open kept its 30 s autosave timer; pytest-qt processes Qt events after each test's set-up, so the overdue tick wrote that window's scenario into the recovery file that the test had pointed at its temporary folder the moment before. |  |  |
|  | Reproduced with a window holding template 22, as in the failure; the test now stops such timers first. |  |  |
|  | A test defect: the app writes its recovery file only where it should |  |  |
| K-22 | Open (2026-10-21): on Windows CI a test worker crashed with "Windows fatal exception: access violation" in `tests/gui/test_template_wizard.py::test_wizard_is_sized_to_fit_its_own_busiest_page_not_a_flat_default[17_fuel_tank_depletion.json]` (PR #91, job 119157936897, commit `895ebcb96`); the other 3557 tests passed. | A crash of this kind could also end the app on Windows; none has been reported | PR #91 comment; HISTORY.md |
|  | The Python stack ends in pytest's call of the test, with no frame inside it, so the crash came in native code as the test returned, most likely when Python freed a Qt object whose C++ side Qt had already deleted. |  |  |
|  | Seen once: the other seven whole-suite Windows runs of the same commit passed, and the file passed three times on Linux. |  |  |
|  | The test and the wizard did not change in that PR. |  |  |
|  | Cause not known |  |  |
| K-23 | Limitation (2026-10-22): some actions hold the window for longer than the 50 ms the UI overhaul aims at, measured on one Linux container: opening a template 156-463 ms, the first visit to a spacecraft page 456 ms and the spacecraft editor dialog 381 ms (the editor is built at once; re-measured 2026-10-26 with the page built a section at a time: 157-168 ms, against 403 ms for the code before the change in the same session; the dialog used on its own still builds every section), the end of a run 474 ms (the results, the events and the garbage collector's full collections). Re-measured 2026-12-25 (audit LIM-2, same probe as K-19): opening template 01 or 07 349-515 ms in two or three blocks of up to 300 ms, the first visit to a spacecraft page 558-662 ms in blocks of up to 256 ms. | The window does not respond for that time | `docs/ui/BEFORE_AFTER.md`; `docs/DECISIONS.md` M9 |
|  | Re-measured 2026-10-26 after 1.3.0, every template opened in turn: 72-134 ms (median 94 ms), against 82-459 ms (median 111 ms) for the code before the change in the same session; a scenario loaded is checked once, and the titles for spacecraft messages are prepared after start-up in turns of up to 0.13 s, once per process. |  |  |
|  | The end of a run, re-measured 2026-10-26 after 1.3.0 (template 23, the longest stall of a 2 ms heartbeat): the first run of a session 191-244 ms before plotly's figure classes were loaded in a worker after start-up, 27-38 ms after; later runs 31-52 ms before, 31-35 ms after. |  |  |
|  | Most are shorter than before the overhaul on the same machine; opening template 23 a second time measured 222 against 175 ms, one run each |  |  |
| K-24 | Fixed when a seed is set, in 2.15.0 (2026-11-23, #313, decision MC-20): the optional `monte_carlo.seed` (scenario schema 7) reseeds each run's NumPy and Python generators from the batch seed and the run index after Basilisk's own seeding and before the draws, so another seed gives other draws and the same seed the same draws (with one process or many; `tests/test_monte_carlo.py`). | Without a seed, run k of every batch gets the same dispersed values; within a batch every run differs, as it should. Set a batch seed for an independent batch | Audit E5; `HISTORY.md` "Random seeds" and "Monte Carlo phase B, part 1"; `docs/DECISIONS.md` MC-20, MC-21 |
|  | Without a seed the limitation below remains, on purpose, so that earlier batches and the golden files stay as they are. |  |  |
|  | Limitation (2026-10-28): two Monte Carlo batches of the same scenario draw the same samples. |  |  |
|  | Basilisk's Monte Carlo controller seeds Python's and NumPy's generators with the run number times 10 (`src/utilities/MonteCarlo/Controller.py`, `np.random.seed(simParams.index * 10)`) before a run's dispersions and model seeds are drawn, and disperses every model's seed itself, so `sim_settings.seed` does not change a batch. |  |  |
|  | Not fixed from SpaceMissionStudio: the seeding is in Basilisk's controller, which this project does not change |  |  |
| K-25 | Mostly closed (2026-12-27): with Basilisk 2.13.0 the installers ship pillow 13.0.0, and one advisory is left (CVE-2026-137940, not reached). Before that: limitation (2026-10-28): the installers shipped pillow 12.2.0, which has 52 published advisories (pip-audit; 13 fixed in 12.3.0, 39 in 13.0.0). | None found in what the app does; a script block that opened an image with pillow would be exposed | `packaging/audit-exceptions.txt`; HISTORY.md "Dependency security" |
|  | Basilisk 2.12.0 required pillow <= 12.2.0, so no fixed version could be installed with it. |  |  |
|  | Every advisory is about decoding a crafted image file; neither SpaceMissionStudio nor the Basilisk modules it uses decodes an image with pillow (searched: no Image.open, imread or imsave), and pillow is loaded only because Basilisk imports matplotlib. |  |  |
|  | CI's pip-audit accepts exactly these (`packaging/audit-exceptions.txt`) and fails on any other. 2026-11-11: 65 accepted. |  |  |
|  | One, PYSEC-2026-4363 (CVE-2026-112902, fixed in 13.0.0), is about encoding instead: the TIFF encoder can leak process memory into a compressed TIFF written from crafted metadata; neither writes a TIFF, or any image, with pillow (the plots are saved as PNG or SVG by plotly.js); it stopped the 2.7.0 release run and was accepted in #252. |  |  |
|  | 2026-11-15: 67 accepted; two more TIFF ones, both fixed in 13.0.0, were accepted in #260 for the same reason: CVE-2026-128067 (GHSA-xcvg-w56q-r89m), the libtiff encoder reading or writing past a heap buffer when saving a compressed TIFF whose tags override the image size, and CVE-2026-128066 (GHSA-wqgw-9xfh-qf2g), opening a crafted TIFF or EXIF block taking thousands of times its size in memory. |  |  |
|  | 2026-12-25: 68 accepted; CVE-2026-137940 (GHSA-rr9w-vmjp-9cg9), fixed in 13.1.0 (not yet released), was accepted in PR 547: ImageMath's integer divide and modulo crash the process on INT32_MIN divided by -1 from a crafted mode "I" image; nothing installed calls ImageMath (pillow's own GIF writer uses it with max and multiply only, and nothing here writes a GIF with pillow). |  |  |
|  | The repository's one pillow user, `scripts/prepare_mission_view_textures.py` (a maintainer's script, not shipped), opens two PNG textures after checking their SHA-256 |  |  |
| K-26 | Limitation (2026-11-03): 1.3.1 and earlier do not open a scenario file saved by 2.0.0. | A team updates together; a file saved by 2.0.0 and sent to a 1.x user does not open | `CHANGELOG.md` 2.0.0, Who should update |
|  | They refuse any key they do not know, and 2.0.0 saves fields added since, starting with `sim_settings.seed` (audit E5), which it always writes: 1.3.1's `load_scenario` refused all 31 templates as 2.0.0 saves them ("malformed scenario structure (SimSettings.__init__() got an unexpected keyword argument 'seed')"). 2.0.0 opens every 1.x file (its 31 templates as 1.3.1 saved them load) |  |  |
| K-27 | Limitation (2026-11-04): 2.0.0 does not open a scenario file saved by 2.1.0 that uses a field added since: a mount, model equipment, a stowed pose, a material or maturity, model analyses, face properties, a mass budget or launcher, or an IDM-CIC import (`source_id`, an import record of target `model`). | A file using the new fields, sent to a 2.0.0 user, does not open | `CHANGELOG.md` 2.1.0, Who should update |
|  | It refuses unknown keys, naming the first ("spacecraft[0].sensors[0]: unexpected field 'mount', not one this version knows"; "spacecraft[0].model.parts[0]: unexpected field 'subsystem'..."). |  |  |
|  | Every new field is written only when set, so a file that uses none opens: checked with 2.0.0's code on the 32 templates as 2.1.0 saves them (31 open; template 32, which uses mounts, is refused). 2.1.0 opens every 2.0.0 file |  |  |
| K-28 | Limitation (2026-11-04): the IDM-CIC import is verified against hand calculations on a synthetic model (`tests/test_idm_import.py`), not against IDM-CIC's own mass, centre-of-gravity and inertia report, which no example model stores. | Mass properties of models with assumed or unsupported shapes are approximate, as their summary says | `docs/developer/idm-cic-integration.md` sections 12 and 14; `docs/reference/limitations.md` |
|  | Some conventions are assumed and reported in each import's summary (the extruded shapes' corner, sphere and torus centres, inward thicknesses, the tank's straight part). |  |  |
|  | Unsupported shapes (STEP, Collada, pipes, labels, intersections, section planes) become point masses; a typed-in inertia, margins and maturity levels are reported, not applied. |  |  |
|  | The IDM-CIC licence was not available to review; the reader uses the format's published description only |  |  |
| K-29 | Fixed in 2.1.1 (2026-11-04), reported by the user on 2.1.0: (1) the 3D model editor was a modal dialog of the main window; GNOME attaches a modal dialog to its parent, so dragging the editor dragged the whole application. | 2.1.0: the editor could not be moved apart from the main window; no IDM-CIC import into a scenario opened from a template; a confusing battery unit in the external viewer. Workaround in 2.1.0: save a template-based scenario as your own file before importing | `CHANGELOG.md` 2.1.1; `docs/ui/TEST_CHANGES.md`; HISTORY.md |
|  | (2) A scenario opened from a built-in template has the templates' folder as its folder, so the IDM-CIC import wrote its meshes there: "Permission denied" in an installed copy, the repository's templates in a source checkout. |  |  |
|  | (3) That failed import had already added its parts, which named a mesh file the model did not have, so the editor's OK refused the model ("mesh_index must name one of the model's 0 mesh file(s)"). |  |  |
|  | (4) The external viewer's battery panel showed watt-seconds ("2520000 / 2520000 W-s" for 700 Wh), the numbers Basilisk's battery message carries. |  |  |
|  | Each fix has a test that fails on 2.1.0's code |  |  |
| K-30 | Limitation (2026-11-05): 2.2.0 does not open a scenario file saved by 2.3.0 in which an IDM-CIC import added devices or set the power budget: its import record's target (`devices`, `power`) is one 2.2.0 does not know ("imports[1].target must be one of ('orbit', 'model')"). | A file using them, sent to a 2.2.0 user, does not open | `CHANGELOG.md` 2.3.0, Who should update |
|  | Checked with 2.2.0's code on three files saved by 2.3.0 after an IDM-CIC import: the model only (opens), devices added (refused), the power budget set (refused). 2.3.0 opens every 2.2.0 file |  |  |
| K-31 | Limitation (2026-11-05): a spacecraft whose body frame origin 2.4.0 put at the centre of gravity (`idm-import --origin cog`) opens and validates in 2.3.0, but a re-import of its IDM-CIC model in 2.3.0, which does not know the recorded origin, puts the model's parts and point masses back in the body element's frame and leaves the other positions (devices, facets, tank) at the centre of gravity's: the spacecraft's positions no longer agree. | A team re-importing in 2.3.0 a file saved by 2.4.0 with the origin at the centre of gravity | `CHANGELOG.md` 2.4.0, Who should update |
|  | Checked with 2.3.0's code on the devicesat fixture: after the re-import the centre of mass is 0.447 m from B and the gyro where 2.4.0 put it |  |  |
| K-32 | Closed in 2.7.0 (#247): the tool no longer starts any external viewer, so none the user chooses runs from it. | A user who starts AVS Lab's external viewer may send usage data to Unity | security analysis S-05; `CHANGELOG.md` 2.6.0, Removed |
|  | Before, limitation (2026-11-09): the external viewer that AVS Lab publishes has Unity Analytics switched on (its project settings, Unity's analytics libraries, AVS Lab's Unity project ID and Unity's event addresses, read from the program on 2026-11-09; it was not run, so what it sends was not measured). |  |  |
|  | 2.6.0 no longer downloads or looks for the external viewer and ignores a copy an earlier version downloaded; an external viewer that the user chooses in its page of **Settings** is still started, as a separate program outside the tool's network rules. |  |  |
|  | A build of the external viewer without analytics was prepared (in a fork of the owner's account, branch `sms/telemetry-free-build`) and parked: it needs a Unity licence, and **Results › 3D View** replaces the need |  |  |
| K-33 | Closed in 2.9.0 (2026-11-16, #264). | 2.7.0 and 2.8.0: drag after CelesTrak's daily forecast uses the October 2026 prediction unless the study sets its own file (**MSFC prediction**, Scenario › Environment) | `spacemissionstudio/data/spaceweather/README.md`; `CHANGELOG.md` 2.7.0, Known limits |
|  | Limitation from 2026-11-10: the bundled NASA MSFC solar-cycle prediction is the October 2026 issue (`oct2026f10-prd.txt`). |  |  |
|  | The November 2026 issue (`nov2026f10-prd.txt`) was published before 2.7.0 was prepared; it moves the 2030 values a little (January 2030 at the 50th percentile: F10.7 74.1 sfu and Ap 11.3, were 74.2 and 11.5), so adopting it changes every template's drag and golden outputs, and is the owner's decision, not taken for the release. |  |  |
|  | Still so for 2.8.0 (2026-11-15). |  |  |
|  | Closed by the owner's decision on 2026-11-16: 2.9.0 bundles the November 2026 issue; the lifetimes over a year move, and the runs starting after CelesTrak's forecast by millimetres (`docs/changes.md`) |  |  |
| K-34 | Limitation (2026-11-16): 2.8.0 does not open a scenario file saved by 2.9.0 that has a thermal model. | A team that shares files with a thermal model updates together | `CHANGELOG.md` 2.9.0, Who should update |
|  | It refuses unknown keys by name: "malformed scenario structure (spacecraft[0]: unexpected field 'thermal', not one this version knows)". |  |  |
|  | Checked with 2.8.0's code (`db58ba6`) on the 34 templates as 2.9.0 saves them: the 32 without a thermal model open and validate with no message, templates 33 and 34 are refused |  |  |
| K-35 | Limitation (2026-11-16): the thermal model is for preliminary design: one isothermal node per part, no shading between parts or by the flexible arrays (the analysis names the faces another part can shade), diffuse grey optics, no fluid loops, phase-change materials or coolers, heater power not drawn from the battery, no electrical power taken out of the cells' sunlight, Earth and Mars only. | Faces that can be shaded are warmer than they would be; end-of-life optics and conductivities are the user's to give | `docs/reference/limitations.md`, "Thermal analysis"; `docs/developer/thermal-decisions.md` T-06, T-37, T-38 |
|  | The library has beginning-of-life optics (three coatings with UV-aged values) and no conductivities: NIST's property fits could not be reached from the build environment, and no other reachable source gave them (T-38). |  |  |
|  | A flexible array's albedo is taken at its initial angle (T-37) |  |  |
| K-36 | Limitation (2026-11-17): 2.9.0 does not open a scenario file saved by 2.10.0 that has an `operations` section. | A team that shares files with an operations plan updates together | `CHANGELOG.md` 2.10.0, Who should update |
|  | It refuses unknown keys by name: "malformed scenario structure (the scenario: unexpected field 'operations', not one this version knows)". |  |  |
|  | Checked with 2.9.0's code (`8646823`) on the 36 templates as 2.10.0 saves them: the 34 without an `operations` section open and validate with no message, templates 35 and 36 are refused |  |  |
| K-37 | Limitation (2026-11-17): the operations planner's models are simpler than the simulation: a one-axis slew model of the controller (planned to half the convergence threshold, O-25), the panel's angle to the Sun from the planned attitude, resources at the geometry's step (O-26); no weather or clouds, conjunctions, a ground network's costs or bookings, or binary telecommands. | **Fly and verify** says how far the simplifications matter for a spacecraft; an AEM reader that assumes the other direction gets the inverse rotation | `docs/reference/limitations.md`, "Operations planning"; `docs/developer/operations-planning-decisions.md` O-20, O-25, O-26 |
|  | Without the IERS Earth orientation files the geometry is about 10 km off on the ground (IAU_EARTH in the run), so a window at a limit can hold an image or not: template 35 plans 17 or 18 of 23 images. |  |  |
|  | A week of template 35 takes about 40 s to plan with 20 improvement steps, more than the design's aim (a few seconds), and about ten minutes to fly. |  |  |
|  | The AEM's rotation direction (EME2000 to the body) follows the CCSDS NDM/XML schema and version 1's convention; the Blue Book could not be read to confirm it (O-20) |  |  |
| K-38 | Limitation (2026-11-17): 2.10.0 and earlier do not open a scenario file saved by 2.11.0, with or without a `budgets` section: 2.11.0 saves every file at schema version 5 (B-01), and an older version refuses a newer schema version. | A team that shares scenario files updates together; a user of 2.10.0 or earlier still opens every file those versions saved | `CHANGELOG.md` 2.11.0, Who should update; `docs/changes.md`, 2026-11-17 |
|  | 2.10.0's message: "scenario file is schema_version 5, but this build of SpaceMissionStudio only understands up to version 4 -- upgrade SpaceMissionStudio to open it, or use the version that wrote it." (its `validate` command prints it after "INVALID:" and exits with status 1). |  |  |
|  | Checked with 2.10.0's code (`b074260`) on the 36 templates as 2.11.0 saves them and a file with a `budgets` section: all 37 are refused with that message. 2.11.0 opens and validates the 36 templates as 2.10.0 saves them (version 4) with no message |  |  |
| K-39 | Met for 2.34.0 (2026-12-26), but the last point; limitation from 2.11.0 (2026-11-17): phase 1 of the System Budget Studio merge. | From 2.34.0 none for the run and the report; before: the budgets are a design check beside the run, not an input of it | `docs/user-manual/budgets.md`; `docs/developer/system-budget-phase1-design.md`; `docs/developer/system-budget-decisions.md` B-08, B-25, B-27 to B-40 |
|  | From 2.34.0 the system modes can be the run's bus load (`budgets.run`), and one report holds the budgets (`budgets --report`). The run still takes `dry_mass_kg`, not the list's masses. |  |  |
|  | Before 2.34.0 the run does not use the `budgets` section: it takes `dry_mass_kg` and the constant bus load. |  |  |
|  | Before 2.34.0 no budget report is exported: each Budgets page copies its table as CSV with the provenance, and `budgets --csv` prints the totals (B-25). |  |  |
|  | An IDM-CIC model gives no converter efficiency, distribution loss or power margin, so `idm-import --budgets` writes them as placeholders, and the power at the source stays unknown until the user sets them (B-08) |  |  |
| K-40 | Met in 2.16.0 (2026-11-24, #321); partly met in 2.14.2 (2026-11-23, `29bbdb5`). | None from 2.16.0; before: on a computer without a graphics card the window could wait for the 3D View's software drawing after each change of the view's size (up to 64 to 73 ms of the GUI thread on the Windows runner; design rule 6: about 50 ms at most) | HISTORY.md, "2.12.0 windows and views: breakout windows", "2.14.2: the Budgets area shows quickly", "Release 2.14.2 published" and "The 3D View's move: the GUI thread first"; `docs/ui/TEST_CHANGES.md`; `docs/DECISIONS.md`, "The GUI thread outranks the 3D View's software drawing"; `BACKLOG.md`, "Done" |
|  | Was a limitation (2026-11-18): on a slow Windows machine the Budgets area took 50 ms or more of the GUI thread to show; on the Windows CI runner each move into its own window or back took 50 to 81 ms, on Linux 10 to 11 ms. |  |  |
|  | **Cause found:** the Equipment page's word-wrapped note made the area's page report a height for width, and Qt's stacked layout then asked every area's page, the hidden ones too, for its height at each show (on Linux, without the note's height for width, the show took 0.4 ms instead of 8 to 11 ms). |  |  |
|  | `shell.AreaPage` now reports none; the area shows in about 1 ms on Linux, and a move takes 3 to 5 ms. |  |  |
|  | The move test's limit is a plain 50 ms again and passed on the Windows runner (CI run 45109373728); a new test checks that no hidden area is asked its height. |  |  |
|  | **Partly met in 2.14.2:** in the release workflow (run 45148067729, attempt 1) the 3D View's slowest move took 64.0 ms, and 72.7 ms when timed again. |  |  |
|  | **Second cause found (2026-11-24):** not the move's own work (3 to 5 ms of the GUI thread's processor time on Linux; no native window or render widget host made again, since the offscreen platform's Qt Quick draws in software) but the wait for a processor. |  |  |
|  | After each move the 3D View's page draws its new size in software on every processor (on the Windows runner ANGLE on WARP, "Microsoft Basic Render Driver", 30.7 ms a frame; 240 to 255 ms of processor time per move on Linux, two frames per move). |  |  |
|  | On the Windows runner those threads and Chromium's GPU, compositor and IO threads ran at "above normal" priority and the GUI thread at "normal" (CI run 45296869864: slowest of 16 moves 56.2 ms; with the GUI thread at "above normal" 10.4 ms). |  |  |
|  | **Fix:** `background_threads.install` gives the GUI thread that priority (nice -8 on Linux where allowed; the workers it starts take it, as before), and the page draws each new size once. |  |  |
|  | After the fix on the Windows runner (CI run 45304662719), the move test's protocol ten times: slowest of 60 moves 13.6 ms (3D View), 3.7 ms (Thermal), 8.6 ms (Budgets). |  |  |
|  | The move test's limit stays a plain 50 ms; two new tests check the priorities and the single frame |  |  |
| K-41 | Limitation (2026-11-18): the Windows CI job draws Chromium's compositor in software (`--disable-gpu-compositing`), as it already drew WebGL (SwiftShader), because the runner has no GPU: with the compositor's Direct3D shared images, WebGL contexts were lost at random and a different set of 3D View tests failed in each run. | Unknown for the 3D View on Windows with a GPU; a lost context is recovered up to five times, then the view says WebGL is gone | `docs/DECISIONS.md`, "Breakout windows" (the owner's decision, 2026-11-18); `.github/workflows/spacemissionstudio.yml` |
|  | The app's own Chromium flags (`gui/webengine_setup.py`) are unchanged. |  |  |
|  | So CI on Windows does not test the 3D View, its own window or the WebGL recovery with the GPU compositor, and they have not been tried on a Windows machine with a GPU (see also K-12) |  |  |
| K-42 | Not verified (2026-11-18): the screenshot harness (`scripts/capture_ui_screens.py`) was not run for the new 2D map; a software centre's page for a downloaded `.deb` before it is installed was not seen (it needs Ubuntu 24.04 with a desktop; appstreamcli and desktop-file-validate accept the files); the taskbar icon and its AppUserModelID were not seen on a real Windows machine; Inno Setup compiles the script with the `.ico` only in the Windows installer workflow | The map has no reference screenshot; how the App Center and the Windows taskbar show the app is unknown | HISTORY.md, "Desktop integration", "A new app icon" and "ground tracks, stations and a live 2D map" |
| K-43 | Limitation (2026-11-18): the 2.12.0 windows and views. | Small; the map says that its latitude is geocentric, and the user manual says what Wayland keeps | `docs/developer/windows-views-design.md`; `docs/DECISIONS.md`, "Ground tracks, stations and the live map" and "The app icon shows a mission" |
|  | On Wayland a view's window keeps only its size, not its place; a crash loses the windows' places since the start, as it loses the rest of the layout. |  |  |
|  | The 2D map uses geocentric latitude (at most about 0.19 deg from geodetic) and says so. |  |  |
|  | A run shown while it runs has no temperatures: the thermal analysis runs after the run (T-01, T-42). |  |  |
|  | The app icon's Earth layer takes about 100 ms the first time it is made, once per process at start-up, above the 50 ms target |  |  |
| K-44 | Partly fixed for 2.13.1 (2026-11-20, #302), 2.14.1 (#310), 2.16.0 (#323) and 2.18.0 (#346, in the tests): intermittent crashes around background threads, seen in CI on 2026-11-19. | Unknown; not reported from use of the app. A crash closes the window. The fixed cause could strike whenever a worker ran (a run, an export, the start-up warm-ups). In the app, "Slot not found" was logged as an uncaught error, not a crash; under pytest-qt it fails the test that runs at that moment | `BACKLOG.md`, "Needs human"; HISTORY.md, "2.13.1: background-thread crashes (K-44)", "B11 CI follow-up", "2.14.1: small fixes" and "Evidence of a crashed test worker on Windows CI"; `docs/DECISIONS.md`, K44-1 to K44-3 |
|  | **Cause found and fixed** for the Windows access violation in `_SpaceWeatherWarmUp` ("Garbage-collecting", in the 3D step `test_live_run_3d`) and the Linux segmentation fault in `test_results_widget.py::test_an_export_runs_off_the_gui_thread_with_progress_and_cancel`: Python's garbage collector ran in the worker thread that allocated and destroyed widgets of the GUI thread there. |  |  |
|  | A Linux script with the same stacks crashed five runs in five; with the fix, none in four. |  |  |
|  | Garbage is now collected on the GUI thread only (`gui/background_threads.py`), the start-up warm-ups and a run's first import of the engine hold one lock, and two more event filters keep no Python attribute (the B11 rule). |  |  |
|  | **Cause found and fixed for 2.14.1** (2026-11-22, branch `fix/2.14.1-small`, #310) for "Slot 'EmptyStack::' not found" (the first test of a process) and, by the same mechanism, "Slot 'MainWindow::' not found": Python's collector freed a dropped widget tree one wrapper at a time, and shiboken deleted a child before its owner (a `gdb` backtrace: `gc_collect`, a wrapper's clear, `dict_dealloc`, `QListWidget::~QListWidget`). |  |  |
|  | The child's last signal (an item widget's model reset, a tab widget's `currentChanged`) reached the owner's method after its wrapper was cleared. |  |  |
|  | Reproduced in a fresh interpreter for a list in `EmptyStack` and for a window with view tabs; the CI run of the `MainWindow` message has no log, so that run itself is not proven. |  |  |
|  | These signals now reach their owner through `widgets.connect_while_alive` (a weak reference). **Still open:** the Windows 0xC0000005 of the warm-up check's child process (`test_the_figure_warm_up_loads_what_the_first_plot_needs`, #297; it has no Python worker thread and its stdout was empty); not reproduced. |  |  |
|  | The same child-process access violation was seen again on 2026-11-30 in the "platforms (windows-latest)" job of #346 (commit `bbe1afc`, run 46352809570, job 141630346439): `test_the_figure_warm_up_loads_what_the_first_plot_needs` got exit status 3221225477 (0xC0000005) from the child, and 1 test of 6603 failed; the re-run of the job (attempt 2, job 141649196642) passed; not reproduced. |  |  |
|  | **Cause found and fixed for 2.23.0** (#389): the Linux crash of a test worker in `test_exports_page.py::test_the_calculation_report_is_written_from_the_exports_page` (#388 at `28b55fc`, job 147292878612; #381 at `0693253`, job 147387217537). The report's `QThread` was a child of the Exports page; the page was destroyed while the thread still returned, and Qt aborts on "QThread: Destroyed while thread is still running". The worker now has no parent and lives in a module-level set until it ends; closing the window waits for it. Two new tests delete the page during and right after a report. |  |  |
|  | **Still open:** native crashes of a Windows test worker in GUI tests that write no report: `test_theme.py::test_every_command_button_has_an_icon` (#381 at `0693253`), `test_workspace.py::test_the_layout_is_kept_and_reset` (#373 at `66c86ca`, #381 at `ea4d147`) and `test_wheel_in_dialogs.py::test_mouse_wheel_changes_nothing[main-window]` (#390, job 147444611898; the one re-run passed). The Windows jobs keep no faulthandler output and no dump, so the cause is not known. |  |  |
|  | **Evidence step for 2.24.0** (#392 and #395, decisions K44-1 to K44-3): when `SMS_CRASH_EVIDENCE_DIR` names a folder, each pytest process writes the order of its tests and faulthandler's output to files of its own (`tests/crash_evidence.py`). The Windows job sets it, turns on Windows Error Reporting's full dumps of `python.exe` (LocalDumps) and uploads the folder for 7 days. On the hosted runner the per-process files were written, but no dump, also with `WerSvc` running and with a crash by `RaiseFailFastException`. So LocalDumps does not work there as configured. A native stack is still open. The step changes no test result. |  |  |
|  | **Also seen while 2.25.0 was prepared** (2026-12-11), each with the one re-run of K-44: Linux crashes of a test worker in `tests/gui/test_theme.py::test_the_style_sheet_parses_without_qt_warnings`, in "test (2/2)" of #413 (run 48752090911, attempt 1) and of #425 (commit `d99dcbf`), and a Windows crash in `thermal_views[dark]` of #423 (run 48752084046). Not reproduced; no native stack. |  |  |
|  | **Also seen** on 2026-11-24: a Windows crash of a test worker in the "platforms (windows-latest)" job, in `test_an_older_saved_layout_opens_without_error` (#327, commit `d42ba29`, job 138464892731); the one re-run passed; not reproduced. |  |  |
|  | **Fixed for 2.18.0** (#346), of the same kind: on CI of #344 (job 141605485512) the inner pytest run of `test_dialogs_fail_the_test_instead_of_hanging_the_suite` crashed with a segmentation fault, "Garbage-collecting": Python's collector ran in the space-weather warm-up thread while the figure warm-up thread worked. |  |  |
|  | The copied `tests/gui/conftest.py` collects garbage on the GUI thread only for a test marked `requires_gui`, and the inner tests had no mark. |  |  |
|  | They are now marked, so the copied conftest installs the same guard as in the suite's window tests (`tests/gui/test_dialog_guard.py`; a test-only change, no code of the app changed). |  |  |
|  | **Fixed for 2.16.0** (#323), of the same kind: on the Windows runner a Monte Carlo insight worker emitted a signal of its view while the view was in its destructor ("TypeError: only accepts 0 argument(s), 3 given!", CI of #322). |  |  |
|  | The workers now report through a relay object of their own, and a deleted view gets no late result (`gui/monte_carlo_insight.py`; HISTORY.md, "Monte Carlo workers report through a relay"). |  |  |
|  | Earlier causes fixed: the toast follower's Python state (B11 follow-up) and stale layout item wrappers (2.13.0) |  |  |
| K-45 | Owner decision (2026-11-19): CI's "Windows (MAX Python)" job, in Basilisk's own "Pull Request" workflow, fails the Basilisk framework test `LambertInputValidation.RejectsCollinearityBeforeLambdaAndTimeScaling` on GitHub's runner image 20261111 (MSVC 19.52.37029); it passed on image 20261103 (MSVC 19.51). | None on SpaceMissionStudio's results: the installers carry Basilisk 2.12.0 from PyPI, not a build of this repository's framework | HISTORY.md, "Release 2.13.0 prepared", "Release 2.14.0 prepared", "Release 2.14.1 prepared", "Release 2.15.0 prepared", "Release 2.16.0 prepared", "Release 2.17.0 prepared", "Release 2.18.0 prepared", "Release 2.19.0 prepared", "Release 2.20.0 prepared", "Release 2.21.0 prepared", "Release 2.22.0 prepared", "Release 2.23.0 prepared", "Release 2.24.0 prepared" and "Release 2.25.0 prepared"; `docs/DECISIONS.md`, CI-2; the audit report's owner decision |
|  | It fails on every branch, also without a change of SpaceMissionStudio. |  |  |
|  | The owner chose to merge SpaceMissionStudio's pull requests (B10 to B12 and the 2.13.0 release) with this one check red, and never to change the framework. |  |  |
|  | The decision also covers the 2.13.1, 2.14.0, 2.14.1, 2.15.0, 2.16.0, 2.17.0, 2.18.0, 2.19.0, 2.20.0, 2.21.0, 2.22.0, 2.23.0 and 2.24.0 release pull requests, for this framework test only. |  |  |
|  | Since 2026-12-09 Basilisk's "Pull Request" workflow is turned off in the repository settings, not in its file (decision CI-2), so the 2.25.0 release pull request has no "Windows (MAX Python)" job. The decision applies again if the workflow is turned on. |  |  |
|  | The "SpaceMissionStudio" workflow, which the release check and the release workflow need, is a separate check |  |  |
| K-46 | Closed: fixed for 2.13.1 (2026-11-20, #300 and #301). | – (was small: how the window shows values, not the values) | `CHANGELOG.md` 2.13.1, Fixed; `CHANGELOG.md` 2.13.0, Known limits |
|  | Limitation (2026-11-19): what the UI audit left for later, as users see it. |  |  |
|  | Plots: fixed for 2.13.1 (`ui/plot-items`, #301): the event bands and mode lines are the neutral `chart.band`, the Timeline's model-analysis, thermal and plan events the neutral `chart.event` (not the accent), a y axis spans at least 1e-6 of its largest value (ticks such as "97.03001"), and a wheel's line carries its name from the scenario; the series, the CSV columns and the golden files are unchanged (`tests/gui/test_plot_items.py`). |  |  |
|  | Fixed for 2.13.1 (`ui/small-fixes-2.13.1`, #300): Run › Thermal › Notes wrote "Energy residual [J]" with two or three significant figures (5.11e+03, 4.9e+03); each column now has three (4.90e+03). |  |  |
|  | Budgets › Power's items table scrolled inside itself with the Inspector open at 1280 px; its number headings are now two or three lines and it fits (HISTORY.md, "2.13.1: small window fixes") |  |  |
| K-47 | Limitation (2026-11-22): 2.13.1 and earlier do not open a scenario file saved by 2.14.0, with or without `monte_carlo.requirements`: 2.14.0 saves every file at schema version 6 (decision MC-4), and an older version refuses a newer schema version. | A team that shares scenario files updates together; a user of 2.13.1 or earlier still opens every file those versions saved | `CHANGELOG.md` 2.14.0, Who should update; `docs/changes.md`, "Scenario schema version 6" |
|  | 2.13.1's message: "scenario file is schema_version 6, but this build of SpaceMissionStudio only understands up to version 5 -- upgrade SpaceMissionStudio to open it, or use the version that wrote it." Checked with 2.13.1's code (`a9af24e`) on the 36 templates as 2.14.0 saves them and template 25 with a requirement: all 37 are refused with that message. |  |  |
|  | 2.14.0 opens and validates the 36 templates as 2.13.1 saves them (version 5) with no message, and saves them again byte for byte as its own templates. |  |  |
|  | A batch summary stays at format 1: 2.13.1 opens one that 2.14.0 writes and ignores its new keys |  |  |
| K-48 | Limitation (2026-11-22): Monte Carlo phase A. | Small; each refusal says why and what to do, and the bound is shown next to the estimate | `docs/developer/monte-carlo-plan.md`; `docs/DECISIONS.md` MC-16 to MC-19; `docs/reference/limitations.md`; HISTORY.md, "2.14.1: small fixes" |
|  | A requirement limits one outcome (at least or at most a value); its Clopper-Pearson bound is one-sided and assumes independent runs with one probability of failure each; there is no requirement on a combination of outcomes and no outcome from another series, and a crashed run counts as not meeting every requirement. |  |  |
|  | A case runs again only with the batch's own, unchanged scenario (MC-17) and the data files it used in the batch (MC-19), and without the live 3D View; the window checks the data files only when the case is built, after the run shown before is cleared; cases of a batch made by 2.13.1 or earlier, and crashed cases, are not checked for data files. |  |  |
|  | Two batches of one scenario still draw the same values (K-24). |  |  |
|  | Fixed for 2.14.1 (#310): the first Monte Carlo batch or case of a process imported pandas on the GUI thread (about 280 ms, above the 50 ms target; for a batch since before 2.14.0, MC-18). |  |  |
|  | The batch's or the case's worker now imports it with `FIRST_IMPORTS` held, and the GUI thread's part of the first start is under 1 ms (258 to 271 ms before; `tests/gui/test_run_worker.py`) |  |  |
| K-49 | Limitation (2026-11-23): Monte Carlo phase B, part 1, in 2.15.0 (#313). | A team that shares scenario files updates together; a batch without a seed is unchanged | `docs/developer/monte-carlo-plan.md`; `docs/DECISIONS.md` MC-20 to MC-25; `docs/reference/limitations.md`; `docs/changes.md`, "Scenario schema version 7" |
|  | 2.14.2 and earlier do not open a scenario file saved by 2.15.0, with or without a batch seed or a thermal confidence: every file is saved at schema version 7 (decisions MC-20 and MC-22). |  |  |
|  | 2.14.1's and 2.14.2's message: "scenario file is schema_version 7, but this build of SpaceMissionStudio only understands up to version 6 -- upgrade SpaceMissionStudio to open it, or use the version that wrote it." Checked with 2.14.1's code (`7a9a25f`) on the 36 templates as this version saves them, template 25 with a seed and template 34 with a confidence: all 38 are refused with that message. |  |  |
|  | This version opens the 36 templates as 2.14.1 saves them (version 6) with no migration recorded and saves them again byte for byte as its own templates. |  |  |
|  | A batch summary stays at format 1: 2.14.1 opens a seeded batch and a thermal batch with node limits and ignores the new keys. |  |  |
|  | Checked again for the release with 2.14.2's code (the tag `452e164`): it refuses all 37 templates as 2.15.0 saves them with that message, 2.15.0 opens 2.14.2's 36 templates and saves them byte for byte as its own, and 2.14.2 opens a 2.15.0 batch summary of template 37 (seed, requirements, percentiles, sensitivity measure) and ignores the new keys. |  |  |
|  | The batch seed relies on Basilisk 2.12.0's order (seed each run with its index times 10, build, draw; plan risk R1): a Basilisk that seeds otherwise fails every run of a seeded batch with a message, not silently. |  |  |
|  | The node limits' bound is one-sided and assumes independent runs with one probability each; a failed thermal run counts as leaving every range; a thermal batch saved before has no node limits |  |  |
| K-50 | Limitation (2026-11-23): Monte Carlo phase B, part 2, in 2.15.0 (#314). | Small; each table says what it holds, and the label of the band says what it is not | `docs/developer/monte-carlo-plan.md`; `docs/DECISIONS.md` MC-26 to MC-31; `docs/models/monte-carlo-statistics.md`; `docs/reference/limitations.md` |
|  | The Sensitivity tab gives one drawn value against one outcome (Spearman's rank correlation, or Pearson's by `monte_carlo.sensitivity_measure`): no partial correlation and no variance-based index, so it does not separate the effects of several drawn values; a pair needs 3 runs and a value that varies ("—" otherwise). |  |  |
|  | The Statistics tab's percentiles (`monte_carlo.percentile_method`, NumPy's linear, Hyndman and Fan's definition 7) describe the runs and carry no confidence; the percentiles shown, 1, 5, 50, 95 and 99 %, were a provisional default (`monte_carlo.percentiles`, decision MC-27); the owner confirmed them on 2026-11-24 (#327), and the parameter names that answer as its source. |  |  |
|  | The final offsets are read to the millimetre for both. |  |  |
|  | The command line prints them since part 3 (K-51). |  |  |
|  | The thermal and operations batches keep their mean ± 3 standard deviation band, now labelled "not a probability bound". |  |  |
|  | The trust check covers the dry mass, the drag and the SRP coefficient while Monte Carlo is on; the starting attitude is not checked (its Euler angles are not unique). |  |  |
|  | The note that a batch is of another scenario needs `archive.provenance.json` (orbit batches only). |  |  |
|  | No file format changed: the batch summary keeps format 1 with three optional keys |  |  |
| K-51 | Limitation (2026-11-23): Monte Carlo phase B, part 3, in 2.15.0 (#316). | Small; the report and the command line say what they do not have | `docs/developer/monte-carlo-plan.md`; `docs/DECISIONS.md` MC-32 to MC-35; `docs/reference/limitations.md` |
|  | The batch report (Export report..., `monte-carlo --report`) reads the settings and dispersions from `archive.provenance.json`'s `monte_carlo_settings`: a batch made by 2.14.2 or earlier has none, and its report says the processes and dispersions are not recorded; a thermal or operations batch lists no dispersions. |  |  |
|  | The command line's Runs table (`--csv`, `--summarize`) is the first spacecraft's (or node's, or profile's); the window exports the others. |  |  |
|  | `--summarize` reads the batch folder only and does not compare the batch with a scenario. |  |  |
|  | `--runs` and `--processes` change one batch only and are recorded in its provenance, not in the scenario file. |  |  |
|  | Template 37 (decision MC-34, confirmed by the owner on 2026-11-24, #327) takes about a minute in one process (53 s measured, 30 runs). |  |  |
|  | No scenario field changed: schema version 7 |  |  |
| K-52 | Closed: fixed for 2.20.0 (2026-12-02, #367, decision JV-1). | – (was small: a wrong entry in the Problems panel, and the scenario did not change) | `CHANGELOG.md` 2.20.0, Fixed; `docs/DECISIONS.md` JV-1; HISTORY.md, "The command line's features in the app" |
|  | Limitation (2026-11-29, found while #341 was made, on `develop` too): with a scenario open (template 19), the first View › Theme: Dark added the error "JSON view: line 1, column 1: Expecting value" to the Problems panel; seen offscreen. |  |  |
|  | The cause: a theme switch recolours the JSON text, and Qt reports that as a change of the text. The JSON page now keeps the text that it last showed or applied, and a change that leaves the text equal to it is no edit |  |  |
| K-53 | Closed: fixed for 2.20.0 (2026-12-02, #367, decision SF-5): each sun-sensor copy of the Sun-heading estimate gets its sensor's seed, with a fault or without. | – (was small for the templates; a scenario with noisy sun sensors in the estimate gets other values, `docs/changes.md`) | `CHANGELOG.md` 2.20.0, Changed; `docs/DECISIONS.md` SF-1 to SF-5 |
|  | Limitation (2026-12-01, found while #354 was made): the flight software's copies of the sun sensors in the Sun-heading estimate (`fsw.build_css_sun_estimation`) are not models of a task, so `seeds.assign_rng_seeds` does not reach them. |  |  |
|  | A copy of a sun sensor with a fault gets the sensor's seed (SF-2). |  |  |
|  | A copy of a sun sensor without a fault kept Basilisk's default seed, so noisy copies drew the same noise (audit E5 for these copies). |  |  |
|  | A Monte Carlo `run<N>.json` lists the seed that the Controller drew for the desatTAM, which the run does not use (SF-2) |  |  |
| K-54 | Closed: fixed for 2.20.0 (2026-12-02, #366, decisions FA-28 and FA-29): each new row of a thermal table starts valid. | – (was small: the scenario was not valid until the user filled in the new row) | `CHANGELOG.md` 2.20.0, Fixed; `docs/DECISIONS.md` FA-25, FA-28 and FA-29 |
|  | Limitation (2026-12-01, found by the strict field test of #355): on a spacecraft's Thermal model, Add put an empty row in a table (nodes, faces, conductors, heat pipes and the others). |  |  |
|  | The row did not validate until the user filled in its values. |  |  |
|  | A row that needs a node or a 3D model that is not there is not added; the status line says what to add first |  |  |
| K-55 | Closed: fixed for 2.21.0 (2026-12-07, #372) by the owner's decision (SW-1): 2.21.0 bundles the December 2026 issue (`dec2026f10-prd.txt`). | Up to 2.20.0: drag after CelesTrak's daily forecast uses the November 2026 prediction unless the study sets its own file (**MSFC prediction**, Scenario › Environment) | `spacemissionstudio/data/spaceweather/README.md`; `CHANGELOG.md` 2.20.0, Known limits, and 2.21.0, Changed; `docs/changes.md`; K-33 |
|  | Limitation (2026-12-06): the bundled NASA MSFC solar-cycle prediction is the November 2026 issue (`nov2026f10-prd.txt`). |  |  |
|  | The December 2026 issue (`dec2026f10-prd.txt`) was published before 2.20.0 was prepared. |  |  |
|  | As for K-33, a new issue moves the drag of the runs after CelesTrak's forecast, so adopting it is the owner's decision, not taken for the release. |  |  |
|  | Closed by the owner's decision on 2026-12-07: the bundled prediction is the December 2026 issue. The lifetimes over a year move (template 18's satellite with its own drag coefficient re-enters after 331.0 days, was 327.6), and the runs in 2030 by at most 0.33 m of mean semi-major axis (`docs/changes.md`) |  |  |
| K-56 | Limitation (2026-12-08): Monte Carlo phase C and the deep trace, in 2.22.0 (#374 and #380, merged with #384 and #382). | A team that shares scenario files updates together; a run or a batch without the new settings is unchanged | `docs/developer/monte-carlo-plan.md`; `docs/DECISIONS.md` MC-42 to MC-52 and TR-60 to TR-62; `docs/reference/limitations.md`; `docs/changes.md`, "Scenario schema version 9" |
|  | 2.21.0 and earlier do not open a scenario file saved by 2.22.0: every file is saved at schema version 9 (decision MC-43). |  |  |
|  | 2.21.0's message: "scenario file is schema_version 9, but this build of SpaceMissionStudio only understands up to version 8 -- upgrade SpaceMissionStudio to open it, or use the version that wrote it." Checked with 2.21.0's code (`4f8a493`) on the 47 templates as 2.22.0 saves them: all 47 are refused with that message. |  |  |
|  | 2.22.0 opens the 47 templates as 2.21.0 saves them (version 8), and saves its own 47 byte for byte as it ships them. |  |  |
|  | A Latin hypercube designs only the one-number dispersions; the vector and per-device dispersions keep Basilisk's draws. Cases cannot be added to a designed batch, and a requirement's bound still treats the runs as independent draws (MC-51, MC-52). |  |  |
|  | Not dispersed: the station-keeping and constant-thrust propellant and a wheel's static and viscous friction. A force error on a thruster with a blow-down coefficient is refused (MC-45 to MC-47). |  |  |
|  | The deep trace refuses a series computed after the run, a Mission Sequence, a Monte Carlo case and a sample after the first segment of a run longer than 90 days, each with the reason (TR-60, TR-61). |  |  |
| K-57 | Closed: corrected for 2.34.0 (2026-12-26, #589, decision MA-05). The parts drawn for a traced array leave the traced scene. Was: ray-traced thermal radiation with **Arrays** on (`thermal.radiation.arrays`) also traced the parts of the 3D model that draw the same fixed solar wing. | 2.32.0 and 2.33.0: wrong temperatures for such a model: the wings come out near absolute zero and the body about 20 K too cold. No template uses the option, and it is off by default | `CHANGELOG.md` 2.34.0, Fixed; `CHANGELOG.md` 2.33.0, Known limits; `docs/changes.md`, 2026-12-26; `docs/DECISIONS.md` MA-05 |
|  | It needs a fixed (not driven) solar array that the 3D model also draws. The panel and the drawn part then shaded each other and exchanged heat with each other. 2.32.0 added the option with the problem. |  |  |
|  | If you solved such a model with 2.32.0 or 2.33.0, solve it again |  |  |
| K-58 | Closed (2026-12-27): the release has a Windows setup program without proprietary files of Microsoft (#612, decisions WIN-3 to WIN-8). Was: 2.34.0 had none at first. The setup programs up to 2.33.0 hold proprietary files of Microsoft (its C++ runtime), and the owner wants none. | None any more. With the same seed, sensor noise on Windows differs from earlier versions, because GCC's library draws other numbers | `packaging/releases_without_windows.txt`; `docs/DECISIONS.md` WIN-1 |
| K-59 | Closed: corrected for 2.35.0 (2026-12-27, #609, decisions TPI-1 to TPI-3). A run with pulsed thrusters uses rkf45 when the scenario chooses rkf78. Was: rkf78 gave a thruster pulse shorter than a dynamics step the strength of 41/840 of a step, whatever its length. | 2.34.0 and earlier: wrong attitude for thruster control (template 11: 37.6° instead of 20.2° at 60 s), and small errors for wheel momentum dumping and for the propellant of a tank (template 17: 16.4 g instead of 17.5 g) | `CHANGELOG.md` 2.35.0, Fixed; `docs/changes.md`, 2026-12-27; `docs/DECISIONS.md` TPI-1 |
|  | In an earlier release, choose rkf45 in **Propagation setup**. |  |  |
| K-60 | Limitation (2026-12-28): the Windows version built with GCC, from 2.35.0 and in the setup program added to 2.34.0. | NumPy's developers call their build with GCC on Windows experimental. The 3D views need OpenGL 3.3 there, and say so when it is missing. The app cannot read STEP files on Windows | `packaging/windows/gcc/README.md`; `docs/DECISIONS.md` WIN-3 to WIN-9; `CHANGELOG.md` 2.35.0, Known limits |
|  | NumPy's own tests run on each build, and the installed app's templates are compared with their recorded results. No failure is known that the app can meet (WIN-7). |  |  |
| K-61 | Closed: corrected for 2.36.0 (2026-12-28, #628, decision MG-1). A meshed thermal part takes the place and the turn of its group, and the angle of a joint. Was: the thermal mesh left them out. | 2.35.0 and earlier: wrong temperatures for a meshed part in a moved or turned group, or on a joint, and for the parts that it sees or shades. In a test the hottest point of a turned array was 87.4 °C instead of 58.7 °C. No template has such a part | `CHANGELOG.md` 2.36.0, Fixed; `docs/changes.md`, 2026-12-28; `docs/DECISIONS.md` MG-1 |
|  | If you solved such a model with an earlier release, solve it again |  |  |
| K-62 | Limitation (2026-12-29): arms, booms, docking, the guided approach and contact studies, in 2.36.0 (#630 and #632). | Segments are rigid, and drag, solar pressure and shadows do not see them. A run has no contact. The guided approach has an ideal force, exact navigation and no abort. Control gains stay when two spacecraft join | `docs/models/arms-and-booms.md`; `docs/models/docking-and-separation.md`; `docs/models/contact.md`; `CHANGELOG.md` 2.36.0, Known limits |
| K-63 | Closed: corrected for 2.37.0 (decision LIVE-1). The end of a run is always drawn. Was: the plots left out the last part of a run when it came right after a live picture. | 2.36.0 and earlier: in some runs, **Results › Plots** stopped short of the end until something on the page changed (seen: 22 of 24 h). The results, the saved runs and the exports were complete | `CHANGELOG.md` 2.37.0, Fixed; `docs/DECISIONS.md` LIVE-1 |
| K-64 | Closed: corrected for 2.37.0 (decision LBL-1). Was: the 3D view hid places on the ground near the camera, away from the equator. | – (how the view shows ground stations, not the values) | `CHANGELOG.md` 2.37.0, Fixed; `docs/DECISIONS.md` LBL-1 |
| K-65 | Limitation (2026-12-29): the ground link, in 2.37.0 (#644). | It uses only this computer, because it has no password and no encryption. AIT-Core cannot send commands. Over UDP, packets can be lost. It is for a simulation, not for a real spacecraft | `docs/models/ground-link.md`; `CHANGELOG.md` 2.37.0, Known limits |
| K-66 | Limitation (2026-12-29): the payloads, in 2.37.0 (#643 and #649). | A payload is beside the run, and its numbers are first estimates. Each page lists what its model leaves out | `docs/models/payloads.md`; `docs/reference/limitations.md` |
| K-67 | Closed: corrected for 2.37.0 (decision FORM-2). Was: fields of the spacecraft's pages moved to the right by themselves, jumped back and started again. | 2.35.0 and 2.36.0, in the installed app: **Attitude** with magnetic momentum management, and **Orbit control and propulsion** with phasing or formation keeping. No value in a scenario changed | `CHANGELOG.md` 2.37.0, Fixed; `docs/DECISIONS.md` FORM-2 |
| K-68 | Limitation (2026-12-30): the link to NASA cFS, in 2.38.0 (#655). | Not tested on Windows with WSL. No person has done the how-to yet (CFS-77). It uses only this computer, without a password. One spacecraft of a run is on the bus. Runs longer than one hour with the real cFS are not tested. It is for a simulation, not flight software | `docs/models/cfs.md`; `docs/reference/limitations.md`; `CHANGELOG.md` 2.38.0, Known limits |
| K-69 | Changed in 2.38.0 (decisions STEP-1 to STEP-14, accepted by the owner on 2026-12-30): the steps of a run in C++ round differently. | A formation with the continuous control law differed by up to 99 m on the way to a new target in one test, and by 0.15 m two days later. The Python version alone differed by up to 110 m between two processors. Every other result changes by rounding only | `docs/changes.md`, 2026-12-30; `CHANGELOG.md` 2.38.0, Changed |
| K-70 | Closed: corrected for 2.38.0 (#660). Was: an exported script of a spacecraft with a rate servo in its flight software stopped at its own check. | 2.37.0 and earlier, the exported script only. The runs in the app were right | `CHANGELOG.md` 2.38.0, Fixed |
| K-71 | Closed: corrected for 2.38.0 (#655). Was: on Windows, the steps of a run at real time started up to 25 ms late. | 2.37.0 and earlier on Windows, runs at the pace of real time. The results were right, only the moment of a step was late | `CHANGELOG.md` 2.38.0, Fixed |
| K-72 | Closed: corrected for 2.39.0 (#669, CFS-78). Was: a command to NASA cFS that the user sent before cFS was connected was lost, without a message. | 2.38.0 only, in the moment between the start of a run and its first step | `CHANGELOG.md` 2.39.0, Fixed |
| K-73 | Corrected for 2.39.0 (#672, K44-19), likely cause: two threads make the same class of Qt at the same moment, when the ground map draws for the first time. | Seen once, in an automatic test, as a crash. Not reported from use of the app. The cause is likely, not proven, because the crash could not be repeated | `docs/DECISIONS.md`, K44-19; `CHANGELOG.md` 2.39.0, Fixed |
| K-74 | Closed: corrected for 2.40.0 (#685, E2E-D8). Was: on Linux, with a desktop language that writes a decimal comma, each run in the app failed. Compiled code read "0.5" as 0, so the space weather and the dates of SPICE failed. | 2.39.0 and earlier, Linux, the app's window only. The command line was right. Windows was not affected, by the documentation of Qt (not run there) | `CHANGELOG.md` 2.40.0, Fixed |
| K-75 | Closed: corrected for 2.40.0 (#685, E2E-D7). Was: a spacecraft, a ground station or a part renamed in the window kept its old name in other sections. | 2.39.0 and earlier. The run was refused until each place was corrected by hand, so no wrong result came from it | `CHANGELOG.md` 2.40.0, Fixed |
| K-76 | Closed: corrected for 2.40.0 (#685, E2E-D5). Was: two running copies of the app shared one recovery file, and one could delete the recovered work of the other. | 2.39.0 and earlier, unsaved work after a crash only | `CHANGELOG.md` 2.40.0, Fixed |
| K-77 | Closed: corrected for 2.40.0 (#685). Was: the check of a CCSDS OEM took minutes to hours for a long run. | 2.39.0 and earlier, 18 minutes for 60,000 states. The file was right | `CHANGELOG.md` 2.40.0, Fixed |
| K-78 | Closed: corrected for 2.40.0 (#687, E2E-D9). Was: an orbit-only run with the centre of mass beside the body's origin turned faster and faster, and could stop without a result. | 2.39.0 and earlier, a scenario of a user only. No template has such an offset in an orbit-only run | `docs/changes.md`, 2027-01-01; `CHANGELOG.md` 2.40.0, Changed |
| K-79 | Closed: corrected for 2.41.0 (#690; EV-3, EV-4; decision EXV-4). Found on 2027-01-01 by the comparison with other programs. Was: Basilisk's constant for Jupiter as the central body is that of the whole Jupiter system (1.26712768e17 m³/s²), not that of the planet (1.26686532e17 m³/s², JPL `gm_de440.tpc`). Mercury's is 9.6e-6 too large, and that of Mars 1.4e-6 too small. | Runs around Jupiter: about 1480 km off after one day at a height of 3500 km. Mercury: 4.6 km, and Mars: 0.8 km, in one day at 400 km. Not orbits around the Earth | The owner accepted the changed results on 2027-01-01. `docs/changes.md`, `docs/validation.md` |
| K-80 | Closed: corrected for 2.41.0 (#690; EV-2; decision EXV-5). Found on 2027-01-01 by the same comparison. Was: a Lambert transfer with one or more whole turns has two solutions. The app always flew the first one of Basilisk's solver, and did not say so. | The Mission Sequence command `lambert_transfer` with a number of revolutions above 0. It can need much more fuel (3.78 km/s in place of 1.05 km/s in the tested case). The transfer reaches its target | As K-79 |
| K-81 | Closed: corrected for 2.41.0 (#690; EV-10). Found on 2027-01-01 by the same comparison. Was: the altitudes of the table US Standard Atmosphere 1976, which are geopotential, were taken as heights. The air was too thin by 1 % at 20 km, 4.8 % at 50 km and 15 % at 80 km. | 2.40.0 and earlier: re-entry estimates, and a run or a lifetime with this table. In five templates, parts burn up at most 0.21 km from before, and the casualty area is the same | `docs/changes.md`, 2027-01-01 |
| K-82 | Closed: corrected for 2.41.0 (#690; EV-7). Found on 2027-01-01 by the same comparison. Was: the Sun stood in the axes of the date, 0.37° from J2000 in 2026. | 2.40.0 and earlier: the eclipses of an imported orbit, and a thermal case at a beta angle. Not a run, which takes the Sun from SPICE | As K-81 |
| K-83 | Closed: corrected for 2.41.0 (#690; EV-8). Found on 2027-01-01 by the same comparison. Was: the planner's windows of a target were up to half a step too short at each end. | 2.40.0 and earlier: templates 35 and 36, four windows each, by up to 9.5 s. Their plans are the same | As K-81 |
| K-84 | Closed: corrected for 2.41.0 (#690; EV-6). Found on 2027-01-01 by the same comparison. Was: the design page said that some control loops have no limit of their gain. | 2.40.0 and earlier, the page's margins only. The true limit was 12 to 28 dB. No run changes | `docs/validation.md`, EV-6 |

**Waivers and deviations:** D-01 to D-13 (RD4). D-08 to D-13 are signed; D-01 to D-07
are not (decision 14, H08).

## 6 Operational aspects (G.2.1<6>)

- **Use the installers, or Python 3.14 with Basilisk 2.13.0.**
  The installers carry Python 3.14, Basilisk 2.13.0 and the versions
  in `packaging/constraints.txt`. Other Basilisk versions run, but with a
  warning: their results are not covered by the validation.
- **Earth orientation:** the installers carry the IERS-based files as
  current as their build; for later runs, fetch newer ones:
  - the reference-data card on Home at start-up, or **Settings >
    Reference data**, or
  - `spacemissionstudio earth-orientation --fetch`.

  Installed from source, install them before any run with a gravity
  field. Without them, the Earth frame costs about 160 m/day at degree 20.
- **Re-run drag-dependent studies made with earlier versions.** F-07
  changes drag.
- **Re-run propellant budgets made with 1.x** (E2) and lifetimes at the
  critical inclinations (E1).
- **Fetch the current space weather before a drag study** (K-13). The
  bundled file's observations end on 2026-12-07. Its MSFC prediction is
  December 2026's (K-55, closed).
- **Update a team together** (K-26, K-27, K-30, K-31, K-34, K-36, K-38,
  K-47, K-56).
- **Run script blocks only from scenarios you trust and have read**
  (SUM 9.9).
- **Exchanging OEMs with GMAT R2026a:** use
  `run --oem-interpolation lagrange`, and convert to version 1.0
  (F-08).

## 7 Future evolutions (G.2.1<7>)

Planned, in order:
1. Windows: fix K-22, and run the installers by hand (K-06, K-12).
2. The interface's remaining pauses (K-19, K-23):
   - the spacecraft page built a tab at a time (done for the
     **Scenario** area's page, 2026-10-26);
   - a theme change that restyles what is shown first.
3. The human actions of RD4: reviews, PA organisation, signatures;
   and the definition of done's timing with an engineer who did not
   build the tool (`docs/definition-of-done.md`).

Basilisk 2.13.0 fixes F-01 and offers the values for F-07. The app's two
workarounds are gone since 2027-01-01 (decisions B213-12 and B213-13, H10).

## 8 Release records

The record of each release, newest first: what it holds, and how it was tagged and published.

### Release 2.41.0

Published 2027-01-02 (08:49 UTC), tagged 2027-01-02 (07:53 UTC).
2.41.0 is a minor release: it adds features. It
holds the work merged into `develop` since the 2.40.0 tag. Section 4
lists the pull requests:
- **Comparison with other programs** (#690): 110 cases with 24 outside
  programs and sources, on the page "Validation against other programs". It
  found 11 faults and limits. 7 are fixed, of which 6 change results.
- **Flight software in C** (#693): the app writes a complete attitude flight
  software for a spacecraft, and template 58 flies it.
- **Settings** (#695): folders, runs, plots, shortcuts, and the settings as a
  file. Each default is what the app did before.
- **Documents** (#694): every document names the areas and pages as the app
  does now.
- **Tests** (#691): a watch names a Linux test worker that runs out of
  memory or hangs.

**Results change** in the cases of K-79 to K-83. Of the 57 templates of 2.40.0,
one run changes (30). Two lists of windows (35, 36) and five re-entry
estimates (32, 33, 34, 38, 48) change too. The owner accepted
the list on 2027-01-01.

The scenario file stays at schema version 49. The budgets section stays at
its own version 4, the thermal section at 12 and the firmware section at 1.

The app contains no part of cFS. The user gets it from NASA, with its own
licence. NEPTUNE stays parked and is not in this release.

#### How 2.41.0 was tagged and published

- The release pull request #696 was merged at 06:42:53 UTC on 2027-01-02
  as `b747d85`, with a merge commit. Its head was `7f0be20`. There,
  "SpaceMissionStudio" ([run 53255535515](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/53255535515)), the licences, the
  install scripts, the Windows installer and the release guard
  passed at the first attempt. "SpaceMissionStudio C++" ([run 53246903063](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/53246903063))
  passed on `af04119`. After it, #694 and the release change no C++
  part. The tree of `b747d85` is the tree of
  `7f0be20`.
- The Linux and Windows shards of the pull request were the full suite.
  No second full suite ran in a cloud container.
- CI ("SpaceMissionStudio") on `develop`'s head `b747d85`
  ([run 53261702696](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/53261702696)) passed at 07:48 UTC.
- The tag workflow ([run 53268680644](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/53268680644)) ran from 07:52:46 to
  07:53:54 UTC. It ran the release check on `b747d85` and passed.
  Nothing else was merged into `develop` before the tag.
- The tag workflow (github-actions) tagged `spacemissionstudio-v2.41.0`
  (annotated, not signed, D-13; tag object `5acd9b5`,
  `5acd9b5b0cbcc881a33ac126e1f8dc368422fa16`) on commit `b747d85`
  (`b747d85801548ad41b2e991a4677256b78c3a6ef`) at 07:53:49 UTC on
  2027-01-02, the day of the CHANGELOG heading.
- The release workflow ([run 53268784866](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/53268784866)) passed at the first attempt. The
  Windows tests took 27 to 44 minutes in five shards, and the Linux
  tests 35 to 50 minutes in four. It attached the 11 files and
  published the release at 08:49:23 UTC. It was never public
  without its files.
- On 2027-01-02, all 11 files were downloaded into an empty
  folder. The size and SHA-256 of each equal GitHub's. `sha256sum -c`
  passed for `SHA256SUMS-linux` (4 files), `SHA256SUMS-windows`
  (2) and `SHA256SUMS-sources` (2). The `.deb`
  holds the five C++ libraries, the three extensions and the 22 PDF
  editions. The build log shows the C++ parts packed into the setup program.

### Release 2.40.0

Published 2027-01-01 (22:20 UTC), tagged 2027-01-01 (21:17 UTC).
2.40.0 is a minor release: it adds features. It
holds the work merged into `develop` since the 2.39.0 tag. Section 4
lists the pull requests:
- **Basilisk** (#683): the app's corrections for three faults of Basilisk
  2.12 are gone, because Basilisk 2.13.0 has them right.
- **Speed** (#684): runs, the start, opening a scenario, Undo and the CSV
  files take less time, with the same results.
- **Test of the whole app** (#685, #687): 27 problems were found and
  corrected, 5 of them as K-74 to K-78. New warnings name a run that cannot
  work.
- **Look** (#686): a picture of the satellite on each template card, clearer
  forms, and pages that fit a small screen.
- **Pictures:** the manual's pictures show the new look.

**The result of every scenario changes a little** (B213-12, B213-13). A Monte
Carlo batch draws other cases for the same seed. The golden files of all
templates are written again. The owner accepted the list of the changes on
2027-01-01.

The scenario file stays at schema version 49. The budgets section stays at
its own version 4, the thermal section at 12 and the firmware section at 1.

Two known faults are open: the gravity of Jupiter (K-79) and the choice of a
Lambert transfer with whole turns (K-80). Their corrections change results, so
they wait for the owner's decision.

The app contains no part of cFS. The user gets it from NASA, with its own
licence. NEPTUNE stays parked and is not in this release.

#### How 2.40.0 was tagged and published

- The release pull request #688 was merged at 20:10:57 UTC on 2027-01-01
  as `5fed5df`, with a merge commit. Its head was `58d7c88`. There,
  "SpaceMissionStudio" ([run 53179199607](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/53179199607)), the licences, the
  install scripts, the Windows installer and the release guard
  passed. One Linux test job lost its GitHub machine and passed on its one
  re-run. "SpaceMissionStudio C++" ([run 53174138887](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/53174138887))
  passed on `5f65c0d`, the commit under the release's own two commits,
  which change no C++ part. The tree of `5fed5df` is the tree of
  `58d7c88`.
- The Linux and Windows shards of the pull request were the full suite.
  No second full suite ran in a cloud container.
- CI ("SpaceMissionStudio") on `develop`'s head `5fed5df`
  ([run 53193037752](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/53193037752)) passed at 21:13 UTC.
- The tag workflow ([run 53200723428](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/53200723428)) ran from 21:15:02 to
  21:17:35 UTC. It ran the release check on `5fed5df` and passed.
  Nothing else was merged into `develop` before the tag.
- The tag workflow (github-actions) tagged `spacemissionstudio-v2.40.0`
  (annotated, not signed, D-13; tag object `ddbac9d`,
  `ddbac9da4b709589794cee09d6a4d1a9284121d6`) on commit `5fed5df`
  (`5fed5dfefa22dfbc61f7ae0c58c9c962e1bc3533`) at 21:17:29 UTC on
  2027-01-01, the day of the CHANGELOG heading.
- The release workflow ([run 53201031865](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/53201031865)) passed. The
  Windows tests took 26 to 51 minutes in five shards, and the Linux
  tests 30 to 53 minutes in four. It attached the 11 files and
  published the release at 22:20:55 UTC. It was never public
  without its files.
- On 2027-01-01, all 11 files were downloaded into an empty
  folder. The size and SHA-256 of each equal GitHub's. `sha256sum -c`
  passed for `SHA256SUMS-linux` (4 files), `SHA256SUMS-windows`
  (2) and `SHA256SUMS-sources` (2). The `.deb`
  holds the five C++ libraries, the three extensions and the 22 PDF
  editions. The build log shows the C++ parts packed into the setup
  program.

### Release 2.39.0

Published 2026-12-31 (10:50 UTC), tagged 2026-12-31 (09:39 UTC).
2.39.0 is a minor release: it adds features. It
holds the work merged into `develop` since the 2.38.0 tag. Section 4
lists the pull requests:
- **3D view** (#671, #677): one card shows at most six values, chosen from
  what the scenario contains. A click opens all of them. The body rate, the
  battery, the stored data, the delta-V and the propellant change during a
  run.
- **Pointing error** (#677): a run with Target pointing records it.
- **NASA cFS** (#669): no command goes out before cFS is connected (K-72).
- **C++** (#674, #676): the pace of the live 3D view, and the loops with
  device firmware. The models of the power bus, the heaters and the data
  store stay in Python.
- **Threads** (#672): Qt's classes are made before a worker starts (K-73).
- **Documents** (#679): the guides, the manual and the pictures match the app.
- **Tests** (#668, #673, #675, #678): no change of the app.

**No simulation result changes.** The golden files are the same as in 2.38.0,
apart from the new series of template 15.

The scenario file stays at schema version 49. The budgets section stays at
its own version 4, the thermal section at 12 and the firmware section at 1.

The app contains no part of cFS. The user gets it from NASA, with its own
licence. NEPTUNE stays parked and is not in this release.

#### How 2.39.0 was tagged and published

- The release pull request #680 was merged at 08:21:55 UTC on 2026-12-31
  as `82d169e`, with a merge commit. Its head was `b58e7af`. There,
  "SpaceMissionStudio" ([run 52922047973](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/52922047973)), the licences, the
  install scripts, the Windows installer and the release guard
  passed. "SpaceMissionStudio C++" ([run 52913112828](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/52913112828))
  passed on `3873f95`, the commit under the release's own two commits,
  which change no C++ part. The tree of `82d169e` is the tree of
  `b58e7af`.
- The Linux and Windows shards of the pull request were the full suite.
  No second full suite ran in a cloud container.
- Nobody has tried the how-to of cFS, cFS in WSL or the how-to of the ground
  link yet. They stay in `BACKLOG.md` (CFS-77, GL-68).
- CI ("SpaceMissionStudio") on `develop`'s head `82d169e`
  ([run 52930605314](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/52930605314)) passed at 09:31 UTC.
- The tag workflow ([run 52941200555](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/52941200555)) ran from 09:38:47 to
  09:39:54 UTC. It ran the release check on `82d169e` and passed.
  Nothing else was merged into `develop` before the tag.
- The tag workflow (github-actions) tagged `spacemissionstudio-v2.39.0`
  (annotated, not signed, D-13; tag object `536bd01`,
  `536bd0161d3a08d06f3e85aafd6ac5c28eed012f`) on commit `82d169e`
  (`82d169ee527c84e6a7ccb41212c1b9b3df68185e`) at 09:39:48 UTC on
  2026-12-31, the day of the CHANGELOG heading.
- The release workflow ([run 52941342713](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/52941342713)) passed. The
  Windows tests took 26 to 51 minutes in five shards, and the Linux
  tests 36 to 65 minutes in four. It attached the 11 files and
  published the release at 10:50:59 UTC. It was never public
  without its files.
- On 2027-01-01, all 11 files were downloaded into an empty
  folder. The size and SHA-256 of each equal GitHub's. `sha256sum -c`
  passed for `SHA256SUMS-linux` (4 files), `SHA256SUMS-windows`
  (2) and `SHA256SUMS-sources` (2). The `.deb` holds the five
  C++ libraries and the three extensions. The build log shows them
  packed into the setup program.

### Release 2.38.0

Published 2026-12-30 (18:58 UTC), tagged 2026-12-30 (17:57 UTC).
2.38.0 is a minor release: it adds features. It
holds the work merged into `develop` since the 2.37.0 tag. Section 4
lists the pull requests:
- **NASA cFS** (#655): the flight software of a run is on the Software Bus of
  a cFS on the same computer. The apps of cFS get its messages, send
  commands, decide the mode changes and fly a plan. The app writes the files
  for the cFS, records a run and repeats it without cFS. Template 56 is the
  example.
- **Attitude control** (#660): the user chooses a controller, designs one
  without code, or writes the law in C. A test compares them. The frequency
  response is new. Template 57 has a steering law.
- **Satellites** (#657): a gallery with the satellites of all example missions,
  for a new spacecraft or in place of another one.
- **Forms** (#656): no box for JSON. Two parameters got a field.
- **Speed** (#662, #663): the app's modules of each step are in C++.
- **Tests** (#647, #658, #664, #665): a test makes sure that each setting
  of a template can be made from a blank scenario. The test runs share out
  their work.

**Results change by rounding only,** but for K-69. The golden files are the
same as in 2.37.0, apart from the new templates 56 and 57.

The scenario file goes from schema version 46 to 49. Each migration only
sets the version, so every older file opens. A file saved with 2.38.0
does not open in 2.37.0 or earlier. The budgets section stays at its own
version 4, the thermal section at 12 and the firmware section at 1.

The app contains no part of cFS. The user gets it from NASA, with its own
licence. NEPTUNE stays parked and is not in this release.

#### How 2.38.0 was tagged and published

- The release pull request #666 was merged at 16:49:38 UTC on 2026-12-30
  as `5d2b203`, with a merge commit. Its head was `bbeba9d`. There,
  "SpaceMissionStudio" ([run 52781515408](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/52781515408)), "SpaceMissionStudio
  C++" ([run 52781515373](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/52781515373)), the licences, the install scripts and
  the release guard passed. The tree of `5d2b203` is the tree of
  `bbeba9d`.
- The `.deb` was also built in a cloud container from the same code,
  installed, and checked with the script of the release workflow.
- The Linux and Windows shards of the pull request were the full suite.
  No second full suite ran in a cloud container.
- Nobody has tried the how-to of cFS or cFS in WSL. The owner decided not to
  wait for it (CFS-77). Both stay in `BACKLOG.md`, with the try of the ground
  link's how-to (GL-68).
- CI ("SpaceMissionStudio") on `develop`'s head `5d2b203`
  ([run 52795621487](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/52795621487)) passed at 17:55 UTC.
- The tag workflow ([run 52807576699](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/52807576699)) ran from 17:56:36 to
  17:57:55 UTC. It ran the release check on `5d2b203` and passed.
  Nothing else was merged into `develop` before the tag.
- The tag workflow (github-actions) tagged `spacemissionstudio-v2.38.0`
  (annotated, not signed, D-13; tag object `276766e`,
  `276766e6f435449aeac2c22528fb7997a7f3538e`) on commit `5d2b203`
  (`5d2b203459b3d903883d105f7214e80236118284`) at 17:57:47 UTC on
  2026-12-30, the day of the CHANGELOG heading.
- The release workflow ([run 52807787424](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/52807787424)) passed. The
  Windows tests took 28 to 53 minutes in five shards, and the Linux
  tests 31 to 51 minutes in four. It attached the 11 files and
  published the release at 18:58:50 UTC. It was never public
  without its files.
- After the publication, all 11 files were downloaded into an empty
  folder. The size and SHA-256 of each equal GitHub's. `sha256sum -c`
  passed for `SHA256SUMS-linux` (4 files), `SHA256SUMS-windows`
  (2) and `SHA256SUMS-sources` (2). The `.deb` holds the five
  C++ libraries and the three extensions. The build log shows them
  packed into the setup program.

### Release 2.37.0

Published 2026-12-30 (04:25 UTC), tagged 2026-12-30 (02:36 UTC).
2.37.0 is a minor release: it adds features. It
holds the work merged into `develop` since the 2.36.0 tag. Section 4
lists the pull requests:
- **Ground link** (#637, #644, #652, #653): a run sends CCSDS packets to a ground
  tool on the same computer, over TCP or UDP. It takes commands from the
  tool. The app writes the files for Yamcs, for AIT-Core and in XTCE 1.2. A
  recorded run gives the same results again. The how-to for Yamcs has steps
  for Linux and Windows.
- **Payloads** (#643, #649): eight kinds with their pages, the command
  `payloads` and template 55.
- **Maps and 3D view** (#642, #649, #650): the ground that a camera sees,
  targets that light up, and picture times for a place. The Earth
  has 0.6 km for each pixel, and the lines are thicker.
- **Quaternions** (#641): the vector part first and the scalar part last,
  as Markley and Crassidis write them. The files keep their order.
- **Speed** (#646, #648): Home reads only what a card shows, and the
  search for thermal contacts takes 0.1 to 0.2 s for each model.
- **Corrections** in the release pull request: the plots at the end of a run
  (K-63), and places on the ground near the camera (K-64). Form fields no
  longer move by themselves (K-67).
- **Tests** (#645, #652): a test of Basilisk's logger, and a count that shows
  no Python in a step of the ground link. The release workflow checks the
  ground link in each installed package (GL-67).

**No result of a run changes.** The golden files are the same as in
2.36.0, apart from the new template 55.

The scenario file goes from schema version 44 to 46. Each migration only
sets the version, so every older file opens. A file saved with 2.37.0
does not open in 2.36.0 or earlier. The budgets section stays at its own
version 4, the thermal section at 12 and the firmware section at 1.

The link to NASA's core Flight System (#651) is a design and a trial. The
app has no part of it in this release. NEPTUNE stays parked and is not in
this release.

#### How 2.37.0 was tagged and published

- The release pull request #654 was merged at 01:20:59 UTC on 2026-12-30
  as `50bf473`, with a merge commit. Its head was `0fe884c`. There,
  "SpaceMissionStudio" ([run 52641873753](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/52641873753)), "SpaceMissionStudio
  C++" ([run 52641873727](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/52641873727)), the licences, the install scripts and
  the release guard passed. The tree of `50bf473` is the tree of
  `0fe884c`.
- The pull request changes the release workflow, so that workflow ran on it
  ([run 52641874209](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/52641874209)). It built the complete `.deb` and the
  setup program and installed both. Each installed app delivered the
  telemetry of a run (GL-67).
  Its last job, "quality", was cancelled by mistake. It passed when it ran again.
- The owner saw form fields that moved by themselves while the release
  waited. The correction (FORM-2, K-67) came into the pull request before the
  merge, and every check ran again.
- The Linux and Windows shards of the pull request were the full suite.
  No second full suite ran in a cloud container.
- Nobody who is new to Yamcs had done the how-to of the ground link before
  the release. The owner decided to publish first (GL-68).
- CI ("SpaceMissionStudio") on `develop`'s head `50bf473`
  ([run 52653744733](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/52653744733)) passed at 02:34 UTC.
- The tag workflow ([run 52664024466](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/52664024466)) ran from 02:35:18 to
  02:36:23 UTC. It ran the release check on `50bf473` and passed.
  Nothing else was merged into `develop` before the tag.
- The tag workflow (github-actions) tagged `spacemissionstudio-v2.37.0`
  (annotated, not signed, D-13; tag object `7e6ef44`,
  `7e6ef44fd69eb98cbe9a0fb7991d79522b3fbfa2`) on commit `50bf473`
  (`50bf473a0a855af54b888bea0d101ec24dbdecff`) at 02:36:17 UTC on
  2026-12-30, the day of the CHANGELOG heading.
- The release workflow ([run 52664168007](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/52664168007)) passed. The
  Windows tests took 33 to 57 minutes in five shards, and the Linux
  tests 34 to 74 minutes in four. It attached the 11 files and
  published the release at 04:25:48 UTC. It was never public
  without its files.
- After the publication, all 11 files were downloaded into an empty
  folder. The size and SHA-256 of each equal GitHub's. `sha256sum -c`
  passed for `SHA256SUMS-linux` (4 files), `SHA256SUMS-windows`
  (2) and `SHA256SUMS-sources` (2). The `.deb` holds the five
  C++ libraries and the ground link's extension. The build log shows them
  packed into the setup program.

### Release 2.36.0

Published 2026-12-29 (08:36 UTC), tagged 2026-12-29 (07:28 UTC).
2.36.0 is a minor release: it adds features. It
holds the work merged into `develop` since the 2.35.0 tag. Section 4
lists the pull requests:
- **Basilisk 2.13.0** (#613), with pillow 13.0.0. The Windows version has
  it from the archive `windows-stack-2`.
- **Multi-body simulation** (#630, #632): arms and booms with moving
  joints, and solar arrays and booms that open. Two spacecraft can dock and
  separate, also with a guided approach or an arm. Contact studies and the
  loads in the joints are new, and so are templates 53 and 54.
- **Satellites** (#626, #631): a detailed 3D model with its masses and
  surfaces in every template, and solar array drives on nine of them.
- **3D view** (#629, #632, #633, #634): joints that move, and the orbit and
  the attitude in numbers. The ground track has a colour of its own. Frames
  are at recorded times, and the view opens at the time that you picked.
- **Corrections** (#613, #624, #626, #628, #629, #631): meshed thermal parts
  in a moved group (K-61), and the planned power of solar arrays. The stowed
  checks use the angles of joints. The ground map reads its picture again,
  and a rare error at the start is gone.
- **Tests and rules** (#625, #627, #635, #636): the Windows tests need no
  debugger of Microsoft. The tests of the C++ pages run on three runners. A
  time-critical feature must not use Python (NP-1).

**Some results change** (`docs/changes.md`, 2026-12-27 and 2026-12-28).
Basilisk 2.13.0 moves 25 of the 52 templates of 2.35.0 a little, and scenarios
of users in the same way. The new satellites change the templates with an
attitude, a thermal model, a budget or a surface model. The solar array
drives change templates 06, 26, 35, 36, 48 and 52 again. A drawn cover
that is within 25 mm over a face no longer shades it (SM-5).

The scenario file goes from schema version 38 to 44. Each migration only
sets the version, so every older file opens. A file saved with 2.36.0
does not open in 2.35.0 or earlier. The budgets section stays at its own
version 4, the thermal section at 12 and the firmware section at 1.

The design of the ground link (#637) is not in this release. It waits for
the owner's decisions. NEPTUNE stays parked and is not in this release.

#### How 2.36.0 was tagged and published

- The release pull request #638 was merged at 06:06:55 UTC on 2026-12-29
  as `7823428`, with a merge commit. Its head was `b07f62d`. There,
  "SpaceMissionStudio" ([run 52454055791](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/52454055791)), the Windows
  installer workflow ([run 52454049997](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/52454049997)), the licences, the
  install scripts and the release guard passed. The tree of `7823428` is
  the tree of `b07f62d`.
- "SpaceMissionStudio C++" passed on `241efdd`, the commit under the pull
  request ([run 52453249492](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/52453249492)). The pull request changes no
  C++ file.
- The `.deb` was built and installed in a cloud container before the
  merge, from the same app code. All 54 templates gave their recorded
  results. The package ran with the network cut off, and its window
  opened. That build took Qt's headers from conda-forge, because the
  container cannot reach Qt's own files. The published package has Qt's own.
- The Linux and Windows shards of the pull request were the full suite.
  No second full suite ran in a cloud container.
- CI ("SpaceMissionStudio") on `develop`'s head `7823428`
  ([run 52461677530](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/52461677530)) passed at 07:20 UTC.
- The tag workflow ([run 52472942267](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/52472942267)) ran from 07:27:39 to
  07:28:43 UTC. It ran the release check on `7823428` and passed.
  Nothing else was merged into `develop` before the tag.
- The tag workflow (github-actions) tagged `spacemissionstudio-v2.36.0`
  (annotated, not signed, D-13; tag object `aa200fa`,
  `aa200fa8d8523dfb3514244fbc0f7f2c9a3759d9`) on commit `7823428`
  (`7823428d7433c78c10fa9d7157fa03995a2b0757`) at 07:28:37 UTC on
  2026-12-29, the day of the CHANGELOG heading.
- The release workflow ([run 52473086977](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/52473086977)) passed. The
  Windows tests took 27 to 50 minutes in five shards, and the Linux
  tests 28 to 61 minutes in four. It attached the 11 files and
  published the release at 08:36:41 UTC. It was never public
  without its files.
- After the publication, all 11 files were downloaded into an empty
  folder. The size and SHA-256 of each equal GitHub's. `sha256sum -c`
  passed for `SHA256SUMS-linux` (4 files), `SHA256SUMS-windows`
  (2) and `SHA256SUMS-sources` (2). The `.deb` holds the five
  C++ libraries. The build log shows them packed into the setup program.

### Release 2.35.0

Published 2026-12-28 (08:38 UTC), tagged 2026-12-28 (07:09 UTC).
2.35.0 is a minor release: it adds features. It
holds the work merged into `develop` since the 2.34.0 tag. Section 4
lists the pull requests:
- **C++ parts** (#598, #599, #600, #604, #608): the plots, all 3D views,
  the look of the app, and the forms of a scenario. The ray tracing and the
  thermal solver are in C++ too. An install from source keeps the Python code.
- **Windows without Microsoft files** (#612, #614, #615): Python, Qt,
  NumPy, pandas and Basilisk built with GCC, and the C++ parts too.
- **3D view** (#604, #608): the maps of the other central bodies, the
  shape of Eros, and the eclipse light on a spacecraft.
- **Orbit tools** (#607, #616): orbit design, coverage, Sun outages, a TLE
  from a run, the trajectory difference, and orbit knowledge.
- **Mission Sequence** (#618): eleven more stop events, and finite burns.
- **Attitude** (#606, #611): the modes of a wheel's rotor in the pointing
  budget, the B-dot detumble, and template 52.
- **Corrections** (#605, #609, #619): short thruster pulses (K-59), drag
  around a body without an atmosphere, and the evidence of a firmware test
  with dropped steps.
- **Corrections of the release itself** (#620), found on the new pictures.
  The **Generate** dialog of a thermal model opened with a tiny 3D preview.
  A part's colour was missing on its button in the 3D model editor. Both
  came with the C++ parts, so 2.34.0 does not have these faults.
- **The Earth on the app icon** (#622). A test on Windows could not read the
  picture, after #620 was merged. So `d9cc93e`, the merge of #620, was not
  tagged. The icon now tries again after a failed read (ICON-1).
- **Documents** (#601, #603, #610, #617): pages for beginners, forms for
  issues, and the sources and disclaimer pages, also in the app.
- **The fork** (#602): Basilisk's own folders follow the original
  repository. The app does not use them.

**Some results change** (K-59, `docs/changes.md`, 2026-12-27). A run with
pulsed thrusters uses rkf45 when the scenario chooses rkf78. Templates
11, 12 and 17 give other values, and their golden files are written again.
Those of the other templates are byte for byte the ones of 2.34.0. On
Windows, sensor noise for a given seed differs from the setup programs up
to 2.33.0 (K-58).

The scenario file goes from schema version 36 to 38. Each migration only
sets the version, so every older file opens. A file saved with 2.35.0
does not open in 2.34.0 or earlier. The budgets section stays at its own
version 4, the thermal section at 12 and the firmware section at 1.

The app stays on Basilisk 2.12.0. `packaging/constraints.txt` and
`packaging/constraints-dev.txt` are unchanged since 2.34.0. The move to
Basilisk 2.13.0 (#613) is not in this release. NEPTUNE stays parked and is
not in this release.

#### How 2.35.0 was tagged and published

- The release pull request #620 was merged at 03:24:49 UTC on 2026-12-28
  as `d9cc93e`, with a merge commit. Its last head was `a875130`. There,
  "SpaceMissionStudio" ([run 52210931119](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/52210931119)), "SpaceMissionStudio C++"
  ([run 52210931228](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/52210931228)), the licences, the install scripts and the
  release guard passed. The tree of `d9cc93e` is the tree of `a875130`.
- The Windows installer workflow passed on the first commit of the pull
  request, `3d8a426` ([run 52207012520](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/52207012520)).
- The `.deb` was built and installed in a cloud container before the
  merge, from `3d8a426`. All 52 templates gave their recorded results.
  That build took Qt's headers from conda-forge, because the container
  cannot reach Qt's own files. The published package has Qt's own.
- The new pictures showed two faults of the C++ parts. #620 corrects
  them, each with a test that failed before.
- The Linux and Windows shards of the pull request were the full suite.
  No second full suite ran in a cloud container.
- `d9cc93e` was not tagged. CI on it failed in the Windows shard 5/5, also
  in its one repeat ([run 52216666520](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/52216666520)). The app icon's Earth
  picture did not load in `tests/gui/test_icons.py`. #622 makes the
  icon read the picture again after a failed read, and logs Qt's reason.
  It was merged at 05:49 UTC as `1bf506f`; its last head was `4adf8a1`
  ([run 52228575387](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/52228575387) passed).
- The release run then failed once on the same test, with Qt's reason
  "Unsupported image format". An earlier test in the same process had read
  a picture without an application object. The Windows Qt then has no JPEG
  reader (decision QAPP-1). Only the tests did this, so the tag stayed as
  it was, and the failed job ran once more.
- The installed app was checked on Windows before the tag. It read its 14
  JPEG files 2,520 times without a failure, and closed with exit code 0
  six times ([run 52240570299](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/52240570299), [run 52242653916](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/52242653916)).
  The first run is red: its check script crashed as it ended itself.
- CI ("SpaceMissionStudio") on `develop`'s head `1bf506f`
  ([run 52234446556](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/52234446556)) passed at 06:39 UTC.
- The tag workflow ([run 52245176646](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/52245176646)) ran from 07:08:03 to
  07:09:07 UTC. It ran the release check on `1bf506f` and passed.
  Nothing else was merged into `develop` before the tag.
- The tag workflow (github-actions) tagged `spacemissionstudio-v2.35.0`
  (annotated, not signed, D-13; tag object `15093a9`,
  `15093a952ecf9b795ff0be1e18f739663b42ebb3`) on commit `1bf506f`
  (`1bf506fa97be187a5a7a3742d7ee601dbb65e713`) at 07:09:02 UTC on
  2026-12-28, the day of the CHANGELOG heading.
- The release workflow ([run 52245320236](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/52245320236)) passed on its second attempt. The
  Windows tests took 19 to 36 minutes in five shards, and the Linux
  tests 24 to 43 minutes in four. It attached the 11 files and
  published the release at 08:38:50 UTC. It was never public
  without its files.
- After the publication, all 11 files were downloaded into an empty
  folder. The size and SHA-256 of each equal GitHub's. `sha256sum -c`
  passed for `SHA256SUMS-linux` (4 files), `SHA256SUMS-windows`
  (2) and `SHA256SUMS-sources` (2). The `.deb` holds the five
  C++ libraries. The build log shows them packed into the setup program.

### Release 2.34.0

Published 2026-12-27 (03:28 UTC), tagged 2026-12-27 (02:44 UTC).
2.34.0 is a minor release: it adds features. It
holds the work merged into `develop` since the 2.33.0 tag. Section 4
lists the pull requests:
- **Flight software and SIL** (#581): starters in Python and C++, and the
  interfaces as JSON and XTCE. A SIL run has commands and events, sends
  telemetry packets to a UDP port, and flies several spacecraft. A Monte
  Carlo batch can fly the program too. The user chooses modules and
  pointing modes. The user's own commands can build the firmware, after
  the user agrees.
- **Radiation dose** (#583): the dose of the trapped particles behind an
  aluminium shield, with NIST's SHIELDOSE-2 tables.
- **Fields beyond the Earth** (#584): gravity fields of the Moon, Venus,
  Mercury and Jupiter, and a magnetic dipole of Mercury and Jupiter.
- **The Earth's albedo and infrared pressure** (#585), off by default.
- **Budgets** (#588): the system modes as the load of a run, Eb/N0 and
  attenuation tables, and one report as PDF, Markdown or CSV.
- **Thermal** (#589): Sun-tracking arrays turn in the ray-traced model,
  off by default, and the correction of K-57.
- **Notices** (#592): the eleven libraries inside Basilisk's packages.
- **Documents and pictures** (#594) for 2.34.0.

**One thermal result changes** (K-57, `docs/changes.md`, 2026-12-26).
Ray-traced **Arrays** on a 3D model that draws the same fixed wings gave
wrong temperatures. In template 27, the wings came out at about -256 °C
(all ray tracing on). They are now between -72 °C and +90 °C. The option is off by default, and no template uses it. The golden
files of the templates are byte for byte those of 2.33.0.

**Low orbits around the Moon and Mercury** no longer count as re-entered
below 100 km, because these bodies have no atmosphere. A run there warns
when the spacecraft goes below the surface (GF-7).

**Copy as script** now passes the order of the gravity field. A script
of a scenario with an order below its degree flew the full field.

The scenario file goes from schema version 33 to 36. Each migration only
sets the version, so every older file opens. A file saved with 2.34.0
does not open in 2.33.0 or earlier. The budgets section goes to its own
version 4 and the thermal section to 12. The firmware section stays at 1.

Basilisk is unchanged, and `packaging/constraints.txt` and
`packaging/constraints-dev.txt` are unchanged since 2.33.0. NEPTUNE
stays parked and is not in this release.

**Linux only at first** (K-58, decision WIN-1): the Windows setup program
was added when it held no proprietary Microsoft files.

#### How 2.34.0 was tagged and published

- The release pull request #595 was merged at 01:56:46 UTC on
  2026-12-27 as `8de74d5`, with a merge commit. Its last head was
  `cc64795`. There, "SpaceMissionStudio" ([run 52034570413](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/52034570413)), the
  licences, the install scripts, the release guard and the Windows
  installer passed. The tree of `8de74d5` is the tree of `cc64795`.
- The pull request changed the release workflow, so it ran that too
  ([run 52034570312](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/52034570312)). The run built and installed the `.deb`. It
  skipped the Windows build, because 2.34.0 is in
  `packaging/releases_without_windows.txt`, and attached nothing.
- #594 (the documents and pictures) landed with #595 and was not merged
  on its own.
- A test of the installed `.deb` found a fault before the merge: a low
  orbit around the Moon counted as re-entered. #595 corrects it (GF-7).
- The owner chose on 2026-12-27 to publish for Linux first and to add
  the Windows setup program later.
- The Linux and Windows shards of the pull request were the full suite.
  No second full suite ran in a cloud container.
- CI ("SpaceMissionStudio") on `develop`'s head `8de74d5`
  ([run 52041085980](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/52041085980)) passed at 02:39 UTC at its first attempt.
- The tag workflow ([run 52046090097](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/52046090097)) ran from 02:43:56 to
  02:44:55 UTC. It ran the release check on `8de74d5` and passed.
  Nothing else was merged into `develop` before the tag.
- The tag workflow (github-actions) tagged `spacemissionstudio-v2.34.0`
  (annotated, not signed, D-13; tag object `19889e1`,
  `19889e1e99d3a3b032d4b0c772b660668d01628c`) on commit `8de74d5`
  (`8de74d579f11c3f0ea154ce990b9e7a76974030c`) at 02:44:49 UTC on
  2026-12-27, the day of the CHANGELOG heading.
- The release workflow ([run 52046181081](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/52046181081)) passed at the first attempt. The
  Windows tests took 19 to 41 minutes in five shards, and the Linux
  tests 23 to 31 minutes in four. It attached the 8 files and
  published the release at 03:28:17 UTC. It was never public
  without its files.
- After the publication, all 8 files were downloaded into an empty
  folder. The size and SHA-256 of each equal GitHub's. `sha256sum -c`
  passed for `SHA256SUMS-linux` (4 files) and `SHA256SUMS-sources` (2).
  The `.deb` holds no Windows program or library.
- **The Windows setup program** was added later on the same day. The
  workflow "SpaceMissionStudio Windows installer" built it from the
  published wheel ([run 52187130377](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/52187130377), on `develop` at `aa2958d`). The
  run installed it silently and compared all templates with their
  recorded results. It attached 3 files at 23:47 UTC: the setup program
  (458,527,352 bytes, SHA-256
  `4acac7e9c57ebbde7e80292a02e6fb2307ea63679b9c3b209c3dfdb68601f528`),
  its bill of materials and `SHA256SUMS-windows`.
- Before that, six runs repeated the full suite on the same Python and
  Qt build ([run 52163428364](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/52163428364)). Five passed. In one, the web page of the
  3D model editor gave no answer within 20 seconds. The earlier Windows
  build did the same twice in December. A comparison of both builds
  followed: 480 of 480 page tests passed on each.
- The installed app also opened its window with Windows' own window
  system ([run 52182499775](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/52182499775)). This was a run of a work branch. It was
  stopped after that step, because a newer commit replaced it.

### Release 2.33.0

Published 2026-12-26 (22:27 UTC), tagged 2026-12-26 (21:34 UTC).
2.33.0 is a minor release: it adds features. It
holds the work merged into `develop` since the 2.32.0 tag. Section 4
lists the pull requests:
- **A quicker window** (#578, #586): the window answers while a
  calculation runs in the background. After the start, the areas are
  built in about 45 short steps. The shading check of faces, undo, live
  plots, the first visit to Orbit and typing are faster too.
- **Sweep and solve** (#570, #575, #579): a parameter sweep over a grid
  or paired values, and a solve that finds the values that meet goals.
  Both have a page in the app and a command.
- **Overrides** (#576): a value, a message or a module of the built
  simulation replaced on purpose. The run records each one with its
  reason. A Monte Carlo batch can disperse any module attribute.
- **Ephemeris and model choices** (#571): JPL's DE440 as a download, and
  three model choices on the page that uses them.
- **Copy as script on Compare and Monte Carlo** (#580).
- **Firmware forms** (#587): the values of the `firmware` section that
  only the scenario file could change.
- **Fixes and tests** (#572, #573, #577): the rail's first frame, a
  stored thermal solve that another program holds, and a test of the
  workspace lists. The backlog is refreshed (#582).

The time that the window did not answer, before and after. Measured
offscreen on Linux with 4 processors and without a graphics card, on
`develop` at `40e0e67` and with the fixes. Windows was not measured:

| Action | Before | After |
|---|---|---|
| One repaint while a calculation runs | 0.6 s to 4.8 s | 0.012 s |
| Share of a thermal solve that blocks the window | 60 % | 16 % |
| Right after the start | about 2.2 s | 0.25 s |
| Open template 48 | 1.3 s | 0.35 s |
| Share of a long run that live plots block | 33 % | 4 % |
| First visit to Orbit | 0.4 s | 0.03 s |
| Undo an edit of the scenario's name | 0.4 s | 0.1 s |
| Type 11 letters of the scenario's name | 0.6 s | 0.08 s |

**No result changes.** The golden files of the templates are byte for
byte those of 2.32.0. K-57 is a known problem of 2.32.0 that this release
does not correct.

The scenario file goes from schema version 28 to 33. Each migration only
sets the version, so every older file opens. A file saved with 2.33.0
does not open in 2.32.0 or earlier. The thermal section stays at its own
version 11, the budgets section at 3 and the firmware section at 1.

Basilisk is unchanged, and `packaging/constraints.txt` and
`packaging/constraints-dev.txt` are unchanged since 2.32.0. NEPTUNE
stays parked and is not in this release.

#### How 2.33.0 was tagged and published

- The release pull request #590 was merged at 19:46:58 UTC on
  2026-12-26 as `f4e36c9`, with a merge commit. Its last head was
  `00747c1`. There, "SpaceMissionStudio" ([run 51993148155](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/51993148155)), the
  licences, the install scripts and the release guard passed. The tree
  of `f4e36c9` is the tree of `00747c1`.
- #587 (the firmware forms) landed with #590. Its branch was merged into
  the release branch, and it was not merged on its own.
- A `.deb` built from the release branch installed and validated the 51
  templates. It ran template 01 and a parameter sweep of two points. The
  Windows installer passed ([run 51993144638](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/51993144638)).
- A fault was found before the tag, in the new pictures of the
  documentation. After a firmware test run, the firmware page showed the
  Tests tab and not the Report tab. #587 had put a Setup tab in front,
  and the page went to its tabs by number. `f4e36c9` was not tagged.
- #591 corrects it: the page goes to the Report tab itself, and a test
  checks the tab. The test fails without the correction. On its head
  `8122743`, "SpaceMissionStudio" ([run 51999697967](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/51999697967)) passed. #591
  was merged at 20:41:31 UTC as `4ee1a22`, with a merge commit and the
  tree of that head.
- The Linux and Windows shards of the pull requests were the full suite.
  No second full suite ran in a cloud container.
- CI ("SpaceMissionStudio") on `develop`'s head `4ee1a22`
  ([run 52005785642](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/52005785642)) passed at 21:31 UTC at its first attempt.
- The tag workflow ([run 52011881254](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/52011881254)) ran from 21:33:45 to
  21:34:53 UTC. It ran the release check on `4ee1a22` and passed.
  Nothing else was merged into `develop` before the tag.
- The tag workflow (github-actions) tagged `spacemissionstudio-v2.33.0`
  (annotated, not signed, D-13; tag object `d9567b7`,
  `d9567b75076a53788116242946e48a33830cacc6`) on commit `4ee1a22`
  (`4ee1a227539879081d37e45566a3bc2b1c47149e`) at 21:34:47 UTC on
  2026-12-26, the day of the CHANGELOG heading.
- The release workflow ([run 52012006074](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/52012006074)) passed at the first attempt. The
  Windows tests took 21 to 40 minutes in five shards, and the Linux
  tests 31 to 46 minutes in four. It attached the 11 files and
  published the release at 22:27:20 UTC. It was never public
  without its files.
- After the publication, all 11 files were downloaded into an empty
  folder. The size and SHA-256 of each equal GitHub's. `sha256sum -c`
  passed for `SHA256SUMS-linux` (4 files), `SHA256SUMS-windows` (2) and
  `SHA256SUMS-sources` (2).

### Release 2.32.0

Published 2026-12-26 (14:00 UTC), tagged 2026-12-26 (13:14 UTC).
2.32.0 is a minor release: it adds features. It
holds the work merged into `develop` since the 2.31.0 tag. Section 4
lists the pull requests. #551 also holds the work of #559, which was
closed without a merge of its own:
- **Firmware in the loop, phase 1** (#540): firmware projects in the
  scenario, the build in the app, and the bench with ten device
  interfaces. A bench case can have faults, a Monte Carlo and bus frames.
  Wheel firmware can fly the scenario in a closed loop. The installers
  carry zig. The SIL runs get requirement criteria, boundary faults,
  debug values, pacing, Python checks and JUnit files.
- **Transparency** (#539, #543, #551, #557): the script export with the
  Basilisk calls and the import of its values; Copy as script; the debug
  run with breakpoints and decision logs; the dynamics model on the
  Environment page, task rates, the gravity order and an atmosphere of
  your own.
- **Spacecraft and environment models** (#545, #555, and #559 in #551):
  a GNSS receiver, a fine sun sensor and an accelerometer; blinding in
  the loop; spin-stabilised and momentum-bias modes; control moment
  gyros; slosh; Jacchia-Roberts; facet shadowing; more libration-point
  orbits with station keeping; end stops and two axes of array drives;
  antennas and store-and-forward on links; the trapped radiation belts.
- **Thermal** (#549, #562, #566): load profiles, heater control,
  parameters and goal seek, the material library and correlation. Also
  stored solves, network files, element moves, Nastran meshes and more
  ray-traced options.
- **3D model** (#548, #563): joints, glTF for STK, and optical
  properties per face of imported meshes.
- **Workspaces** (#546): the Attitude, Power, Comms and Spacecraft model
  areas complete, and the Budgets area folded into them.
- **Audit remnants** (#544, #561): no import cycles, and GUI tests
  through their controls. Also the element plane on the central body's
  equator, stale exports, and the owner check of batch files.
- **Integrator** (#554): rkf45 with its own error tolerance.
- **Fixes, tests and CI** (#552, #558, #560, #564 to #568): widgets
  placed before they are shown, and tests that measure sizes in the
  app's look. In CI, the reference data comes from the Actions cache,
  and the Qt install has retries.

**Results change** (decision RKT-1): existing runs with rkf45 move
slightly. The largest position difference in ten days of a 700 km
orbit from dp87 at a 10 s step:

| Integrator and step | 2.31.0 | 2.32.0 |
|---|---|---|
| rkf45, 10 s | 1.2 m | 1.2 m |
| rkf45, 30 s | 286 m | 2.5 m |
| rkf45, 60 s | 305 m | 1.5 m |

No template uses rkf45. Runs with the other integrators do not change.
Two estimates outside the run change. One is the wheel jitter of a
spacecraft with flexible arrays and a known wheel speed (WJ-9). The other
is the propellant budget of template 03 (FU-TD).

The golden files of 13 of the templates 01 to 50 are recorded again.
They have new events, new series, or another budget (templates 03 and
46). No run value in them moves.

The scenario file goes from schema version 16 to 28. Each migration only
sets the version, so every older file opens. A file saved with 2.32.0
does not open in 2.31.0 or earlier. The thermal section goes up to its
own version 11, and the budgets section stays at 3.

Basilisk is unchanged, and `packaging/constraints.txt` and
`packaging/constraints-dev.txt` are unchanged since 2.31.0. NEPTUNE
stays parked and is not in this release.

#### How 2.32.0 was tagged and published

- The release pull request #569 was merged at 12:26:26 UTC on
  2026-12-26 as `2270b6f`, with a merge commit. Its last head was
  `2dfac7f`. There, "SpaceMissionStudio" ([run 51941880302](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/51941880302)), the
  licences, the install scripts and the release guard passed. The tree
  of `2270b6f` is the tree of `2dfac7f`.
- #568 (tests only) landed with #569. Its branch was merged into the
  release branch, and it was not merged on its own.
- The run before, on `3cfb487` ([run 51936671942](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/51936671942)), failed on
  Windows 4/5 in one test of the style sheet, "Slot 'MainWindow::' not
  found". The test had dropped a main window without deleting it, and
  the garbage collector freed it later. The app has one main window and
  keeps it, so only the test changed.
- The Linux and Windows shards of the pull request were the full suite.
  No second full suite ran in a cloud container. A `.deb` built from
  `a61ace7` installed and validated the 51 templates. It ran template
  01, an rkf45 run, template 51 and the firmware cases RW-01 and RW-02
  with the bundled compiler. The Windows installer passed on `a61ace7`
  ([run 51936452722](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/51936452722)). The commits after it change only tests, their
  records and four PDF editions.
- The SUITP PDF edition was larger than the limit of 10,000 KiB. The
  cause was the dotted leaders of its contents (decision PDF-31). It
  is 7,530 KiB now.
- CI ("SpaceMissionStudio") on `develop`'s head `2270b6f`
  ([run 51947526253](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/51947526253)) passed at 13:13 UTC at its first attempt.
- The tag workflow ([run 51952779758](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/51952779758)) ran from 13:13:41 to
  13:14:37 UTC. It ran the release check on `2270b6f` and passed.
  Nothing else was merged into `develop` before the tag.
- The tag workflow (github-actions) tagged `spacemissionstudio-v2.32.0`
  (annotated, not signed, D-13; tag object `9d2ff27`,
  `9d2ff2713dc2447e42e09d81aaf420cce4f9d3e4`) on commit `2270b6f`
  (`2270b6f69e6eb083ccd48c6ae4b27786415ce19d`) at 13:14:31 UTC on
  2026-12-26, the day of the CHANGELOG heading.
- The release workflow ([run 51952873270](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/51952873270)) passed at the first attempt. The
  Windows tests took 27 to 41 minutes in five shards, and the Linux
  tests 24 to 38 minutes in four. It attached the 11 files and
  published the release at 14:00:09 UTC. It was never public
  without its files.
- After the publication, all 11 files were downloaded into an empty
  folder. The size and SHA-256 of each equal GitHub's. `sha256sum -c`
  passed for `SHA256SUMS-linux` (4 files), `SHA256SUMS-windows` (2) and
  `SHA256SUMS-sources` (2).

### Release 2.31.0

Published 2026-12-25 (13:10 UTC), tagged 2026-12-25 (12:22 UTC).
2.31.0 is a minor
release: it adds features. It holds the work merged into `develop`
since the 2.30.0 tag, the pull requests #520, #522, #524, #526 to #538,
#541, #542 and #547, and the release pull request:
- **Orbit runs** (#531, #532, #535): the Prince-Dormand 8(7) integrator
  `dp87` for orbit-only runs of months to ten years; the eclipse and the
  air density at mid-step for rkf78 and rkf45.
- **Workspaces** (#520, #522, #524, #526, #542): the Orbit area with an
  Overview, the spacecraft form's orbit sections, the lifetime, the
  propellant and the orbit results; the Power area; the Model area's
  Overview, equipment list, mass budget and design checks; the
  spacecraft form in ten subject sections.
- **Attitude gains** (#530): K and P from a bandwidth and a damping
  ratio.
- **Views** (#536, #537, #538): section, labels, grid and handles in the
  3D model view, and new parts at 0 kg; plots in the Earth-fixed or the
  orbit frame; read-out, zoom and eclipses on the thermal plots.
- **Monte Carlo** (#541): envelopes of an orbit batch, Add cases in the
  window with a convergence plot, and the series list of a custom
  outcome.
- **Tests, CI and records** (#527, #528, #529, #533, #534, #547): two
  order-dependent GUI tests and a Monte Carlo cancel test; full tests on
  every push to `develop`; the record of the 2.30.0 publication; the
  backlog refresh; pillow's CVE-2026-137940 accepted, not reached (K-25).

**Results change** (decisions MSE-1 to MSE-4). Existing runs with rkf78
(the default) or rkf45 can give other values than in 2.30.0, when they
have an eclipse or drag. The eclipse times, the power, the air density,
the drag and the orbit can move. The golden files of 41 of the 50
templates are recorded again. `docs/changes.md` gives values before and
after.

The largest position error in ten days of a 700 km orbit, against a
reference at a 10 s step:

| Integrator and step | 2.30.0 | 2.31.0 |
|---|---|---|
| rkf78, 60 s | 338 m | 0.5 m |
| rkf45, 10 s | 54.8 m | 1.2 m |
| rkf45, 30 s | 117.9 m | 286.2 m |
| rkf45, 60 s | 32.8 m | 304.6 m |

The rise of rkf45 at 30 s and 60 s is its own tolerance error, which the
old lag partly hid.

The scenario file goes from schema version 14 to 16: 15 the attitude
gains' design, and 16 the integrator `dp87`. Each migration only sets
the version, so every older file opens. The thermal section stays at its
own version 6 and the budgets section at 3.

Basilisk is unchanged, and `packaging/constraints.txt` and
`packaging/constraints-dev.txt` are unchanged since 2.30.0. NEPTUNE
stays parked and is not in this release.

#### How 2.31.0 was tagged and published

- The release pull request #550 was merged at 10:00:56 UTC on
  2026-12-25 as `60ef1bd`, with a merge commit. Its last head was
  `4c849b7`. There, "SpaceMissionStudio" (run 51759143211), the
  licences, the install scripts and the release guard passed.
- #541 was the last change in the release. Its branch was merged into
  the release branch first, and into `develop` before #550. Thus the two
  branches had two merge bases, and GitHub's merge of #550 brought back
  three record files of #541 that the release had deleted.
- CI on `60ef1bd` ([run 51767096438](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/51767096438))
  passed at its second attempt. At the first attempt, one Windows shard
  could not download its support data (HTTP 503). The tag workflow
  ([run 51778878876](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/51778878876)) then
  refused `60ef1bd` because of the three files. It tagged nothing.
- #553 deleted the three files. It was merged at 11:40:42 UTC as
  `b071b6c` (squash). Its tree is the tree of `4c849b7`.
- `releasing.md` section 6 now has a step for this: compare the merge
  commit with the tested head before the tag.
- The full suite ran in 12 parts in a cloud container: 9,646 tests
  passed and 5 were skipped. Two PDF tests failed in parts that ran on
  earlier commits of the branch, and both pass on `4c849b7`. A `.deb`
  built from the branch installed, validated the 50 templates, and ran
  template 01 and a `dp87` run. The Windows installer passed on
  `3101177`.
- The change record of the ICD grew, so its contents start at page 7
  now. A helper of the PDF tests read the contents only up to page 7.
  Thus the release pull request also corrects that helper.
- CI ("SpaceMissionStudio") on `develop`'s head `b071b6c`
  ([run 51779380283](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/51779380283))
  passed at its first attempt, at 12:21 UTC.
- The tag workflow ([run 51784320558](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/51784320558))
  ran from 12:22:04 to 12:23:00 UTC. It ran the release check on
  `b071b6c` and passed. Nothing else was merged into `develop` before
  the tag.
- The tag workflow (github-actions) tagged `spacemissionstudio-v2.31.0`
  (annotated, not signed, D-13; tag object `82b2f2e`,
  `82b2f2eeb991a2b05022434b8cc464cfece956de`) on commit `b071b6c`
  (`b071b6c3e74c647601fb578cad7d35efbfebdc88`) at 12:22:55 UTC on
  2026-12-25, the day of the CHANGELOG heading.
- The release workflow ([run 51784429953](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/51784429953))
  passed at the first attempt. The Windows tests took 17 to 35 minutes
  in five shards, and the Linux tests 21 to 38 minutes in four. It
  attached the 11 files and published the release at 13:10:19 UTC. It
  was never public without its files.
- After the publication, all 11 files were downloaded into an empty
  folder. The size and SHA-256 of each equal GitHub's. `sha256sum -c`
  passed for `SHA256SUMS-linux` (4 files), `SHA256SUMS-windows` (2) and
  `SHA256SUMS-sources` (2).

### Release 2.30.0

Published 2026-12-19 (22:44 UTC), tagged 2026-12-19 (22:04 UTC).
2.30.0 is a minor
release: it adds features. It holds the work merged into `develop`
since the 2.29.0 tag, the pull requests #500 to #519, #521 and #523,
and the release pull request:
- **Thermal coherence** (thermal coherence review slices S1 to S4,
  #505, #506, #507, #511): the Solve monitor with live progress, Cancel
  and a solve log; one Thermal workspace in the order of the work, with
  a workflow strip and kept solves; the 3D views with readouts and one
  colour scale; the Mesh tab with triangle elements, face sizes and the
  kept Generate choices.
- **Ideas from NASA's 42** (#508, #509, #510, #512 to #516):
  Sun-tracking solar arrays; the attitude timeline; links between two
  terminals with Doppler and template 49; wheel imbalance jitter in the
  pointing budget. Results › Sky View shows the body-frame sky, and
  template 32 checks its star tracker for blinding. Results › Relative
  Motion; the attitude gains read-out with control margins and actuator
  sizing; libration-point orbits with template 50. The app uses its own
  code; 42's licence allows ideas only.
- **Workspaces** (slices W0-2, M-2, C-1 and A-1, #518, #519, #521,
  #523): the workspace kit; the rail in the order of the work; the 3D
  model editor as pages of a Model area; the Comms and Attitude areas.
- **Fixes and records** (#500 to #504, #517): a closed 3D model editor
  no longer waits for its running job; CI shards by measured time; the
  record of the 2.29.0 publication and its screenshots; no orbit cards
  for the Sun, the Earth or the Moon on Results › Overview.

The scenario file goes from schema version 10 to 14: 11 solar array
drives, 12 links, 13 the attitude timeline and 14 libration-point
orbits. Each migration only sets the version, so every older file
opens. A spacecraft's thermal section goes up to its own version 6,
used only by a model with triangles, face sizes or kept Generate
choices. The golden files of the existing templates are unchanged, apart
from the new outputs of template 32 (`docs/changes.md`).

Basilisk is unchanged, and `packaging/constraints.txt` and
`packaging/constraints-dev.txt` are unchanged since 2.29.0. NEPTUNE
stays parked and is not in this release.

#### How 2.30.0 was tagged and published

- The release pull request #525 was merged at 21:29:07 UTC on
  2026-12-19 as `c445c89`, with a merge commit. Its last head was
  `0ad268f`. There, "SpaceMissionStudio" (run 50537093852), the
  licences, the install scripts and the release guard passed.
- While the pull request was open, #521 and #523 were merged into
  `develop` and folded into the release. The full suite passed in 12
  shards in a cloud container on the code of `3c31c87`. One GUI smoke
  test failed there only because its child process loaded the other
  checkout's version, and it passed in the release checkout. The tests
  that #521 and #523 touched passed locally, and CI ran the whole suite
  on the last head. A `.deb` built from the branch installed, validated
  template 50 and ran template 01.
- The SUITP edition was over the size limit of PDF-20. Thus the release
  pull request also holds decision PDF-30: no break points in the code
  of a table with fixed column widths.
- CI ("SpaceMissionStudio") on `develop`'s head `c445c89`
  ([run 50542017036](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/50542017036))
  passed at its first attempt, at 22:02 UTC. The Windows installer
  passed on `c445c89` too.
- The tag workflow ([run 50545380354](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/50545380354))
  ran from 22:03:11 to 22:04:17 UTC. It ran the release check on
  `c445c89` and passed. Nothing else was merged into `develop` before
  the tag.
- The tag workflow (github-actions) tagged `spacemissionstudio-v2.30.0`
  (annotated, not signed, D-13; tag object `d83b9b8`,
  `d83b9b8935fab2a1be7f7282b6fed268d52e0bd6`) on commit `c445c89`
  (`c445c89e1d7fd7847412ab1e096df75b1592c087`) at 22:04:11 UTC on
  2026-12-19, the day of the CHANGELOG heading.
- The release workflow ([run 50545488387](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/50545488387))
  passed at the first attempt. The Windows tests took 18 to 32 minutes
  in five shards, and the Linux tests 17 to 36 minutes in four. It
  attached the 11 files and published the release at 22:44:03 UTC. It
  was never public without its files.
- After the publication, all 11 files were downloaded into an empty
  folder. The size and SHA-256 of each equal GitHub's. `sha256sum -c`
  passed for `SHA256SUMS-linux` (4 files), `SHA256SUMS-windows` (2) and
  `SHA256SUMS-sources` (2).
- The release guard passed on `c445c89`.

### Release 2.29.0

Published 2026-12-18 (16:37 UTC), tagged 2026-12-18 (15:17 UTC).
2.29.0 is a minor
release: it adds features. It holds the work merged into `develop`
since the 2.28.0 tag, the pull requests #482 to #499, and the release
pull request:
- **Meshed thermal models** (#492, #494): a node can be cut into
  elements, each with its own temperature. A banded temperature map
  shows them on the 3D model. Generate from the 3D model always meshes,
  through a dialog with a live preview. Templates 33, 34 and 48 are
  meshed.
- **Thermal wave 2** (thermal review R5, R6 and R8, #485): the worst
  case per node with review margins. Cases can fly at their own epoch,
  beta angle or attitude. Ray-traced shading and radiation exchange are
  opt-in.
- **3D model editor** (model editor review slices S5 to S12, #486,
  #490, #491): placement against other parts, measuring, the mass
  report, the header strip, speed with detailed models, STL, glTF and
  STEP import, groups and multiple selection.
- **Flight software and SIL** (FSW review, slices FIL-04 and FIL-05,
  #484, #489): the export is built in the app. The SIL comparison has a
  timing tab, and the SIL form remembers the last choices. A live SIL
  panel has Stop above. Each SIL run is recorded and can be replayed
  offline.
- **Start-up** (#487): Home shows in about 1 s.
- **Templates you can build again** (template recreatability audit,
  #495): every value a template sets has a form row. Help › Template
  files opens the templates and their sample files. The End of Life
  page sweeps the lifetime against altitude (#496).
- **Fixes and records** (#482, #483, #488, #493, #498, #499): the
  record of the 2.28.0 publication. The meshed thermal solver no longer
  waits on the BLAS thread pool. The Generate dialog starts no preview
  after it closes. The release Windows smoke test is stopped from
  outside. The earlier runs are listed once. The Monte Carlo page retry
  test no longer depends on timing.

The scenario file stays at schema version 10. A spacecraft's thermal
section goes up to its own version 5: margins, case flight fields,
radiation and mesh. A model is saved at the lowest version that holds
what it uses. The golden files of templates 33, 34 and 48 change with
their meshes (`docs/changes.md`).

Basilisk is unchanged, and `packaging/constraints.txt` is unchanged
since 2.28.0. `packaging/constraints-dev.txt` adds cascadio 0.1.1, the
optional STEP reader, which the installers do not carry (ST-1). NEPTUNE
stays parked and is not in this release.

#### How 2.29.0 was tagged and published

- The release pull request #497 was merged at 13:54:01 UTC on
  2026-12-18 as `6c8a70a`, with a merge commit. Its last head was
  `315f2c2`. There, "SpaceMissionStudio" (run 50294971445), "Canary
  Build" (run 50294971289), the licences, the install scripts and the
  release guard passed. The Windows installer passed on `9e9723d`.
- While the pull request was open, #495, #496, #498 and #499 were
  merged into `develop` and folded into the release. The full suite
  passed in 12 shards in a cloud container on `353a9c9`: 9035 tests.
  After the later folds, the tests that they touched passed locally,
  and CI ran the whole suite on the last head. A `.deb` built from the
  branch installed, validated template 33 and ran template 01.
- CI ("SpaceMissionStudio") on `develop`'s head `6c8a70a`
  ([run 50309441501](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/50309441501))
  passed at its first attempt, at 14:56 UTC. The Windows installer
  passed on `6c8a70a` too.
- The tag workflow ([run 50324600240](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/50324600240))
  ran from 15:16:46 to 15:17:52 UTC. It ran the release check on
  `6c8a70a` and passed. Nothing else was merged into `develop` before
  the tag.
- The tag workflow (github-actions) tagged `spacemissionstudio-v2.29.0`
  (annotated, not signed, D-13; tag object `4721a5e`,
  `4721a5e7168a9049d79a73c39f92ee06b109c946`) on commit `6c8a70a`
  (`6c8a70a214231a0f0198f3f038f2b2a9a23eede8`) at 15:17:45 UTC on
  2026-12-18, the day of the CHANGELOG heading.
- The release workflow ([run 50324798096](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/50324798096))
  passed at the first attempt. The Windows tests took 24 to 56 minutes
  in three shards, and the Linux tests 29 and 74 minutes in two. It
  attached the 11 files and published the release at 16:37:01 UTC. It
  was never public without its files.
- After the publication, the wheel, the sdist, both installers, their
  bills of materials and the three checksum files were downloaded into
  an empty folder. `sha256sum -c` passed for `SHA256SUMS-linux`
  (4 files) and `SHA256SUMS-windows` (2). The two Qt source archives
  were not downloaded: the SHA-256 of each in `SHA256SUMS-sources`
  equals GitHub's digest of the attached file.
- The release guard passed on `6c8a70a`.

### Release 2.28.0

Published 2026-12-17 (04:17 UTC), tagged 2026-12-17 (03:41 UTC).
2.28.0 is a minor
release: it adds features. It holds the work merged into `develop`
since the 2.27.0 tag, the pull requests #467 to #480, and the release
pull request:
- **Detailed templates** (template detail review, #471, #478, #480):
  datasheet sensors, a four-wheel pyramid and navigation errors in the
  spacecraft presets and the showcase templates; degree-80 gravity where
  solar pressure is on; real power loads in 07 and 19; equipment lists in
  23 and 26; thermal models on 23, 26, 35 and 36.
- **Template 48** (#474): an Earth-observation microsatellite with a
  39-node thermal model and five cases.
- **Home** (home screen review, #472): Continue, Start here, pinned and
  filtered recent scenarios, the recovered-work card and a faster start.
- **Look and feel** (#470, #475, #476, #477): the visual sweep fixes
  VS-01 to VS-17, one spacing grid, aligned cards. Results ›
  Plots has one Export menu. Temperatures use a plasma scale, and
  commands are in sentence case.
- **Fixes and records** (#467, #468, #469, #473, #479): the record of
  the 2.27.0 publication and the release guard without Issues. Two
  Windows test races, the style-sheet swap test and the theme-switch
  crash are fixed.

The file formats do not change: the scenario file stays at schema
version 10, and no field is added. The golden files of 14 templates
change with the detailed templates, and template 48 adds its own
(`docs/changes.md`).

Basilisk is unchanged, and `packaging/constraints.txt` and
`packaging/constraints-dev.txt` are unchanged since 2.27.0. NEPTUNE
stays parked and is not in this release.

#### How 2.28.0 was tagged and published

- The release pull request #481 was merged at 02:41:56 UTC on
  2026-12-17 as `aa49263`, with a merge commit. Its last head was
  `b40f7b2`. There, "SpaceMissionStudio" (run 49953973505), "Canary
  Build" (run 49953973513), the licences, the install scripts and the
  release guard passed. The Windows installer passed on `8f86c61`.
- Before the merge, the full suite passed in 12 shards in a cloud
  container: 8724 tests on the branch. A `.deb` built from the branch
  installed, validated template 48 and ran template 01.
- CI ("SpaceMissionStudio") on `develop`'s head `aa49263`
  ([run 49961454150](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/49961454150))
  passed at its first attempt, at 03:36 UTC.
- The tag workflow ([run 49969580515](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/49969580515))
  ran from 03:40:37 to 03:41:36 UTC. It ran the release check on
  `aa49263` and passed. Nothing else was merged into `develop` before
  the tag.
- The tag workflow (github-actions) tagged `spacemissionstudio-v2.28.0`
  (annotated, not signed, D-13; tag object `2d6d863`,
  `2d6d863ed1bed39422cb3430a381048bd5796ad8`) on commit `aa49263`
  (`aa4926302d8534aac6b24de6f3f19c6eaa1f0cf3`) at 03:41:27 UTC on
  2026-12-17, the day of the CHANGELOG heading.
- The release workflow ([run 49969704698](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/49969704698))
  passed at the first attempt. The Windows tests took 28 to 30 minutes
  in three shards, and the Linux tests 29 and 31 minutes in two. It
  attached the 11 files and published the release at 04:17:27 UTC. It
  was never public without its files.
- After the publication, the 11 files were downloaded into an empty
  folder. Each size and SHA-256 equals GitHub's. `sha256sum -c` passed
  for `SHA256SUMS-linux` (4 files), `SHA256SUMS-windows` (2) and
  `SHA256SUMS-sources` (2).
- The release guard passed on `aa49263`.

### Release 2.27.0

Published 2026-12-16 (08:33 UTC), tagged 2026-12-16 (07:48 UTC).
2.27.0 is a minor
release: it adds features. It holds the work merged into `develop`
since the 2.26.0 tag, the pull requests #449 to #465, and the release
pull request:
- **Thermal** (thermal review, slices R1 to R4 and the Thermal area,
  #456, #457, #461, #465): Run › Thermal solves the thermal model as
  edited after the run (TH-01); the Thermal model node, Results ›
  Thermal and the palette commands (TH-02, TH-03, TH-11); the editor's
  computed columns and structured inputs (TH-06, TH-07).
- **Flight software and SIL** (FSW review, #454, #455, #462, #465): a
  rebuilt program no longer blocks SIL runs; failure reports, readable
  signal names and `sil --debug` (SW-01 to SW-03, SW-05, SW-07); the
  Software area on the navigation rail (SW-10).
- **The 3D model editor** (model editor review, #459, #460, #463).
  It has undo and redo, the form fixes, typed units in every number
  field, part picking and standard views (ME-01 to ME-05, ME-07, ME-08,
  ME-14).
- **A 3D model for every template spacecraft** (#453). The models set
  the mass properties, and the facets where drag or SRP is on. The owner
  chose this on 2026-12-15 (decisions MDL-1 to MDL-3).
- **Visual comfort** (#452, VC-01 to VC-14), with a Dim theme.
- **Records and releases** (#449, #450, #451, #458, #464). These are
  the release guard, the record of the 2.26.0 publication and the
  documentation for 2.26.0. Records are now one file per change, and the
  Visual Studio lookup explains itself.

The file formats do not change: the scenario file stays at schema
version 10, and no field is added. The golden files change with the
3D models: the attitude results of 20 templates, and in the others only
the explainer's badge of the model. Template 20's name changes
(`docs/changes.md`).

Basilisk is unchanged, and `packaging/constraints.txt` and
`packaging/constraints-dev.txt` are unchanged since 2.26.0. NEPTUNE
stays parked and is not in this release.

#### How 2.27.0 was tagged and published

- The release pull request #466 was merged at 05:41:29 UTC on
  2026-12-16 as `7fb5fe2`, with a merge commit. Its last head was
  `f007239`. There, "SpaceMissionStudio" (run 49722971223), "Canary
  Build" (run 49722971169), the licences, the install scripts and the
  Windows installer passed.
- Before the merge, the full suite passed in 6 shards in a cloud
  container: 8611 tests on the branch. A `.deb` built from the branch
  installed and ran template 01.
- CI ("SpaceMissionStudio") on `develop`'s head `7fb5fe2`
  ([run 49728498120](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/49728498120))
  passed at its third attempt, at 07:31 UTC. Each failed attempt
  stopped on one Windows test that passed on the same tree in the pull
  request.
- The first was `test_the_input_differences_are_a_window_of_their_own`:
  its stand-in run has no name, and a list of runs arrived during the
  test. The second was `test_a_read_that_runs_on_is_left_out_like_a_crash`:
  its child process stopped during its imports. Both are test races,
  and their fix follows the release.
- The tag workflow ([run 49746984030](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/49746984030))
  ran from 07:47:38 to 07:48:53 UTC. It ran the release check on
  `7fb5fe2` and passed. Nothing else was merged into `develop` before
  the tag.
- The tag workflow (github-actions) tagged `spacemissionstudio-v2.27.0`
  (annotated, not signed, D-13; tag object `0ab852f`,
  `0ab852ffa35afef27aff80a213d00373a0c7f43f`) on commit `7fb5fe2`
  (`7fb5fe25dcf706190743782826f283c40f54a144`) at 07:48:45 UTC on
  2026-12-16, the day of the CHANGELOG heading.
- The release workflow ([run 49747163107](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/49747163107))
  passed at the first attempt. The Windows tests took 28 to 34 minutes
  in three shards, and the Linux tests 23 and 40 minutes in two. It
  attached the 11 files and published the release at 08:33:50 UTC. It
  was never public without its files.
- After the publication, the 11 files were downloaded into an empty
  folder. Each size and SHA-256 equals GitHub's. `sha256sum -c` passed
  for `SHA256SUMS-linux` (4 files), `SHA256SUMS-windows` (2) and
  `SHA256SUMS-sources` (2).
- The release guard failed on `7fb5fe2` because the repository's
  issues are turned off (HTTP 410). It could not open its issue. This
  did not stop the tag or the release.

### Release 2.26.0

Published 2026-12-15 (11:27 UTC), tagged 2026-12-15 (10:39 UTC).
2.26.0 is a minor release: it adds features and moves the scenario file
to schema version 10 with a migration. It holds the work merged into
`develop` since the 2.24.0 tag, so also everything that 2.25.0 was
prepared with (its record follows). 2.25.0 was never tagged: the
December 2026 audit started the day it was prepared. The work since
2.25.0 is the pull requests #424, #427 to #429 and #431 to #447, and
the release pull request:
- **The December 2026 audit** (`docs/audit/2026-12/AUDIT.md`): 79 of 81
  findings fixed in full and 2 in part (CQ-04 and CQ-10). For each of
  the two, a test lets the rest only shrink. Fix threads F1 to F13 and the
  deferred items (#427 to #429, #431 to #447). The decisions are in
  `docs/DECISIONS.md`, and every changed result is in `docs/changes.md`.
- **The density timestamp** (SIM-06, decision SIM6-1), in the release
  pull request: the atmosphere density series is stamped with its
  state's time. The owner chose it on 2026-12-15.
- **Firmware in the loop, slice FIL-02** (#424): the C compiler setting.
  Nothing builds or runs firmware yet; it is not a finished feature.

The file formats change:
- the scenario file moves to schema version 10: a `scenario_id` written
  at the first save (HF-06). 2.26.0 opens every older file; 2.24.0 does
  not open a file of version 10.
- Exported series CSV files start with `#` comment lines (HF-15).
- The golden files of the 47 templates change by the owner's decisions
  (SIM-05, SIM-06, SIM-08, HF-09, CQ-12 and others, `docs/changes.md`).

Basilisk is unchanged, and `packaging/constraints.txt` and
`packaging/constraints-dev.txt` are unchanged since 2.24.0. The build
tools are pinned with hashes in `packaging/constraints-build*.txt`
(BLD-06). NEPTUNE stays parked and is not in this release.

#### How 2.26.0 was tagged and published

- The release pull request #448 was merged at 09:54:30 UTC on
  2026-12-15 as `29b6ae2`. On its last head (`72f1f6d`), the pull
  request's runs of "SpaceMissionStudio" (run 49500463467), "Canary
  Build" (run 49500463471), the licences and the install scripts
  passed. Before the merge, the full suite passed in 12 shards in a
  cloud container: 8026 tests on `develop` (`1cb3eaa`) and 8043 on the
  branch head. A `.deb` built from the branch installed and ran
  template 01.
- CI ("SpaceMissionStudio") on `develop`'s head `29b6ae2`
  ([run 49512714095](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/49512714095)) ran from
  09:54:33 to 10:33:07 UTC and passed at the first attempt. The
  licences, installer, install-script and merge workflows on `29b6ae2`
  passed too. Nothing else was merged into `develop` before the tag.
- The tag workflow ([run 49520667857](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/49520667857)) ran from
  10:38:23 to 10:39:17 UTC. It ran the release check on `29b6ae2` and
  passed.
- The tag workflow (github-actions) tagged `spacemissionstudio-v2.26.0`
  (annotated, not signed, D-13; tag object `336e2f4`,
  `336e2f4e99574b8e70c1929472f08cdb15ff0dac`) on commit `29b6ae2`
  (`29b6ae2db8e92229830783d4e37796f77bf4c100`) at 10:39:10 UTC on
  2026-12-15, the day of the CHANGELOG heading.
- The release workflow ([run 49520817362](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/49520817362))
  passed at the first attempt. The Windows tests took 16 to 23 minutes
  in three shards, and the Linux tests 26 and 43 minutes in two. It
  attached the 11 files and published the release at 11:27:05 UTC. It
  was never public without its files.
- After the publication, the 11 files were downloaded into an empty
  folder. Each size and SHA-256 equals GitHub's. `sha256sum -c` passed
  for `SHA256SUMS-linux` (4 files), `SHA256SUMS-windows` (2) and
  `SHA256SUMS-sources` (2).

### Release 2.25.0

Prepared 2026-12-11, never tagged or published: its work is released
in 2.26.0. It was to be tagged with the tag workflow after its release
pull request (#430) was merged. 2.25.0 is a minor
release: it adds features. With it, release R2, "See the pipeline", is
complete, and by decision CI-4 this is its one release. It holds the
work merged into `develop` since the 2.24.0 tag. This is the pull
requests #400 to #404, #408, #413, #414, #417 and #419 to #426 (#405,
#406 and #410 through #402; #409, #411, #412 and #415 through #419;
#423 through #413), without the draft #424, and the release pull
request's own records:
- **See the pipeline, R2 complete** (#400, #402, #404, #419, #422;
  TR-R2-05 to -09 and -12 to -22; TR-92 to TR-107). The build journal
  of the whole build; the `pipeline` command and `pipeline.json`; Run ›
  Pipeline with its table, graph, module inspector and build before a
  run; Explain's Simulation section; the field-usage map and the
  Inspector's Used by table; "Configured by" from the build journal;
  their documents.
- **The User Manual restructured** (#413, #423; DOC-50) and its
  **window redesigned** (#419; UI-57), with new screenshots (#425).
- **The PDF editions in the installers** (#419; PDF-29): 11 files.
- **CI and process** (#401, #403; CI-1 to CI-4, TEST-1).
- **Designs and records** (#408, #414, #417, #420, #421, #426).

The file format does not change:
- the scenario file stays at schema version 9. The 47 templates, their
  94 hashes and the 47 golden files are unchanged since the 2.24.0 tag.
- The space weather is not refreshed. 2.25.0 carries 2.23.0's file,
  with observations to 2026-12-07 (K-13).

Basilisk is unchanged, and the dependency versions do not change:
`packaging/constraints.txt` and `packaging/constraints-dev.txt` are
unchanged. Basilisk's "Pull Request" workflow is turned off (CI-2), so
the release pull request has no "Windows (MAX Python)" job (K-45).

Since 2.24.0, five files changed outside `SpaceMissionStudio/`: four
workflows (#401, #419) and the front-page `README.md`. The record of
the 2.24.0 publication (#408) set it to 2.24.0, and the record of this
publication sets it to 2.25.0 (section 4).

### Release 2.24.0

Published 2026-12-09 (11:34 UTC), tagged 2026-12-09 (08:45 UTC). 2.24.0
is a minor release: it adds features, for developers. It holds the work
merged into `develop` since the 2.23.0 tag. This is the pull requests
#392, #394, #395, #396, #397 and #398, and the release pull request's
own records (#399):
- **See the pipeline, the engine base of R2** (#396, #397, #398;
  TR-R2-01 to -04, -10 and -11; TR-86 to TR-91). The pipeline model
  with each module's class, rate, inputs, spacecraft and device; the
  build journal, off by default, with the hub, the integrator and the
  gravity bodies; the reader of a module's attributes and a message's
  payload, with the C types and units of the vendored headers. No page,
  command or file shows them yet.
- **Evidence of a crashed test worker on Windows CI** (#392, #395;
  K-44, K44-1 to K44-3). The per-process files work; the hosted runner
  writes no dump.
- **Process:** the merge method of a release pull request and
  pre-commit before a push (`CLAUDE.md`, #395).
- **The record of the 2.23.0 publication** (#394).

The file format does not change:
- `spacemissionstudio/schema/`, the 47 templates, their 94 hashes and
  the 47 golden files are unchanged since the 2.23.0 tag.
- The space weather is not refreshed. 2.24.0 carries 2.23.0's file,
  with observations to 2026-12-07 (K-13).

By the owner's decision of 2026-11-19, the release pull request may be
merged with CI's "Windows (MAX Python)" job red. This applies only to
the Basilisk framework test `LambertInputValidation` (K-45). Basilisk is
unchanged, and the dependency versions do not change:
`packaging/constraints.txt` and `packaging/constraints-dev.txt` are
unchanged.

Since 2.23.0, two files changed outside `SpaceMissionStudio/`:
`.github/workflows/spacemissionstudio.yml` (#392) and the front-page
`README.md`, which the record of the 2.23.0 publication (#394) set to
2.23.0. The record of this publication sets it to 2.24.0 (section 4).

#### How 2.24.0 was tagged and published

- The release pull request #399 was merged at 07:42:12 UTC on
  2026-12-09 as `12cc900`. On its last head (`6627a52`), CI
  ("SpaceMissionStudio", push, run 48241015900) passed: `changes`,
  `test` and `platforms (windows-latest)`. The pull request's own run
  of that workflow (run 48241021549) passed too.
- Basilisk's "Pull Request" workflow (run 48241021515) failed only in
  "Windows (MAX Python)", for the Basilisk framework test
  `LambertInputValidation` (K-45, 1 test of 842). The owner's decision
  allows this. Every other check passed. A comment on #399 gives this
  result.
- CI ("SpaceMissionStudio") on `develop`'s head `12cc900`
  ([run 48254240603](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/48254240603)), ran from
  07:42:14 to 08:44:01 UTC and passed at the first attempt. The
  licences, installer and merge workflows on `12cc900` passed too.
  Nothing else was merged into `develop` before the tag.
- The tag workflow ([run 48263804215](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/48263804215)) ran from
  08:44:51 to 08:45:48 UTC. It ran the release check on `12cc900` and
  passed.
- The tag workflow (github-actions) tagged `spacemissionstudio-v2.24.0`
  (annotated, not signed, D-13; tag object `68571e3`,
  `68571e3b9fd9acb6e2726b2c156cdb633709cbd8`) on commit `12cc900`
  (`12cc9007aaf81ac4bca3b1eebc01f86261b54f94`) at 08:45:40 UTC on
  2026-12-09, the day of the CHANGELOG heading.
- The release workflow ([run 48263954058](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/48263954058))
  needed two attempts:
  - Attempt 1 (08:45:44 to 10:15:31 UTC) failed. Its job "tests /
    platforms (windows-latest)" (08:46:31 to 10:15:30) failed one test
    of 7261:
    `tests/gui/test_budgets_pointing.py::test_the_errors_measured_from_the_last_run_stand_beside_the_budget`.
    The page's update after a run took 52.5 ms, against the test's
    limit of 50 ms on the GUI thread (design rule 6). 7203 tests
    passed, and 57 were skipped. The other jobs that ran passed. The
    attach job was skipped, so nothing was published.
  - The same commit passed its Windows tests in CI run 48254240603. So
    the failed jobs were run again, once. 2.16.0 had the same case: a
    timing test of the same page took 52.5 ms against 50 ms on CI, and
    the one re-run passed. 2.14.2 also needed a second attempt of the
    release workflow, for a timing test of the 3D View.
  - Attempt 2 (10:16:41 to 11:34:11 UTC) passed. The Windows tests
    took 65 minutes 11 seconds (10:16:48 to 11:21:59), under their
    limit of 150 minutes (#390). 7204 tests passed, and 57 were
    skipped.
- The run built, installed, checked and attached the 33 files. Then it
  published the GitHub release "SpaceMissionStudio 2.24.0" at 11:34:08
  UTC, not as a draft and not as a pre-release
  (<https://github.com/0h3xn4/basilisk_space-mission-studio/releases/tag/spacemissionstudio-v2.24.0>). The release was never
  public without its files. Its notes are the CHANGELOG's 2.24.0
  section, with the PDFs in the downloads table.
- GitHub's SHA-256 digests:

  | File | Size (bytes) | SHA-256 |
  |---|---|---|
  | `.deb` `spacemissionstudio_2.24.0_amd64.deb` | 441 676 760 | `81a7a1eb...a25b` |
  | setup program `spacemissionstudio-2.24.0-setup.exe` | 387 667 540 | `1e5ad72a...5a1f` |
  | wheel `spacemissionstudio-2.24.0-py3-none-any.whl` | 9 491 956 | `ab9c14a9...c4fe` |
  | sdist `spacemissionstudio-2.24.0.tar.gz` | 9 886 861 | `fe85c69d...ed70` |
  | the `.deb`'s bill of materials `spacemissionstudio_2.24.0_amd64.cdx.json` | 35 359 | `aa599527...40b8` |
  | the setup program's `spacemissionstudio-2.24.0-setup.cdx.json` | 36 459 | `50e2e093...16b0` |
  | `SHA256SUMS-linux` | 2 145 | `31eb7b1f...bc3a` |
  | `SHA256SUMS-windows` | 209 | `ec4c3be6...7574` |
  | the LGPL sources, the same as 2.23.0's: `qt-everywhere-src-6.11.2.tar.xz` | 1 019 661 552 | `6dcfbca2...6f33` |
  | `pyside-setup-everywhere-src-6.11.2.tar.xz` | 18 053 248 | `cba47efb...fdf8` |
  | `SHA256SUMS-sources` | 206 | `1301daba...e6f6` |
  | PDF edition `SMS-CSD.pdf` | 237 135 | `bafc7fa2...eab6` |
  | PDF edition `SMS-DEV.pdf` | 5 105 703 | `b38e6d0b...5385` |
  | PDF edition `SMS-HOWTO.pdf` | 4 067 322 | `19e94961...ad8f` |
  | PDF edition `SMS-ICD.pdf` | 1 957 213 | `ecafa31d...3816` |
  | PDF edition `SMS-IOF.pdf` | 173 736 | `9128e876...6f90` |
  | PDF edition `SMS-MMR.pdf` | 3 083 185 | `700b7c3d...f7ed` |
  | PDF edition `SMS-REF.pdf` | 1 762 027 | `5e67e60f...d0d9` |
  | PDF edition `SMS-SDD.pdf` | 1 832 611 | `420ce33f...0117` |
  | PDF edition `SMS-SDP.pdf` | 247 304 | `d71a2e91...8d41` |
  | PDF edition `SMS-SMP.pdf` | 210 341 | `5ca0c81c...632a` |
  | PDF edition `SMS-SPAMR.pdf` | 155 143 | `f6a2d22a...4469` |
  | PDF edition `SMS-SPAP.pdf` | 197 277 | `0b2094da...b14a` |
  | PDF edition `SMS-SRF.pdf` | 252 540 | `e2923f4a...74f4` |
  | PDF edition `SMS-SRS.pdf` | 444 759 | `381d47c8...5260` |
  | PDF edition `SMS-SRelD.pdf` | 1 892 861 | `3ae083b6...c3d2` |
  | PDF edition `SMS-SUITP.pdf` | 8 147 592 | `b654c2c8...4963` |
  | PDF edition `SMS-SUM.pdf` | 325 129 | `f7262c3a...7c56` |
  | PDF edition `SMS-SVR.pdf` | 212 584 | `e1b0efa2...2969` |
  | PDF edition `SMS-SVS.pdf` | 319 225 | `506f4e7a...f55b` |
  | PDF edition `SMS-SValP.pdf` | 193 561 | `dc5fe793...1f43` |
  | PDF edition `SMS-SVerP.pdf` | 183 435 | `24bc0d81...4ca9` |
  | PDF edition `SMS-UM.pdf` | 3 088 434 | `61ce1b10...de91` |

- All 33 files were downloaded from the release into an empty folder.
  Each size equals the size that GitHub gives, and each SHA-256 equals
  GitHub's digest. `sha256sum -c` passed for `SHA256SUMS-linux` (26
  files, the 22 PDFs among them), `SHA256SUMS-windows` (2) and
  `SHA256SUMS-sources` (2). The release notes do not name the 3D vendor.
- The 22 PDFs of the release are byte for byte the files of `docs/pdf/`
  at the tag, and each cover shows 2.24.0.
- The record of the publication also sets the front-page `README.md`'s
  version badge and Version line to 2.24.0. The owner allows this
  change outside `SpaceMissionStudio/`.

### Release 2.23.0

Published 2026-12-08 (23:08 UTC), tagged 2026-12-08 (21:33 UTC). 2.23.0
is a minor release: it adds features. It holds the work merged into
`develop` since the 2.22.0 tag. This is the pull requests #387, #389 (with #388 and
#381), #390 and #391, and the release pull request's own records:
- **Trace every number, R1b, the rest** (#387, #388, #381; TR-R1b-04
  to -13 and -17). The traces of the Budgets area's pages, the thermal
  summary, the design checks, the model analyses and re-entry. Also
  those of the plan's resources, the Monte Carlo statistics and the
  overview's tiles, and the deep trace on the ADCS template.
- **A crash of the Exports page fixed** (#389; K-44).
- **The status bar's room for a message** (UI-09).
- **The space weather refreshed** (K-13).
- **CI and process:** the Windows suite's time limit (#390) and the
  rules of autonomous sessions (#391).
- **The record of the 2.22.0 publication** (in the release pull
  request #393).

The file format does not change:
- `spacemissionstudio/schema/`, the 47 templates, their 94 hashes and
  the 47 golden files are unchanged since the 2.22.0 tag.
- The golden outputs pass unchanged with the new space weather.

By the owner's decision of 2026-11-19, the release pull request may be
merged with CI's "Windows (MAX Python)" job red. This applies only to
the Basilisk framework test `LambertInputValidation` (K-45). Basilisk is
unchanged, and the dependency versions do not change:
`packaging/constraints.txt` and `packaging/constraints-dev.txt` are
unchanged.

Since 2.22.0, three files changed outside `SpaceMissionStudio/`:
`.github/workflows/spacemissionstudio.yml` (#390), `.claude/settings.json`
(#391) and the front-page `README.md`, which the record of the 2.22.0
publication sets to 2.22.0. The record of this publication sets it to
2.23.0 (section 4).

#### How 2.23.0 was tagged and published

- The release pull request #393 was merged at 20:27:48 UTC on
  2026-12-08 as `995e703`. On its last head (`a8ea4bd`), CI
  ("SpaceMissionStudio", push, run 48135973634) passed: `changes`,
  `test` and `platforms (windows-latest)`.
- The pull request's own run of that workflow (run 48135984880) failed
  in `platforms (windows-latest)`: 7167 tests passed, and one test
  worker stopped with an access violation. This occurred in the
  teardown of `restored_theme` after
  `tests/gui/test_theme.py::test_the_style_sheet_parses_without_qt_warnings`
  (K-44). The pull request does not change the theme or that test.
  The push run of the same commit passed it.
- Basilisk's "Pull Request" workflow (run 48135984929) failed only in
  "Windows (MAX Python)", for the Basilisk framework test
  `LambertInputValidation` (K-45). The owner's decision allows this.
  Every other check passed. A comment on #393 gives these results.
- The merge of #393 waited for no new run, so that the tag could have
  the date of the CHANGELOG heading. The tag workflow tags only a commit
  on which CI passed.
- CI ("SpaceMissionStudio") on `develop`'s head `995e703`
  ([run 48154045682](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/48154045682)), ran from
  20:27:51 to 21:32:22 UTC and passed at the first attempt. The
  licences, installer and merge workflows on `995e703` passed too.
  Nothing else was merged into `develop` before the tag.
- The tag workflow ([run 48166431369](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/48166431369)) ran from
  21:32:55 to 21:33:46 UTC. It ran the release check on `995e703` and
  passed.
- The tag workflow (github-actions) tagged `spacemissionstudio-v2.23.0`
  (annotated, not signed, D-13; tag object `10bdf87`,
  `10bdf876737324de2c8d8982c1c3d15c878cd5d2`) on commit `995e703`
  (`995e70395d3945aaf4ceabf33611a583eb7a5627`) at 21:33:40 UTC on
  2026-12-08, the day of the CHANGELOG heading.
- The release workflow ([run 48166589313](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/48166589313))
  ran from 21:33:44 to 23:08:16 UTC and passed at the first attempt.
  Every job passed. The Windows tests took 92 minutes 11 seconds
  (21:34:33 to 23:06:44), under their limit of 150 minutes (#390).
- The run built, installed, checked and attached the 33 files. Then it
  published the GitHub release "SpaceMissionStudio 2.23.0" at 23:08:13
  UTC, not as a draft and not as a pre-release
  (<https://github.com/0h3xn4/basilisk_space-mission-studio/releases/tag/spacemissionstudio-v2.23.0>). The release was never
  public without its files. Its notes are the CHANGELOG's 2.23.0
  section, with the PDFs in the downloads table.
- GitHub's SHA-256 digests:

  | File | Size (bytes) | SHA-256 |
  |---|---|---|
  | `.deb` `spacemissionstudio_2.23.0_amd64.deb` | 441 599 504 | `03462a52...36c6` |
  | setup program `spacemissionstudio-2.23.0-setup.exe` | 387 649 942 | `01fd68c7...888a` |
  | wheel `spacemissionstudio-2.23.0-py3-none-any.whl` | 9 479 088 | `87878f10...67f1` |
  | sdist `spacemissionstudio-2.23.0.tar.gz` | 9 861 644 | `315b41c9...529c` |
  | the `.deb`'s bill of materials `spacemissionstudio_2.23.0_amd64.cdx.json` | 35 359 | `56753b2e...c703` |
  | the setup program's `spacemissionstudio-2.23.0-setup.cdx.json` | 36 459 | `124c45b9...9d20` |
  | `SHA256SUMS-linux` | 2 145 | `552ade66...3987` |
  | `SHA256SUMS-windows` | 209 | `b79af403...51fb` |
  | the LGPL sources, the same as 2.22.0's: `qt-everywhere-src-6.11.2.tar.xz` | 1 019 661 552 | `6dcfbca2...6f33` |
  | `pyside-setup-everywhere-src-6.11.2.tar.xz` | 18 053 248 | `cba47efb...fdf8` |
  | `SHA256SUMS-sources` | 206 | `1301daba...e6f6` |
  | PDF edition `SMS-CSD.pdf` | 236 565 | `0d122c63...e9ee` |
  | PDF edition `SMS-DEV.pdf` | 5 097 792 | `64067e14...b2fd` |
  | PDF edition `SMS-HOWTO.pdf` | 4 066 304 | `b240e328...5f76` |
  | PDF edition `SMS-ICD.pdf` | 1 954 944 | `e6c56b86...1583` |
  | PDF edition `SMS-IOF.pdf` | 173 630 | `2f7594dc...3038` |
  | PDF edition `SMS-MMR.pdf` | 3 082 310 | `3e527cb3...3561` |
  | PDF edition `SMS-REF.pdf` | 1 761 535 | `86ec3161...4caa` |
  | PDF edition `SMS-SDD.pdf` | 1 824 484 | `f6aed459...713a` |
  | PDF edition `SMS-SDP.pdf` | 246 232 | `b41dfa2d...9333` |
  | PDF edition `SMS-SMP.pdf` | 210 322 | `c443914f...cc0d` |
  | PDF edition `SMS-SPAMR.pdf` | 155 122 | `55ba6983...cb75` |
  | PDF edition `SMS-SPAP.pdf` | 197 255 | `6cbe2a0c...a7ca` |
  | PDF edition `SMS-SRF.pdf` | 252 527 | `57a9383e...465a` |
  | PDF edition `SMS-SRS.pdf` | 444 727 | `a430dd4b...699a` |
  | PDF edition `SMS-SRelD.pdf` | 1 806 915 | `8b4652e7...a546` |
  | PDF edition `SMS-SUITP.pdf` | 8 062 889 | `38721bd3...7f79` |
  | PDF edition `SMS-SUM.pdf` | 325 097 | `a92f2b57...73f6` |
  | PDF edition `SMS-SVR.pdf` | 212 569 | `4410cf06...efb5` |
  | PDF edition `SMS-SVS.pdf` | 319 217 | `7dfbe1ba...8ebb` |
  | PDF edition `SMS-SValP.pdf` | 193 540 | `8985b616...8486` |
  | PDF edition `SMS-SVerP.pdf` | 183 402 | `dac6beb5...c4fb` |
  | PDF edition `SMS-UM.pdf` | 3 087 566 | `473f7ec3...af6a` |

- All 33 files were downloaded from the release into an empty folder.
  Each size equals the size that GitHub gives, and each SHA-256 equals
  GitHub's digest. `sha256sum -c` passed for `SHA256SUMS-linux` (26
  files, the 22 PDFs among them), `SHA256SUMS-windows` (2) and
  `SHA256SUMS-sources` (2). The release notes do not name the 3D vendor.
- The 22 PDFs of the release are byte for byte the files of `docs/pdf/`
  at the tag, and each cover shows 2.23.0.
- The record of the publication also sets the front-page `README.md`'s
  version badge and Version line to 2.23.0. The owner allows this
  change outside `SpaceMissionStudio/`.

### Release 2.22.0

Published 2026-12-08 (17:15 UTC), tagged 2026-12-08 (10:13 UTC). 2.22.0
is a minor release: it adds features and a scenario schema step. It holds the work
merged into `develop` since the 2.21.0 tag. This is the pull requests
#382 (with #380), #384 (with #374, #378 and #379) and #385:
- **The deep trace** (#380, #382; TR-R1b-14 to -16, TR-60 to TR-62).
  The run again up to a sample shows each input message, field by
  field. The Trace panel has **Trace inputs at this time**.
- **Monte Carlo phase C** (#374; MC-C1a to MC-C5b, MC-42 to MC-52).
  - The errors of burns, thrusters and reaction wheels, the propellant
    load and the centre of mass.
  - Custom outcomes, `--add-cases` with the convergence, percentile
    envelopes and Latin hypercube sampling.
- **Trace every number, R1a, the rest** (#378, which holds the closed
  #376 and #377; TR-R1a-18 to -28 and -19b, TR-32 to TR-43): field
  paths, the Inspector's field and source sheets, `trace.json`, the
  calculation report, the ways in and the documents.
- **Trace every number, R1b, the budgets** (#379; TR-R1b-01 to -03,
  TR-50 to TR-52): the traces of the mass, power and pointing budgets.
- **Run › Thermal on Windows** (#384): the page's width at once, plots
  at their own height, headings in three lines.
- **Records:** the 2.21.0 publication (#385, issue 68 of this
  document).

The scenario file moves to schema version 9 (MC-43):
- `git diff spacemissionstudio-v2.21.0` (the tag, on `4f8a493`) shows
  the step from 8 to 9 in `spacemissionstudio/schema/`, which only sets
  the version, and the new fields.
- In `tests/data/scenario_hashes.json` the 94 hashes of the 47
  templates are recorded again.
- The 47 templates changed only on their `schema_version` line. The 47
  golden files are byte-identical.
- 2.21.0's code refuses all 47 templates as 2.22.0 saves them, by their
  version, and 2.22.0 opens all 47 as 2.21.0 saves them (K-56).

The bundled CelesTrak space weather is not refreshed: CelesTrak reset
all three connections on 2026-12-08, so 2.22.0 carries 2.21.0's file,
with observations to 2026-12-06 (K-13). By the owner's decision of
2026-11-19, the release pull request may be merged with CI's "Windows
(MAX Python)" job red. This applies only to the Basilisk framework test
`LambertInputValidation` (K-45). Basilisk is unchanged, and the
dependency versions do not change: `packaging/constraints.txt` and
`packaging/constraints-dev.txt` are unchanged.

The release pull request changes no file outside `SpaceMissionStudio/`.
Since 2.21.0, only the front-page `README.md` changed outside it: the
record of the 2.21.0 publication set it to 2.21.0. The record of this
publication sets it to 2.22.0 (section 4).

#### How 2.22.0 was tagged and published

- The release pull request #386 was merged at 08:34:37 UTC on
  2026-12-08 as `c7b5111`. On its last head (`31d996d`), CI
  ("SpaceMissionStudio") passed: `changes`, `test` and `platforms
  (windows-latest)`. Basilisk's "Pull Request" workflow (run
  48007386114) failed only in "Windows (MAX Python)", for the Basilisk
  framework test `LambertInputValidation` (K-45). The owner's decision
  allows this. Every other check passed.
- CI ("SpaceMissionStudio") on `develop`'s head `c7b5111`, the merge of
  #386 ([run 48020903223](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/48020903223)), ran from
  08:34:40 to 10:03:02 UTC and passed at the first attempt. The
  licences, installer and merge workflows on `c7b5111` passed too.
- The tag workflow ([run 48037309008](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/48037309008)) ran from
  10:12:35 to 10:13:36 UTC. It ran the release check on `c7b5111` and
  passed.
- The tag workflow (github-actions) tagged `spacemissionstudio-v2.22.0`
  (annotated, not signed, D-13; tag object `c9e4c53`,
  `c9e4c53ff1f5894db7e544440d7d9e1cfad76af6`) on commit `c7b5111`
  (`c7b511137a9949c2811a2988dd43e60e9d782d1d`) at 10:13:29 UTC on
  2026-12-08, the day of the CHANGELOG heading.
- The first release workflow run ([run 48037477048](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/48037477048))
  ran from 10:13:33 to 11:44:36 UTC. The Linux and Windows builds and
  the Linux tests passed. The Windows tests reached their limit of 90
  minutes, and GitHub cancelled the job at 11:44:35 UTC. No test had
  failed: the suite of about 7,100 tests had outgrown the limit. Thus
  the run attached no file and published nothing.
- #390 raised the Windows tests' limit to 150 minutes. It was merged at
  15:39:28 UTC as `8307f47`. It changes only the workflow and
  `HISTORY.md`, not the code of the tag.
- The release workflow was started again at 15:39 UTC
  ([run 48096261280](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/48096261280)), with
  `inputs[tag]=spacemissionstudio-v2.22.0`. It used the workflow files
  of `develop` (`8307f47`) and built the tag's commit `c7b5111`. It ran
  from 15:39:35 to 17:15:56 UTC and passed. Every job passed. The
  Windows tests took 89 minutes 46 seconds (15:40:36 to 17:10:22), 14
  seconds under the old limit.
- The run built, installed, checked and attached the 33 files. Then it
  published the GitHub release "SpaceMissionStudio 2.22.0" at 17:15:52
  UTC, not as a draft and not as a pre-release
  (<https://github.com/0h3xn4/basilisk_space-mission-studio/releases/tag/spacemissionstudio-v2.22.0>). The release was never
  public without its files. Its notes are the CHANGELOG's 2.22.0
  section, with the PDFs in the downloads table.
- GitHub's SHA-256 digests:

  | File | Size (bytes) | SHA-256 |
  |---|---|---|
  | `.deb` `spacemissionstudio_2.22.0_amd64.deb` | 441 532 016 | `6d9197a1...e2c1` |
  | setup program `spacemissionstudio-2.22.0-setup.exe` | 387 570 601 | `1af18a49...43c5` |
  | wheel `spacemissionstudio-2.22.0-py3-none-any.whl` | 9 436 749 | `2e42c499...e99b` |
  | sdist `spacemissionstudio-2.22.0.tar.gz` | 9 806 985 | `e2f41039...8eb9` |
  | the `.deb`'s bill of materials `spacemissionstudio_2.22.0_amd64.cdx.json` | 35 359 | `701f3f0c...52f3` |
  | the setup program's `spacemissionstudio-2.22.0-setup.cdx.json` | 36 459 | `7141cdde...76cc` |
  | `SHA256SUMS-linux` | 2 145 | `da90db57...2f9e` |
  | `SHA256SUMS-windows` | 209 | `306d3ea5...7848` |
  | the LGPL sources, the same as 2.21.0's: `qt-everywhere-src-6.11.2.tar.xz` | 1 019 661 552 | `6dcfbca2...6f33` |
  | `pyside-setup-everywhere-src-6.11.2.tar.xz` | 18 053 248 | `cba47efb...fdf8` |
  | `SHA256SUMS-sources` | 206 | `1301daba...e6f6` |
  | PDF edition `SMS-CSD.pdf` | 236 081 | `34326968...4dfa` |
  | PDF edition `SMS-DEV.pdf` | 5 089 596 | `150f8647...b1da` |
  | PDF edition `SMS-HOWTO.pdf` | 3 985 451 | `ab9a4371...842f` |
  | PDF edition `SMS-ICD.pdf` | 1 953 070 | `6ee30fb8...434e` |
  | PDF edition `SMS-IOF.pdf` | 173 576 | `16421918...c50e` |
  | PDF edition `SMS-MMR.pdf` | 2 942 362 | `455fca18...4a03` |
  | PDF edition `SMS-REF.pdf` | 1 760 663 | `c1f70e47...53c2` |
  | PDF edition `SMS-SDD.pdf` | 1 817 100 | `521621b7...8dec` |
  | PDF edition `SMS-SDP.pdf` | 245 367 | `0cc048ac...e558` |
  | PDF edition `SMS-SMP.pdf` | 210 317 | `ac6b565d...6680` |
  | PDF edition `SMS-SPAMR.pdf` | 155 136 | `40c3c161...852f` |
  | PDF edition `SMS-SPAP.pdf` | 197 266 | `1344ecfb...01e5` |
  | PDF edition `SMS-SRF.pdf` | 252 521 | `d583226d...1d8f` |
  | PDF edition `SMS-SRS.pdf` | 444 710 | `2e566b38...2dff` |
  | PDF edition `SMS-SRelD.pdf` | 1 734 322 | `122528e6...c152` |
  | PDF edition `SMS-SUITP.pdf` | 8 001 651 | `d00fbccc...ce50` |
  | PDF edition `SMS-SUM.pdf` | 325 075 | `e5636167...ee49` |
  | PDF edition `SMS-SVR.pdf` | 212 572 | `978271fd...3cb8` |
  | PDF edition `SMS-SVS.pdf` | 319 179 | `708b3702...bbc8` |
  | PDF edition `SMS-SValP.pdf` | 193 534 | `874154b1...be3d` |
  | PDF edition `SMS-SVerP.pdf` | 183 417 | `f333719c...21c2` |
  | PDF edition `SMS-UM.pdf` | 3 085 743 | `2bdb1c2b...8d7e` |

- All 33 files were downloaded from the release into an empty folder.
  Each size equals the size that GitHub gives, and each SHA-256 equals
  GitHub's digest. `sha256sum -c` passed for `SHA256SUMS-linux` (26
  files, the 22 PDFs among them), `SHA256SUMS-windows` (2) and
  `SHA256SUMS-sources` (2). The release notes do not name the 3D vendor.
- The 22 PDFs of the release are byte for byte the files of `docs/pdf/`
  at the tag, and each cover shows 2.22.0.
- #389 was merged into `develop` at 17:14:09 UTC as `891bc00`, after
  the tag and before the publication. It is not in 2.22.0; it is in
  2.23.0.
- The record of the publication also sets the front-page `README.md`'s
  version badge and Version line to 2.22.0. The owner allows this
  change outside `SpaceMissionStudio/`. This record is in the 2.23.0
  release pull request.

### Release 2.21.0

Published 2026-12-08 (01:42 UTC), tagged 2026-12-08 (00:37 UTC). 2.21.0
is a minor release: it adds features. It holds the work merged into
`develop` since the 2.20.0 tag. This is the pull requests #369 to #373
and #375, and the backlog run's commits on `develop` (REL-PDF-01,
REL-PDF-02, PROJ-01 to PROJ-03):
- **Trace every number, the Trace panel and the action** (#370, #371;
  TR-R1a-11 to -17, TR-24 to TR-31).
  - The Calculation panel as a sheet, the model page in Help, **Go to**
    for each source and **Export...** (#370).
  - "How was this computed?" on the Overview, the Propellant budget,
    End of Life, the Dashboard and the Timeline, **Why this value?** and
    the lineage on the plots, and a test that keeps every number
    explained (#371).
- **The project file** (PROJ-01 to PROJ-04, PROJ-1 to PROJ-17).
  - The export and import engines and the command `project`, on
    `develop` (`1a87f4e`, `626dbc5`, `06c989a`).
  - File › Export Project... and File › Import Project... (#375).
- **The pointing budget, scope C** (#373; PEB-C1 to PEB-C3, PE-27 to
  PE-37): the absolute, mean and relative errors measured from a run,
  in Budgets › Pointing and with `budgets --pointing --run N`.
- **NASA MSFC's December 2026 prediction** (#372; SW-01, SW-1 to SW-5;
  K-55). 27 golden files and the descriptions of templates 37 and 45
  change, by the owner's decision (`docs/changes.md`).
- **The PDF editions with each release** (REL-PDF-01, REL-PDF-02 on
  `develop`, `87e844a` and `eb3e70e`; PDF-24 to PDF-28). This is the
  first release that attaches them.
- **Records:** the 2.20.0 publication (#369, issue 66 of this
  document). The backlog run's release rule (`CLAUDE.md`, decision
  REL-1).

No scenario schema step:
- `git diff spacemissionstudio-v2.20.0` (the tag, on `4917acb`) shows
  `spacemissionstudio/schema/` unchanged.
- In `tests/data/scenario_hashes.json` only the two hashes of templates
  37 and 45 changed, and the 90 others are unchanged.
- Templates 37 and 45 changed in one line each (their descriptions). The
  45 other templates are byte-identical. 27 golden files changed with
  the December 2026 prediction, and the 20 others are byte-identical.
- 2.20.0's code opens all 47 templates as 2.21.0 saves them.

The bundled CelesTrak space weather is refreshed: CelesTrak's file of
2026-12-07, with observations to 2026-12-06 (K-13). By the owner's
decision of 2026-11-19, the release pull request may be merged with
CI's "Windows (MAX Python)" job red. This applies only to the Basilisk
framework test `LambertInputValidation` (K-45). Basilisk is unchanged,
and the dependency versions do not change: `packaging/constraints.txt`
and `packaging/constraints-dev.txt` are unchanged.

The release pull request changed no file outside `SpaceMissionStudio/`.
Since 2.20.0, `.github/workflows/spacemissionstudio-release.yml`
changed for REL-PDF-01, and the record of the 2.20.0 publication set
the front-page `README.md` to 2.20.0. The record of this publication
sets it to 2.21.0 (section 4).

#### How 2.21.0 was tagged and published

- The release pull request #383 was merged at 21:47:16 UTC on
  2026-12-07 as `4f8a493`. On its first head (`d9a6c10`), CI did not
  start: the workflows were queued, and the "SpaceMissionStudio
  licences" run ended in a startup failure. Two more commits fixed two
  local PDF test failures and rebuilt the PDFs (section 5.1).
- On its last head (`6a47614`), CI ("SpaceMissionStudio", run
  47902722134) passed: `changes`, `test` and `platforms
  (windows-latest)`. The runs of "SpaceMissionStudio licences" and
  "Canary Build" ended in a startup failure with no job; GitHub does not
  run such a run again. Basilisk's "Pull Request" workflow (run
  47900797961) stayed queued with no job, and GitHub did not let it be
  cancelled. Thus no "Windows (MAX Python)" check ran (K-45). Every
  check on the head was green.
- CI ("SpaceMissionStudio") on `develop`'s head `4f8a493`, the merge of
  #383 ([run 47926820479](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/47926820479)), ran from
  21:47:20 to 22:35:00 UTC and passed at the first attempt. The
  licences, installer and merge workflows on `4f8a493` passed too.
- The CHANGELOG heading is dated 2026-12-08, so the tag workflow was
  started after midnight UTC. `develop`'s head was still `4f8a493` when
  it was started at 00:36:03 UTC on 2026-12-08. The tag workflow
  ([run 47955190402](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/47955190402)) ran from 00:36:04 to
  00:37:23 UTC. It ran the release check on `4f8a493` and passed.
- The tag workflow (github-actions) tagged `spacemissionstudio-v2.21.0`
  (annotated, not signed, D-13; tag object `1538ffc`,
  `1538ffca5d2349b063adc494808927e66f295825`) on commit `4f8a493`
  (`4f8a4938fcf79d92d1f7882bfa0bc912a69397c7`) at 00:37:14 UTC on
  2026-12-08, the day of the CHANGELOG heading.
- The release workflow ([run 47955381270](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/47955381270))
  ran from 00:37:19 to 01:42:53 UTC on 2026-12-08 and passed at the
  first attempt. Every job passed, the Windows tests too. It built,
  installed, checked and attached the 33 files, the 22 PDF editions
  among them for the first time. Then it published the GitHub release
  "SpaceMissionStudio 2.21.0" at 01:42:49 UTC, not as a draft and not as
  a pre-release
  (<https://github.com/0h3xn4/basilisk_space-mission-studio/releases/tag/spacemissionstudio-v2.21.0>). The release was never
  public without its files. Its notes are the CHANGELOG's 2.21.0
  section, with the PDFs in the downloads table.
- GitHub's SHA-256 digests:

  | File | Size (bytes) | SHA-256 |
  |---|---|---|
  | `.deb` `spacemissionstudio_2.21.0_amd64.deb` | 441 538 388 | `8adbff5d...60f9` |
  | setup program `spacemissionstudio-2.21.0-setup.exe` | 387 384 734 | `c0fca6d4...edbd` |
  | wheel `spacemissionstudio-2.21.0-py3-none-any.whl` | 9 360 966 | `efed68f3...3ba8` |
  | sdist `spacemissionstudio-2.21.0.tar.gz` | 9 712 631 | `e12ad245...6749` |
  | the `.deb`'s bill of materials `spacemissionstudio_2.21.0_amd64.cdx.json` | 35 359 | `30b54f04...0e90` |
  | the setup program's `spacemissionstudio-2.21.0-setup.cdx.json` | 36 459 | `82994267...fb7b` |
  | `SHA256SUMS-linux` | 2 145 | `b301cc42...4e06` |
  | `SHA256SUMS-windows` | 209 | `3a65a252...ab47` |
  | the LGPL sources, the same as 2.20.0's: `qt-everywhere-src-6.11.2.tar.xz` | 1 019 661 552 | `6dcfbca2...6f33` |
  | `pyside-setup-everywhere-src-6.11.2.tar.xz` | 18 053 248 | `cba47efb...fdf8` |
  | `SHA256SUMS-sources` | 206 | `1301daba...e6f6` |
  | PDF edition `SMS-CSD.pdf` | 234 477 | `34d4cf80...3128` |
  | PDF edition `SMS-DEV.pdf` | 4 887 474 | `c7799f49...f2d5` |
  | PDF edition `SMS-HOWTO.pdf` | 3 891 732 | `de33ad40...529c` |
  | PDF edition `SMS-ICD.pdf` | 1 879 522 | `410221f2...9f8f` |
  | PDF edition `SMS-IOF.pdf` | 173 576 | `856598f8...8e52` |
  | PDF edition `SMS-MMR.pdf` | 2 875 644 | `1015bf70...0d79` |
  | PDF edition `SMS-REF.pdf` | 1 743 847 | `65cd94a2...429a` |
  | PDF edition `SMS-SDD.pdf` | 1 781 667 | `9e07f94b...f0f1` |
  | PDF edition `SMS-SDP.pdf` | 244 227 | `16298559...a2c4` |
  | PDF edition `SMS-SMP.pdf` | 210 316 | `5d76333f...0447` |
  | PDF edition `SMS-SPAMR.pdf` | 155 124 | `fb263176...2665` |
  | PDF edition `SMS-SPAP.pdf` | 197 262 | `ef565bfe...e7f6` |
  | PDF edition `SMS-SRF.pdf` | 252 524 | `e1e1d0b2...66e6` |
  | PDF edition `SMS-SRS.pdf` | 444 711 | `fb4edea1...b2e1` |
  | PDF edition `SMS-SRelD.pdf` | 1 625 020 | `2c32a7aa...c5c2` |
  | PDF edition `SMS-SUITP.pdf` | 7 785 552 | `7345df2e...d4dd` |
  | PDF edition `SMS-SUM.pdf` | 325 079 | `4d8193de...3abd` |
  | PDF edition `SMS-SVR.pdf` | 212 570 | `efc7dbd2...1f1e` |
  | PDF edition `SMS-SVS.pdf` | 319 188 | `dc121990...9c0a` |
  | PDF edition `SMS-SValP.pdf` | 193 534 | `4a6dfdd7...f067` |
  | PDF edition `SMS-SVerP.pdf` | 183 413 | `b2494c4b...8cd3` |
  | PDF edition `SMS-UM.pdf` | 3 038 310 | `51f9b274...e38e` |

- All 33 files were downloaded from the release into an empty folder.
  Each size equals the size that GitHub gives, and each SHA-256 equals
  GitHub's digest. `sha256sum -c` passed for `SHA256SUMS-linux` (26
  files, the 22 PDFs among them), `SHA256SUMS-windows` (2) and
  `SHA256SUMS-sources` (2). The release notes do not name the 3D vendor.
- The 22 PDFs of the release are byte for byte the files of `docs/pdf/`
  at the tag, and each cover shows 2.21.0. GitHub has a build provenance
  for them (REL-PDF-01 and REL-PDF-02 are done).
- #382 was merged into `develop` at 00:38:52 UTC, after the tag and
  before the publication. It is not in 2.21.0; its CHANGELOG entries
  stay under "Unreleased".
- The record of the publication also sets the front-page `README.md`'s
  version badge and Version line to 2.21.0. The owner allows this
  change outside `SpaceMissionStudio/`.

### Release 2.20.0

Published 2026-12-07 (00:51 UTC), tagged 2026-12-07 (00:01 UTC). 2.20.0
is a minor release: it adds features. It holds the pull requests merged
into
`develop` since the 2.19.0 tag, #357 to #362 and #364 to #367:
- **Trace every number, the first slices** (#357 to #361, TR-1 to
  TR-23).
  - The design of transparency, part 2, with the owner's answers
    (`docs/developer/transparency-design.md`, #357).
  - Trace record version 2 and the equation catalogue (#358). Each
    trace names its equation, the model in effect and the code, and its
    inputs have a `ref`.
  - The lineage of every series, from Basilisk's connection graph and
    the names of the series (#359).
  - The trace of a plot point (#360, merged with #361). An orbital
    element is computed again with the run's Basilisk function.
  - "How was this computed?" (`Ctrl+Shift+I`) and "Why this value?" in
    the Calculation panel, with Copy JSON and Go to (#361).
- **PDF editions, phase 2b, and in the repository** (#362, #364, PDF-14
  to PDF-23).
  - The fifteen other ECSS documents have a PDF each, and the dense
    ones are restructured.
  - qpdf compresses each PDF. The 22 PDFs are in `docs/pdf/`, and each
    release rebuilds them. This release rebuilt them after its records
    were committed.
- **Fixes** (#366, #367).
  - A new row of a thermal table is valid at once (FA-28, FA-29; K-54).
  - A theme switch is no edit of the JSON page (JV-1; K-52).
  - Texts that name a place as the window does (DOC-49).
  - Each sun-sensor copy of the Sun-heading estimate has its sensor's
    seed (SF-5; K-53). No template result changes.
  - Template 43's note on Save As (SAF-7). Its two scenario hashes are
    recorded again.
- **Records:** the 2.19.0 publication (#365, issue 64 of this document).

No scenario schema step:
- `git diff spacemissionstudio-v2.19.0` (the tag, on `15e3dc7`) shows
  `spacemissionstudio/schema/` unchanged.
- In `tests/data/scenario_hashes.json` only template 43's two hashes
  changed, and the 92 others are unchanged.
- Template 43 changed in one line (its description). The 46 other
  templates and all 47 golden files are byte-identical.
- 2.19.0's code opens all 47 templates as 2.20.0 saves them.

The bundled CelesTrak space weather is refreshed: CelesTrak's file of
2026-12-06, with observations to 2026-12-05 (K-13). NASA MSFC's December
2026 prediction is not bundled (K-55). By the owner's decision of
2026-11-19, the release pull request may be merged with CI's "Windows
(MAX Python)" job red. This applies only to the Basilisk framework test
`LambertInputValidation` (K-45). Basilisk is unchanged.

The versions of the packages in the installers do not change:
`packaging/constraints.txt` is unchanged. `packaging/` changed in the
Inno Setup script's version line and in one development pin. The pin is
filelock 4.3.0 in `packaging/constraints-dev.txt`. pip-audit found 30
advisories against 4.2.4 on the release pull request's CI (section
5.1).

The release pull request changed no file outside
`SpaceMissionStudio/`. The record of the publication sets the
front-page `README.md` to 2.20.0 (section 4).

#### How 2.20.0 was tagged and published

- The release pull request #368 was merged at 22:17:46 UTC on
  2026-12-06 as `4917acb`. On its first head (`bcfddfd`), CI's `test`
  job passed every test and then failed at pip-audit (job
  146233250532). 30 advisories against the development tool filelock
  4.2.4 were published that day. The pull request pinned filelock 4.3.0 in
  `packaging/constraints-dev.txt` and rebuilt the PDFs (section 5.1).
- On its last head (`c220eca`), only CI's "Windows (MAX Python)" job was
  red. Its log (job 146247109366) shows only the framework test of K-45
  failed, 1 test of 842.
- CI ("SpaceMissionStudio") on `develop`'s head `4917acb`, the merge of
  #368 ([run 47709207669](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/47709207669)), ran from
  22:17:48 to 23:24:29 UTC and passed at the first attempt.
- The CHANGELOG heading is dated 2026-12-07, so the tag workflow was
  started after midnight UTC. `develop`'s head was still `4917acb` when
  it was started at 00:00:27 UTC on 2026-12-07. The tag workflow
  ([run 47719543524](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/47719543524)) ran from 00:00:28 to
  00:01:28 UTC. It ran the release check on `4917acb` and passed.
- The tag workflow (github-actions) tagged `spacemissionstudio-v2.20.0`
  (annotated, not signed, D-13; tag object `c01e7d1`,
  `c01e7d18d5d934f465aad9f2a2c0d4ad2e86b2de`) on commit `4917acb`
  (`4917acb435358dbb8bc02d395dc9f734e1044956`) at 00:01:21 UTC on
  2026-12-07, the day of the CHANGELOG heading.
- The release workflow ([run 47719650406](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/47719650406))
  ran from 00:01:25 to 00:51:25 UTC on 2026-12-07 and passed at the
  first attempt. Every job passed, the Windows tests too. It built,
  installed, checked and attached the eleven files. Then it published
  the GitHub release "SpaceMissionStudio 2.20.0" at 00:51:22 UTC, not as
  a draft and not as a pre-release
  (<https://github.com/0h3xn4/basilisk_space-mission-studio/releases/tag/spacemissionstudio-v2.20.0>). The release was never
  public without its files. Its notes are the CHANGELOG's 2.20.0
  section.
- GitHub's SHA-256 digests:

  | File | Size (bytes) | SHA-256 |
  |---|---|---|
  | `.deb` `spacemissionstudio_2.20.0_amd64.deb` | 441 232 780 | `c4b98c42...f76f` |
  | setup program `spacemissionstudio-2.20.0-setup.exe` | 387 382 759 | `fb235f96...8a7b` |
  | wheel `spacemissionstudio-2.20.0-py3-none-any.whl` | 9 240 349 | `c654909e...c465` |
  | sdist `spacemissionstudio-2.20.0.tar.gz` | 9 597 775 | `fe1ff937...5252` |
  | the `.deb`'s bill of materials `spacemissionstudio_2.20.0_amd64.cdx.json` | 35 359 | `6469fb72...6cab` |
  | the setup program's `spacemissionstudio-2.20.0-setup.cdx.json` | 36 459 | `1c173c50...2784` |
  | `SHA256SUMS-linux` | 417 | `304a6ce6...a74d` |
  | `SHA256SUMS-windows` | 209 | `16e843a2...7cac` |
  | the LGPL sources, the same as 2.19.0's: `qt-everywhere-src-6.11.2.tar.xz` | 1 019 661 552 | `6dcfbca2...6f33` |
  | `pyside-setup-everywhere-src-6.11.2.tar.xz` | 18 053 248 | `cba47efb...fdf8` |
  | `SHA256SUMS-sources` | 206 | `1301daba...e6f6` |

- All eleven files were downloaded from the release. Each size equals
  the size that GitHub gives, and each SHA-256 equals GitHub's digest.
  `sha256sum -c` passed for `SHA256SUMS-linux`, `SHA256SUMS-windows` and
  `SHA256SUMS-sources` (eight files OK). The release notes do not name
  the 3D vendor.
- Nothing was merged into `develop` between the tag and the
  publication.
- The record of the publication also sets the front-page `README.md`'s
  version badge and Version line to 2.20.0. The owner allows this
  change outside `SpaceMissionStudio/`.

### Release 2.19.0

Published 2026-12-01 (19:18 UTC), tagged 2026-12-01 (18:21 UTC). 2.19.0 is a minor
release: it adds features. It holds the pull requests merged into
`develop` since the 2.18.0 tag, #348 and #349 to #356:
- **Sensor faults reach the flight software** (#354, SF-1 to SF-4, the
  owner's choice of 2026-11-30).
  - The flight software's copies of a faulted sensor take the fault and
    the seed of the sensor (`fsw._set_css_fault`,
    `fsw._set_magnetometer_fault`, `seeds.link_seeds`).
  - These copies are the sun sensors of the Sun-heading estimate
    (`fsw_params.use_css_estimation`) and the magnetometer of the torque
    rods' momentum management.
  - Results change only for a scenario with a fault in the loop. No
    template has one, so no golden file changes.
  - Template 47's description changed, and its two scenario hashes are
    recorded again (`docs/changes.md`).
- **Save As copies a scenario's own files** (#353, SAF-1 to SAF-6).
  - The new module `scenario_files.py` holds the list of the files that
    a scenario names relative to its folder, and the copy plan.
  - Save As into another folder copies these files to the same relative
    path. This also applies to a template and a Customize result.
  - A file with the same SHA-256 is skipped. A different file makes the
    app ask (Replace, Keep the files there, Cancel). A missing file or a
    `..` path gives a warning.
  - The `--out` of `ccsds-import`, `idm-import`,
    `generate-constellation`, `generate-phasing-formation` and
    `generate-roe-formation` copies the same files and prints `copied
    <from> -> <to>`. When a different file is in the way, the command
    stops with exit status 1 and saves nothing.
- **The strict field test and its fixes** (#355, FA-25 to FA-27).
  - `tests/gui/test_field_editability.py`, with `tests/field_probe.py`,
    changes each scenario field through its widget. 567 of 653 fields
    pass, 77 have a reason and 9 are in the backlog.
  - A spacecraft page sees a group's tick, a removed table row, a
    thermal cell and Remove the model as edits.
  - Unticking a part's Shown in the 3D model editor does not crash.
  - A reaction wheel added with Add starts with `u_max`, `Js` and
    `Omega_max`. The thermal tables offer their choices.
- **PDF editions, phases 1 and 2a** (#350, #356, PDF-1 to PDF-13).
  - `scripts/build_pdf_docs.py` builds the ICD (SMS-ICD) and six more
    PDFs with pandoc, and Chromium through Playwright.
  - The six are the User Manual, the How-to Guide, the Models and
    Methods Reference, the Reference Guide, Input and Output Formats and
    the Developer Guide.
  - The ICD's status line is now a change record table, and its dense
    cells are sub-sections. ICD-04 now says what the code writes.
  - The User Manual's section 3 and the known limitations have
    sub-headings. The app and the installers do not contain the PDFs.
- **The input and output formats page** (#348, #351).
  `docs/reference/io-formats.md` lists each file that the app reads and
  writes. It gives the format, the standard and the ICD section. #351
  corrects it to what the code does.
- **Records and procedure:** the 2.18.0 publication (#349, issue 62 of
  this document); the backlog run uses `gh api` for GitHub (#352,
  `CLAUDE.md`).

No scenario schema step:
- `git diff spacemissionstudio-v2.18.0` (the tag, on `5c0c86e`) shows
  `schema/` unchanged.
- In `tests/data/scenario_hashes.json` only template 47's two hashes
  changed, and the 92 others are unchanged.
- Template 47 changed in one line (its description). The 46 other
  templates and all 47 golden files are byte-identical.
- 2.18.0's code opens all 47 templates as 2.19.0 saves them.

The bundled CelesTrak space weather is 2.13.0's (observations to
2026-11-18; K-13, not refreshed: CelesTrak reset the connection). By
the owner's decision of 2026-11-19, the release pull request may be
merged with CI's "Windows (MAX Python)" job red. This applies only to
the Basilisk framework test `LambertInputValidation` (K-45). Basilisk is
unchanged, and the dependency versions do not change: `packaging/`
changed only in the Inno Setup script's version line.

No file outside `SpaceMissionStudio/` changed. By the owner's
instruction for this release, the release changes no file there. Thus
the front-page `README.md` still named 2.18.0 until the record of the
publication (section 4).

#### How 2.19.0 was tagged and published

- The release pull request #363 was merged at 13:47:53 UTC on
  2026-12-01 as `15e3dc7`. On its head (`22e0c1f`), only CI's "Windows
  (MAX Python)" job was red. Its log (job 142644628254) shows only the framework test of K-45 failed, 1 test of 842.
- CI ("SpaceMissionStudio") on `develop`'s head `15e3dc7`, the merge of
  #363 ([run 46660186805](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/46660186805)), ran from
  13:47:57 to 14:24:02 UTC and passed at the first attempt.
- `develop`'s head was still `15e3dc7` when the tag workflow was
  started at 18:20 UTC. The tag workflow
  ([run 46713548126](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/46713548126)) ran from 18:20:21 to
  18:21:24 UTC on 2026-12-01. It ran the release check on `15e3dc7` and
  passed.
- The tag workflow (github-actions) tagged `spacemissionstudio-v2.19.0`
  (annotated, not signed, D-13; tag object `e54d9c6`,
  `e54d9c672e4bfc036f7bb62291b20f158f45b922`) on commit `15e3dc7`
  (`15e3dc756362f72b6e88ebb79c551ade9002ad2a`) at 18:21:17 UTC on
  2026-12-01, the day of the CHANGELOG heading.
- The release workflow ([run 46713745854](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/46713745854))
  ran from 18:21:21 to 19:19:31 UTC on 2026-12-01 and passed at the
  first attempt. Every job passed, the Windows tests too. It built,
  installed, checked and attached the eleven files. Then it published
  the GitHub release "SpaceMissionStudio 2.19.0" at 19:18:37 UTC, not as
  a draft and not as a pre-release
  (<https://github.com/0h3xn4/basilisk_space-mission-studio/releases/tag/spacemissionstudio-v2.19.0>). The release was never
  public without its files. Its notes are the CHANGELOG's 2.19.0
  section.
- GitHub's SHA-256 digests:

  | File | Size (bytes) | SHA-256 |
  |---|---|---|
  | `.deb` `spacemissionstudio_2.19.0_amd64.deb` | 441 331 600 | `fec0349a...012c` |
  | setup program `spacemissionstudio-2.19.0-setup.exe` | 387 443 706 | `aa8704d3...13c9` |
  | wheel `spacemissionstudio-2.19.0-py3-none-any.whl` | 9 209 354 | `da1c61f7...f723` |
  | sdist `spacemissionstudio-2.19.0.tar.gz` | 9 553 616 | `d2588a70...59d4` |
  | the `.deb`'s bill of materials `spacemissionstudio_2.19.0_amd64.cdx.json` | 35 359 | `82dfa0e3...b014` |
  | the setup program's `spacemissionstudio-2.19.0-setup.cdx.json` | 36 459 | `4cda3909...c20f` |
  | `SHA256SUMS-linux` | 417 | `555195fd...663e` |
  | `SHA256SUMS-windows` | 209 | `a7ccc560...dea4` |
  | the LGPL sources, the same as 2.18.0's: `qt-everywhere-src-6.11.2.tar.xz` | 1 019 661 552 | `6dcfbca2...6f33` |
  | `pyside-setup-everywhere-src-6.11.2.tar.xz` | 18 053 248 | `cba47efb...fdf8` |
  | `SHA256SUMS-sources` | 206 | `1301daba...e6f6` |

- All eleven files were downloaded from the release. Each size equals
  the size that GitHub gives, and each SHA-256 equals GitHub's digest.
  `sha256sum -c` passed for `SHA256SUMS-linux`, `SHA256SUMS-windows` and
  `SHA256SUMS-sources` (eight files OK). The release notes do not name
  the 3D vendor.
- Nothing was merged into `develop` between the tag and the
  publication. #357 to #362 were merged after the publication, from
  19:22 UTC. They hold the transparency design, the first slices of
  "Trace every number" and the PDF editions' phase 2b. They are not in
  2.19.0.
- The record of the publication also sets the front-page `README.md`'s
  version badge and Version line to 2.19.0. The owner's rules allow
  this change outside `SpaceMissionStudio/`.

### Release 2.18.0

Published 2026-11-30 (11:57 UTC), tagged 2026-11-30 (11:00 UTC). It holds the work merged into
`develop` since the 2.17.0 tag: the pull requests #342 and #344 to
#346, and the commits of the scheduled backlog run of 2026-11-30 made
on `develop` (`7e311c0`, `ef8323b`, `e78df6f`, `8632200`, `68c52c9`,
`7ddd225`):
- **The operations form** (#342, FA-17 to FA-24).
  - A scenario with an operations section has an Operations node in the
    Scenario tree. Its page has the horizon and the geometry. It has
    pages for Activity types, Targets, Requests, Station planning,
    Spacecraft planning, Scheduler, What-if events and Verification.
  - Every field of the section has a form field
    (`gui/operations_editor.py`, `gui/operations_inputs.py`,
    `gui/operations_specs.py`).
  - Edits apply after 300 ms and reach the JSON page, Undo, the change
    history, Problems and Run › Plan; a rename follows into what names
    it.
  - Add Operations Section, Remove Operations Section, Add Activity
    Type, Add Target, Add Request and Add What-if Event. Targets ›
    Import... reads a CSV or GeoJSON file (`operations.targets.read`).
  - Templates 35 and 36 save byte for byte after every page and row was
    shown. `docs/reference/feature-access.md` has no hidden feature
    left: OK 186, Fixed 19, Backlog 0, CLI only 0, 205 rows.
- **A gyroscope's angle error in the pointing budget** (`68c52c9`,
  PE-21 by the owner, PE-22 to PE-26, SRS-F-32). The pointing budget's
  optional sourced value `attitude_fix_interval_s` (Budgets › Pointing,
  **Time between attitude fixes [s]**, above 0 s). With it, Add Scenario
  Sensors gives a gyroscope `gyro_noise_rad_s x sqrt(T x 1 s)` about
  each axis. That is a random walk of the rate noise that the device
  catalog states for a 1 s tick. Without it, or with a TBD time, the
  gyroscope stays "TBD" as before. The budgets section steps from its own version
  2 to 3 (`schema/budgets.py`, a migration that only sets the version);
  template 38 is saved at section version 3 (one line), and its two
  scenario hashes are recorded again (`docs/changes.md`).
- **Documents in Simplified Technical English**, the rest of the plan:
  group 3, the User Manual (`7e311c0`, DOC-23 to DOC-29, with #345's
  extra facts, DOC-47); group 4, the rest: the six reference pages and
  `docs/api.md` (`ef8323b`, DOC-30 to DOC-34); group 5, the developer
  documents: `CONTRIBUTING.md`, `docs/DESIGN.md`, `docs/developer/` and
  three folder READMEs (`8632200`, DOC-40 to DOC-46); group 6, the stale
  facts of the compliance documents (`e78df6f`, DOC-35 to DOC-39). Each
  rewrite keeps its headings and anchors, and `scripts/sync_help.py`
  copied the manual to the help.
- **App texts that named a wrong place** (#345, DOC-48). These texts
  now name the place the window shows:
  - Reports › Exports, the re-entry export, Run › Design Checks;
  - the support-data message, Check Reference Data;
  - the texts that said `the spacecraft editor`.

  Only the words changed.
- **Test fix:** the dialog guard's inner tests are marked
  `requires_gui` (#346, `92a8379`). Thus the copied conftest collects
  garbage on the GUI thread only, as in the suite's window tests (K-44).
- **Records:** the 2.17.0 publication (#344, issue 60 of this
  document); the backlog run's moves (`7ddd225`: five items done, the
  project file to "Needs human").

No scenario schema step and no computed result changed:
- `git diff spacemissionstudio-v2.17.0` (the tag, on `d15f889`) shows
  these changes in `schema/`:
  - the budgets section's version 3 (`budgets.py`);
  - the help of the new field and of the operations records
    (`field_help.json`);
  - the operations records' lists, choices and references
    (`fields.py`).
- In `tests/data/scenario_hashes.json` only template 38's two hashes
  changed, and the 92 others are unchanged.
- Template 38 changed in one line (its budgets section's version). The
  46 other templates and all 47 golden files are byte-identical.
- 2.17.0's code opens 46 of the 47 templates as 2.18.0 saves them. It
  refuses template 38 by its budgets section's version ("version 3 is
  not one this version reads (it reads 2)").

The bundled CelesTrak space weather is 2.13.0's (observations to
2026-11-18; K-13, not refreshed: CelesTrak reset the connection). By
the owner's decision of 2026-11-19, the release pull request may be
merged with CI's "Windows (MAX Python)" job red. This applies only to
the Basilisk framework test `LambertInputValidation` (K-45). Basilisk is
unchanged, and the dependency versions do not change:
`packaging/constraints.txt` is unchanged. Outside `SpaceMissionStudio/`
only the front-page `README.md`'s SpaceMissionStudio part changed: the
release sets its version badge and Version line (section 4).

#### How 2.18.0 was tagged and published

- The release pull request #347 was opened with `gh api`. The reason:
  the GitHub MCP tools were retired that morning. Pull requests, merges
  and workflow starts now use `gh api`. #347 was merged at 10:15 UTC on
  2026-11-30 as `5c0c86e`. On its head (`2d59d8e`), only CI's "Windows
  (MAX Python)" job was red. It failed only the framework test of K-45,
  1 test of 842.
- CI ("SpaceMissionStudio") on `develop`'s head `5c0c86e`, the merge of
  #347 ([run 46398300160](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/46398300160)), ran from 10:15:34 to
  10:58:34 UTC and passed at the first attempt.
- The tag workflow ([run 46405023773](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/46405023773)) ran from
  10:59:05 to 11:00:13 UTC on 2026-11-30. It ran the release check on
  `5c0c86e` and passed.
- The tag workflow (github-actions) tagged `spacemissionstudio-v2.18.0`
  (annotated, not signed, D-13; tag object `f6ac427`) on commit
  `5c0c86e` (`5c0c86e28a748504c7b9b5fa42c9d48df75d1d36`) at 11:00:05
  UTC on 2026-11-30, the day of the CHANGELOG heading.
- The release workflow ([run 46405185516](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/46405185516)) ran from
  11:00:09 to 11:57:46 UTC on 2026-11-30 and passed at the first
  attempt. Every job passed, the Windows tests too. It built,
  installed, checked and attached the eleven files. It counted the
  eleven files and then published the GitHub release
  "SpaceMissionStudio 2.18.0" at 11:57:42 UTC, not as a draft and not
  as a pre-release
  (<https://github.com/0h3xn4/basilisk_space-mission-studio/releases/tag/spacemissionstudio-v2.18.0>).
  The release was never public without its files. Its notes are the
  CHANGELOG's 2.18.0 section.
- GitHub's SHA-256 digests:

  | File | Size (bytes) | SHA-256 |
  |---|---|---|
  | `.deb` `spacemissionstudio_2.18.0_amd64.deb` | 441 127 664 | `88ef432e...93e6` |
  | setup program `spacemissionstudio-2.18.0-setup.exe` | 387 332 548 | `e98a1c18...78c5` |
  | wheel | 9 200 155 | `de343d8b...56f2` |
  | sdist | 9 533 494 | `262fda99...d55d` |
  | the `.deb`'s bill of materials `spacemissionstudio_2.18.0_amd64.cdx.json` | 35 359 | `3e0c81eb...628b` |
  | the setup program's `spacemissionstudio-2.18.0-setup.cdx.json` | 36 459 | `1f3b425f...5653` |
  | `SHA256SUMS-linux` | – | `4ebb5fe0...c201` |
  | `SHA256SUMS-windows` | – | `93686266...a26f` |
  | the LGPL sources, the same as 2.17.0's: `qt-everywhere-src-6.11.2.tar.xz` | 1 019 661 552 | `6dcfbca2...6f33` |
  | `pyside-setup-everywhere-src-6.11.2.tar.xz` | 18 053 248 | `cba47efb...fdf8` |
  | `SHA256SUMS-sources` | – | `1301daba...e6f6` |

- All eleven files were downloaded from the release, and `sha256sum -c`
  passed for `SHA256SUMS-linux`, `SHA256SUMS-windows` and
  `SHA256SUMS-sources` (eight files OK). The release notes do not name
  the 3D vendor.
- Nothing was merged into `develop` between the tag and this record:
  `develop` is still at `5c0c86e`. Work after the tag is in open pull
  requests only (#348, the input and output formats page). It is not
  in 2.18.0.

### Release 2.17.0

Published 2026-11-30 (02:52 UTC), tagged
2026-11-30 (01:53 UTC), tag `spacemissionstudio-v2.17.0` on `d15f889`;
its publication is recorded in issue 60 of this document (#344).
2.17.0 is a minor release: it adds features,
with no scenario schema step (the file stays at version 8). It holds the
pull requests merged into `develop` since the 2.16.0 tag (#331 and #334
to #341):
- **The command line's features in the app** (#341, FA-11 to FA-16).
  - Reports › Reproduce a Bundle... checks a reproduction bundle and
    runs it again in a worker with progress and Cancel. It asks before
    a script block runs. It shows the bundle's run and the new one in
    Results › Compare, with the report that `reproduce` prints.
  - Results › Compare › Export JSON... (also File › Export Run
    Comparison...) writes the bytes of `compare --out`
    (`engine.run_comparison.json_text`).
  - Tools › Link Budget at a Geometry... gives the figures, the verdict
    and Show calculation of `link-budget`
    (`engine.link_budget.budget_at_geometry`, which the command now
    calls). The Dashboard's What if... opens it at the time cursor.
  - Scenario › Environment names the space-weather file the run will
    read (`spaceweather.resolve_for`, as `spaceweather-resolve`).
  - `docs/reference/feature-access.md` has no "CLI only" row left.
- **Feature access** (#335). A page lists each feature with its menu,
  palette entry and keys, its manual section and the test that follows
  its path. Also new:
  - Tools › Pointing Budget (Add Pointing Requirement `Ctrl+Shift+E`,
    Add Pointing Contributor `Ctrl+Shift+T`);
  - Tools › Scenario (spacecraft, template spacecraft, Walker
    constellation, phasing or ROE formation, ground station);
  - File › Export Ephemeris as CCSDS OEM... and Export Reproduction
    Bundle...;
  - every export in the palette, a Run button in each empty results
    view, and palette rows that no longer cut off their shortcuts.
- **Templates 43 to 47** (#331). 43: a 3D model of cylinders, spheres
  and an imported mesh (`scenarios/meshes/43_synthetic_camera.obj`); 44:
  a Monte Carlo batch of attitude, inertia, body rate, SRP and density;
  45: solar activity at the 95th percentile over 110 days, one chained
  run; 46: a Mission Sequence with assignment, if, while and a script
  block; 47: sensor faults. Each has a golden file, a claims test and a
  Customize wizard. Three features cannot be a template (an IDM-CIC
  import, a plugin, a project configuration);
  `docs/reference/template-coverage.md` says why.
- **Documents in Simplified Technical English** (#336, #339, #340):
  - group 1: both READMEs, the first pages a new user reads;
  - group 4: the 21 model pages, their math untouched;
  - group 2: the 28 how-to guides.

  `docs/developer/writing-style.md` holds the rules,
  `scripts/check_writing.py` checks them, and
  `tests/test_writing_style.py` keeps the checked pages passing.
- **Test fixes:**
  - the 3D View's resize test waits for the new size (`6ca9d50`,
    through #331);
  - the pointing page's timing test takes the best of five (`cb97de9`,
    through #335): the margin that 2.16.0's CI run on `67ccf4d` lacked.
- **Records:** the 2.16.0 publication (#334); the project file's
  backlog item (#338).

No scenario schema step and no computed result changed. `git diff
spacemissionstudio-v2.16.0` (the tag, on `67ccf4d`) shows:
- `schema/` unchanged;
- `tests/data/scenario_hashes.json` with the 10 hashes of templates 43
  to 47 added and the 84 earlier ones unchanged;
- templates 43 to 47 and their golden files new;
- the 42 earlier templates and their golden files byte-identical.

2.16.0's code opens all 47 templates as 2.17.0 saves them. The bundled CelesTrak space weather is 2.13.0's
(observations to 2026-11-18; K-13, not refreshed: CelesTrak reset the
connection). By the owner's decision of 2026-11-19, the release pull
request may be merged with CI's "Windows (MAX Python)" job red. This
applies only to the Basilisk framework test `LambertInputValidation`
(K-45).

Basilisk is unchanged. Outside `SpaceMissionStudio/` only the front-page
`README.md`'s SpaceMissionStudio part changed: #336 rewrote it, and the
release sets its version badge and Version line (section 4).

#### How 2.17.0 was tagged and published

- The release pull request #343 was merged at 01:13 UTC on 2026-11-30
  as `d15f889`. On its head (`fd9cfc4`), only CI's "Windows (MAX
  Python)" job was red. It failed only the framework test of K-45, 1
  test of 842.
- CI ("SpaceMissionStudio") on `develop`'s head `d15f889`, the merge of
  #343 ([run 46333544833](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/46333544833)), ran from 01:13:09 to
  01:52:11 UTC and passed at the first attempt.
- The tag workflow ([run 46337481832](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/46337481832)) ran from
  01:52:59 to 01:54:06 UTC on 2026-11-30. It ran the release check on
  `d15f889` and passed.
- The tag workflow (github-actions) tagged `spacemissionstudio-v2.17.0`
  (annotated, not signed, D-13; tag object `503f3d5`) on commit
  `d15f889` (`d15f88907f29b51d2f3743cba88c15c5d329f99c`) at 01:53:58
  UTC on 2026-11-30, the day of the CHANGELOG heading.
- The release workflow ([run 46337580836](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/46337580836)) ran from
  01:54:02 to 02:52:17 UTC on 2026-11-30 and passed at the first
  attempt. Every job passed, the Windows tests too. It built,
  installed, checked and attached the eleven files. It counted the
  eleven files and then published the GitHub release
  "SpaceMissionStudio 2.17.0" at 02:52:12 UTC, not as a draft and not
  as a pre-release
  (<https://github.com/0h3xn4/basilisk_space-mission-studio/releases/tag/spacemissionstudio-v2.17.0>).
  The release was never public without its files. Its notes are the
  CHANGELOG's 2.17.0 section.
- GitHub's SHA-256 digests:

  | File | Size (bytes) | SHA-256 |
  |---|---|---|
  | `.deb` `spacemissionstudio_2.17.0_amd64.deb` | 441 024 188 | `46df16dd...9045` |
  | setup program `spacemissionstudio-2.17.0-setup.exe` | 387 320 119 | `6def8faf...e05e` |
  | wheel | 9 165 689 | `d60aaa6a...c5ca` |
  | sdist | 9 499 877 | `2853a9c0...41da` |
  | the `.deb`'s bill of materials `spacemissionstudio_2.17.0_amd64.cdx.json` | 35 359 | `1faacdaa...607e` |
  | the setup program's `spacemissionstudio-2.17.0-setup.cdx.json` | 36 459 | `d7e20881...2ba0` |
  | `SHA256SUMS-linux` | – | `a3f24004...4956` |
  | `SHA256SUMS-windows` | – | `71c72943...714d` |
  | the LGPL sources, the same as 2.16.0's: `qt-everywhere-src-6.11.2.tar.xz` | 1 019 661 552 | `6dcfbca2...6f33` |
  | `pyside-setup-everywhere-src-6.11.2.tar.xz` | 18 053 248 | `cba47efb...fdf8` |
  | `SHA256SUMS-sources` | – | `1301daba...e6f6` |

- All eleven files were downloaded from the release, and `sha256sum -c`
  passed for `SHA256SUMS-linux`, `SHA256SUMS-windows` and
  `SHA256SUMS-sources` (eight files OK). The `.deb`'s first download
  was cut off by a connection reset; the second (441 024 188 bytes)
  matched. The release notes do not name the 3D vendor.
- Nothing was merged into `develop` between the tag and the
  publication. After the publication, #342 (the operations form) was
  merged at 03:02 UTC as `740acd1`. It is not in 2.17.0, and its
  CHANGELOG entry is under "Unreleased".

### Release 2.16.0

Published 2026-11-25 (00:15 UTC), tagged
2026-11-24 (23:23 UTC), tag `spacemissionstudio-v2.16.0` on `67ccf4d`;
its publication is recorded in issue 58 of this document (#334).
2.16.0 is a minor release: it adds features and
a scenario schema step (version 8). It holds the pull requests merged
into `develop` since the 2.15.0 tag (#319 to #330; the owner's answers
of 2026-11-24 came in through #322, and no #324 is in the range):
- **The pointing error budget, scope B** (#325, PE-10 to PE-20,
  SRS-F-32). Budgets › Pointing has these parts:
  - requirements: error index, axis or line of sight, limit,
    probability;
  - contributors: biases, noise, periodic terms, drifts, transients.

  Each number is sourced. The contributors are summed per index and
  axis, with the value at the probability, the margin and the status;
  "TBD" where a number is missing. Add Scenario Sensors makes
  contributors of the star trackers, gyroscopes and sun sensors.
  `budgets --pointing` (with `--csv`) and `api.pointing_budget()`. The
  budgets section's own version is 2.
- **The atmospheric density dispersion** (#322, Monte Carlo phase C,
  item 1, MC-36 to MC-40). The dispersion quantity `density_scale`
  (uniform or normal) scales the density that drag reads. It applies to
  the whole run and every spacecraft with drag, for all three atmosphere
  models. The app's module `engine/density_scale.py` does it, between
  the atmosphere model and the drag. Scenario schema version 8.
- **Monte Carlo decisions final** (#327). The owner confirmed Q1 to Q8
  of the Monte Carlo plan. Thus these are final: MC-11 to MC-15, MC-17,
  MC-27 (the percentiles 1, 5, 50, 95 and 99 %) and MC-34 (template
  37).
  `monte_carlo.percentiles` names the owner's answer as its source; its
  value is unchanged. PE-21 is a backlog item.
- **Monte Carlo fixes.** A uniform dispersion with equal bounds is that
  value (#326, MC-41). The dry mass, drag and SRP coefficient and body
  rate no longer fail every run with a `ZeroDivisionError` in
  Basilisk's `UniformDispersion`. A cancelled batch with several processes leaves
  no worker behind: the batch's processes form one group, a job on
  Windows (#319). The insight workers report through a relay, so a view
  deleted while they run gets no late result (#323, K-44). A plot page
  that Windows still holds is deleted later, every 250 ms for up to 10 s
  (#325).
- **The 3D View's software drawing** (#321, K-40). The GUI thread runs at
  the priority of the 3D View's software drawing threads, and the view
  draws each new size once; a move took 13.6 ms at most in 60 moves on
  the Windows test machine (up to 64 ms before).
- **Templates 38 to 42** (#330 and #328). 38: the Budgets area with a
  complete equipment list, power, mass, propellant and a small pointing
  budget; 39: orbit inputs (a synthetic TLE, a state vector, classical
  elements); 40: continuous low thrust; 41: velocity pointing with
  navigation errors; 42: a tabular atmosphere and the lifetime. Each
  has a golden file and a claims test.
  `docs/reference/template-coverage.md` lists every feature with its
  templates.
- **The template catalog** (#329, TC-1, TC-2). Home shows the templates
  under nine categories from `scenarios/catalog.py`, with a category
  filter; the command palette, the template README and the User Manual
  follow the same order. The numbers and file names are unchanged.
- **Records:** the 2.15.0 publication (#320).

The scenario file moves to schema version 8 (#322). The step only sets
the version. `git diff spacemissionstudio-v2.15.0` (the tag, on
`5ebbd3b`) shows:
- the step in `schema/` and the budgets section's version 2;
- `tests/data/scenario_hashes.json` recorded again (74 hashes changed,
  10 added for templates 38 to 42);
- templates 38 to 42 and their golden files new;
- the 37 earlier templates changed only on their `schema_version` line.
  With that line set back to 7, each is byte for byte the file at the
  tag.

The 37 earlier golden files are byte-identical. No computed result of an
earlier template's run changed.

The bundled CelesTrak space weather is 2.13.0's (observations
to 2026-11-18; K-13, not refreshed: CelesTrak reset the connection). By
the owner's decision of 2026-11-19, the release pull request may be
merged with CI's "Windows (MAX Python)" job red. This applies only to the
Basilisk framework test `LambertInputValidation` (K-45). Basilisk is
unchanged. Outside `SpaceMissionStudio/` only the front-page
`README.md`'s SpaceMissionStudio part changed (section 4).

#### How 2.16.0 was tagged and published

- The release pull request #332 was merged at 22:25 UTC on 2026-11-24
  as `67ccf4d`. On its head (`902eff4`), only CI's "Windows (MAX
  Python)" job was red. It failed only the framework test of K-45, 1
  test of 842.
- CI ("SpaceMissionStudio") on `develop`'s head `67ccf4d`, the merge of
  #332 ([run 45500836193](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/45500836193)), failed at the first
  attempt in one test: `tests/gui/test_budgets_pointing.py::test_the_page_shows_a_large_budget_in_steps_under_50_ms`
  (the median of five computations 52.5 ms, against 50 ms; about 15 ms
  on the development machine). The tree of `67ccf4d` is the tree of
  `902eff4`, where the test passed. The failed job was run again once
  and passed (attempt 2, 23:22 UTC). The test's margin on a loaded CI
  runner is in `BACKLOG.md`.
- The tag workflow ([run 45509502664](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/45509502664)) ran from
  23:23:05 to 23:24:01 UTC on 2026-11-24. It ran the release check on
  `67ccf4d` and passed.
- The tag workflow (github-actions) tagged `spacemissionstudio-v2.16.0`
  (annotated, not signed, D-13; tag object `68e9ce1`) on commit
  `67ccf4d` (`67ccf4dd0dabb882f7b1eff1a63bff09e2647613`) at 23:23:51
  UTC on 2026-11-24, the day of the CHANGELOG heading.
- The release workflow ([run 45509626974](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/45509626974)) ran from
  23:23:57 UTC on 2026-11-24 to 00:15:10 UTC on 2026-11-25 and passed
  at the first attempt. Every job passed, the Windows tests too. It
  built, installed, checked and attached the eleven files. It counted
  the eleven files and then published the GitHub release
  "SpaceMissionStudio 2.16.0" at 00:15:07 UTC, not as a draft and not
  as a pre-release
  (<https://github.com/0h3xn4/basilisk_space-mission-studio/releases/tag/spacemissionstudio-v2.16.0>).
  The release was never public without its files. Its notes are the
  CHANGELOG's 2.16.0 section.
- GitHub's SHA-256 digests:

  | File | Size (bytes) | SHA-256 |
  |---|---|---|
  | `.deb` `spacemissionstudio_2.16.0_amd64.deb` | 441 159 204 | `bb3973b1...ef50` |
  | setup program `spacemissionstudio-2.16.0-setup.exe` | 387 209 454 | `722eba17...ef59` |
  | wheel | 9 135 107 | `ff99ac58...b5ef` |
  | sdist | 9 470 169 | `4f3df267...52d3` |
  | the `.deb`'s bill of materials `spacemissionstudio_2.16.0_amd64.cdx.json` | 35 359 | `54ee5019...b9b3` |
  | the setup program's `spacemissionstudio-2.16.0-setup.cdx.json` | 36 459 | `a643f88e...1863` |
  | `SHA256SUMS-linux` | – | `207fe765...3e02` |
  | `SHA256SUMS-windows` | – | `81796c96...448d` |
  | the LGPL sources, the same as 2.15.0's: `qt-everywhere-src-6.11.2.tar.xz` | 1 019 661 552 | `6dcfbca2...6f33` |
  | `pyside-setup-everywhere-src-6.11.2.tar.xz` | 18 053 248 | `cba47efb...fdf8` |
  | `SHA256SUMS-sources` | – | `1301daba...e6f6` |

- All eleven files were downloaded from the release, and `sha256sum -c`
  passed for `SHA256SUMS-linux`, `SHA256SUMS-windows` and
  `SHA256SUMS-sources` (eight files OK). The release notes do not name
  the 3D vendor.
- Nothing was merged into `develop` between the tag and the
  publication.

### Release 2.15.0

Published 2026-11-24 (00:38 UTC), tag
`spacemissionstudio-v2.15.0` on `5ebbd3b`; its publication is recorded
in issue 56 of this document (#320).
2.15.0 is a minor release: it adds features and
a scenario schema step (version 7). It holds Monte Carlo phase B
(`docs/developer/monte-carlo-plan.md`; #313, #314 and #316, decisions
MC-20 to MC-35) and the 2.14.2 publication record (#317):
- **The batch seed** (#313, plan item B1, K-24). The optional
  `monte_carlo.seed` reseeds each run's NumPy and Python generators from
  the batch seed and the run index. This occurs after Basilisk's own
  seeding and before the draws. Another seed gives an independent batch. The same
  seed gives the same batch, with one process or many. Without a seed,
  each run draws what it drew before.
- **Thermal node limits** (#313, B4). A thermal Monte Carlo counts the
  runs that leave the range at any time step, per node and range
  (operating, survival). With its optional `confidence` it gives the
  one-sided Clopper-Pearson upper bound. Results › Monte Carlo › Node limits and
  `thermal --monte-carlo` show them.
- **Small fixes of phase A** (#313, B8):
  - "Processes" for "Thread count";
  - the Failed tile as a count;
  - a thermal batch's failed runs in the Runs table;
  - the starting attitude in degrees in the form.

  Also the Home
  page's template details: Customize and open... goes below Open
  template when the two do not fit (`FlowLayout`).
- **Outcome statistics** (#314, B3). Per outcome: N, the minimum, the
  percentiles (`numpy.percentile`, `monte_carlo.percentile_method`
  `linear`; shown: 1, 5, 50, 95 and 99 %, provisional, MC-27) and the
  maximum, with the empirical distribution as a step plot (Results ›
  Monte Carlo › Statistics).
- **Sensitivity** (#314, B2). Spearman's rank correlation (or Pearson's,
  `monte_carlo.sensitivity_measure`) of each drawn value with each
  outcome, with N per pair, strongest first. Also a scatter plot
  (Results › Monte Carlo › Sensitivity). The plot pages are written in a worker,
  so the GUI thread's part stays under 50 ms for 100 000 runs.
- **Trust checks** (#314, B6). The finding `monte_carlo.nominal_outside`
  in the Problems panel when a dispersion of the dry mass, the drag or
  the SRP coefficient no longer fits its spacecraft; a warning when a
  batch is shown next to another scenario (both SHA-256).
- **The batch report** (#316, B5). Export report... and `monte-carlo
  --report FILE` write one report, JSON (`kind: monte_carlo_report`,
  `format` 1) or Markdown, with the numbers of the view.
- **The command line** (#316, B7). `monte-carlo --summarize DIR` (an
  earlier batch, running nothing), `--csv FILE`, `--runs N` and
  `--processes N` (one batch only; recorded in
  `archive.provenance.json`'s `monte_carlo_settings`).
- **Template 37** (#316, B9, provisional, MC-34): "Monte Carlo:
  requirements, statistics and sensitivity", 30 runs with the batch seed
  37 and two requirements; about a minute in one process. Template 25 is
  unchanged.

The scenario file moves to schema version 7 (K-49). The step only sets
the version. `git diff 452e164` (the 2.14.2 tag) shows:
- the step in `schema/`;
- `tests/data/scenario_hashes.json` recorded again (72 hashes changed,
  2 added for template 37);
- template 37 and its golden file new;
- the 36 earlier templates changed only on their `schema_version` line.
  With that line set back to 6, each is byte for byte the file at
  `452e164`.

The 36 earlier golden files are byte-identical. No computed
result of a run changed.

The bundled CelesTrak space weather is
2.13.0's (observations to 2026-11-18; K-13, not refreshed: CelesTrak
reset the connection). By the owner's decision of 2026-11-19, the
release pull request may be merged with CI's "Windows (MAX Python)" job
red. This applies only to the Basilisk framework test `LambertInputValidation`
(K-45). Basilisk is unchanged. Outside `SpaceMissionStudio/` only the
front-page `README.md`'s SpaceMissionStudio part changed (section 4).

#### How 2.15.0 was tagged and published

- The release pull request #318 was merged at 20:40 UTC on 2026-11-23
  as `5ebbd3b`, after #317 (`f4ab371`). On the head of #318
  (`3fd215f`), only CI's "Windows (MAX Python)" job was red. It failed
  only the framework test of K-45, 1 test of 842.
- CI ("SpaceMissionStudio") on `develop`'s head `5ebbd3b`, the merge of
  #318 ([run 45261875723](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/45261875723)), passed at
  the first attempt. No job was run again.
- The tag workflow ([run 45294312275](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/45294312275)) ran from
  00:05:49 to 00:07:06 UTC on 2026-11-24. It ran the release check on
  `5ebbd3b` and passed.
- The tag workflow (github-actions) tagged `spacemissionstudio-v2.15.0`
  (annotated, not signed, D-13; tag object `56e0831`) on commit
  `5ebbd3b` (`5ebbd3bda91fa52fe907a1a3747b8ebe1c1eaee0`) at 00:06:56
  UTC.
- The release workflow ([run 45294483106](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/45294483106)) ran from
  00:07:02 to 00:38:47 UTC and passed at the first attempt. Every job
  passed, the Windows tests too. It built, installed, checked and
  attached the eleven files. It counted the eleven files and then
  published the GitHub release "SpaceMissionStudio 2.15.0" at 00:38:45
  UTC, not as a draft and not as a pre-release
  (<https://github.com/0h3xn4/basilisk_space-mission-studio/releases/tag/spacemissionstudio-v2.15.0>).
  The release was never public without its files. Its notes are the
  CHANGELOG's 2.15.0 section.
- GitHub's SHA-256 digests:

  | File | Size (bytes) | SHA-256 |
  |---|---|---|
  | `.deb` `spacemissionstudio_2.15.0_amd64.deb` | 440 912 148 | `4a53c2ec...d1e3` |
  | setup program `spacemissionstudio-2.15.0-setup.exe` | 387 174 918 | `3683a4e5...cf40` |
  | wheel | 9 102 884 | `52a0b15b...013d` |
  | sdist | 9 423 227 | `345655c5...c9d9` |
  | the `.deb`'s bill of materials `spacemissionstudio_2.15.0_amd64.cdx.json` | 35 359 | `c676bc43...d07a` |
  | the setup program's `spacemissionstudio-2.15.0-setup.cdx.json` | 36 459 | `40400646...126c` |
  | `SHA256SUMS-linux` | – | `793224ec...26b5` |
  | `SHA256SUMS-windows` | – | `6d7a4265...6118` |
  | the LGPL sources, the same as 2.14.x's: `qt-everywhere-src-6.11.2.tar.xz` | 1 019 661 552 | `6dcfbca2...6f33` |
  | `pyside-setup-everywhere-src-6.11.2.tar.xz` | 18 053 248 | `cba47efb...fdf8` |
  | `SHA256SUMS-sources` | – | `1301daba...e6f6` |

- Every file's digest equals its checksum in `SHA256SUMS-*`. The
  digests table of the release notes gives the same digests for the
  `.deb` and the setup program. Every small file (the wheel, the sdist,
  both bills of materials and the three `SHA256SUMS-*` files),
  downloaded from the release, gives the same digest. The release notes
  do not name the 3D vendor.
- #319 (a cancelled Monte Carlo batch leaves no process) was merged
  after the tag, as `bb00914`. It is not in 2.15.0. Its CHANGELOG entry
  stays under "Unreleased".

### Release 2.14.2

Published 2026-11-23 (11:13 UTC), tag
`spacemissionstudio-v2.14.2` on `452e164`; its publication is recorded
in issue 54 of this document (#317).
2.14.2 is a patch release. The backlog procedure (`CLAUDE.md`, "Backlog
and release procedure") prepared it: no release pull request. It holds
two fixes and the 2.14.1 publication record (#312):
- **The Budgets area shows quickly** (`29bbdb5`, K-40). The Equipment
  page's word-wrapped note made the area's page report a height for
  width. Qt's stacked layout then asked every area's page at each show,
  the hidden ones too. This took 8 to 11 ms on Linux, 50 to 81 ms on the
  Windows CI runner.

  `shell.AreaPage` now reports none. The area shows
  in about 1 ms on Linux. The move test passes on the Windows runner
  with a plain 50 ms limit (CI run 45109373728).

  K-40 is only partly met. On the release workflow's Windows runner, the
  3D View's move took 64.0 ms and 72.7 ms (section 5.2).
- **A hidden area that becomes wider lays the window out again at
  once** (#315, `452e164`). Qt ignores `updateGeometry()` from a hidden
  widget. A hidden area's page became wider (Timeline's row of
  filters). Then the window kept the layout of the old width until
  another change laid it out again. `AreaPage.event()` now passes a hidden
  page's layout request to the area stack. The fault is older than
  K-40: it failed 2 of 4 runs on `7a9a25f`.

#### How 2.14.2 was tagged and published

- The unattended backlog run made the release commit `ce6123e` at
  04:53 UTC (issue 53, "prepared").
- CI ("SpaceMissionStudio") on `ce6123e` ([run 45114509231](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/45114509231))
  failed the Linux `test` job:
  `test_thermal_page_audit.py::test_the_sweep_table_fits_the_page_at_1280[inspector]`.
  The backlog run stopped without a fix, and it tagged nothing.
- #315 found the cause and fixed it (the second fix above). It was
  merged at 09:02:53 UTC as `452e164`. On the head of #315, only CI's
  "Windows (MAX Python)" job was red. It failed only the framework test
  of K-45, 1 test of 842.
- CI on `develop`'s head `452e164`, the merge of #315
  ([run 45143562273](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/45143562273)), ran from 09:02:55 to 09:31:20 UTC
  and passed at the first attempt.
- The tag workflow ([run 45147869658](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/45147869658)) ran from 09:31:50
  to 09:33:11 UTC. It ran the release check on `452e164` and passed.
- The tag workflow (github-actions) tagged `spacemissionstudio-v2.14.2`
  (annotated, not signed, D-13; tag object `d916f0c`) on commit
  `452e164` (`452e164e7652de7135fe513d82039bbf311b388f`) at 09:33:01
  UTC. The tagged commit is the merge of #315, not `ce6123e`.
- The release workflow ([run 45148067729](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/45148067729)) needed two
  attempts:
  - Attempt 1 (09:33:07 to 10:23:40 UTC) failed. Its job "tests /
    platforms (windows-latest)" failed
    `tests/gui/test_breakout.py::test_detach_and_attach_take_under_50_ms_on_the_gui_thread`.
    The 3D View's slowest move took 64.0 ms, and 72.7 ms when the test
    timed it again. The limit of K-40 is a plain 50 ms. The attach
    job was skipped, so nothing was published.
  - The same test passed on the same commit in CI run 45143562273. So
    the failed jobs were run again, once.
  - Attempt 2 (10:26:10 to 11:13:16 UTC) passed. It built, installed,
    checked and attached the eleven files. It counted the eleven files
    and then published the GitHub release "SpaceMissionStudio 2.14.2"
    at 11:13:13 UTC, not as a draft and not as a pre-release
    (<https://github.com/0h3xn4/basilisk_space-mission-studio/releases/tag/spacemissionstudio-v2.14.2>).
    The release was never public without its files. Its notes are the
    CHANGELOG's 2.14.2 section.
- GitHub's SHA-256 digests:

  | File | Size (bytes) | SHA-256 |
  |---|---|---|
  | `.deb` `spacemissionstudio_2.14.2_amd64.deb` | 441 058 000 | `a739a471...2b0a` |
  | setup program `spacemissionstudio-2.14.2-setup.exe` | 387 084 882 | `eec0d743...97d4` |
  | wheel | 9 060 659 | `cfd39e0a...7ad8` |
  | sdist | 9 369 416 | `b5352941...f3d5` |
  | the `.deb`'s bill of materials `spacemissionstudio_2.14.2_amd64.cdx.json` | 35 359 | `e433b5a8...65b5` |
  | the setup program's `spacemissionstudio-2.14.2-setup.cdx.json` | 36 459 | `84423398...0023` |
  | `SHA256SUMS-linux` | – | `ed0494ba...f848` |
  | `SHA256SUMS-windows` | – | `867c046e...eb2e` |
  | the LGPL sources, the same as 2.14.0's and 2.14.1's: `qt-everywhere-src-6.11.2.tar.xz` | 1 019 661 552 | `6dcfbca2...6f33` |
  | `pyside-setup-everywhere-src-6.11.2.tar.xz` | 18 053 248 | `cba47efb...fdf8` |
  | `SHA256SUMS-sources` | – | `1301daba...e6f6` |

- Every file's digest equals its checksum in `SHA256SUMS-*`. The
  digests table of the release notes gives the same digests for the
  `.deb` and the setup program. The wheel, the sdist, both bills of
  materials and the three `SHA256SUMS-*` files, downloaded from the
  release, give the same digests.

Also on `develop` since 2.14.1, with no effect on the software: the
pointing error budget's design (`39da9d7`, no code; `BACKLOG.md`,
"Needs human") and the backlog's moves (`c0f62c7`).

No file format changed: the scenario file is still at schema version 6
(K-47). `schema/`, the templates, the golden files and `packaging/` have
no change since the 2.14.1 tag `caabf11`; in the package only
`gui/shell.py` changed. No computed result changed. The bundled
CelesTrak space weather is 2.13.0's (observations to 2026-11-18; K-13,
not refreshed: CelesTrak reset the connection). Basilisk is unchanged.
Outside `SpaceMissionStudio/` only the front-page `README.md`'s
SpaceMissionStudio part changed (section 4).

### Release 2.14.1

Published 2026-11-23 (02:20 UTC), tag
`spacemissionstudio-v2.14.1` on `caabf11`; its publication is recorded
in issue 52 of this document (#312).
2.14.1 is a patch release: it fixes bugs and changes no file format. It
holds the 2.14.0 publication record (#309) and the small fixes of #310:
- **pandas in the worker** (K-48). The first Monte Carlo batch or case
  of a session imported pandas on the GUI thread (about 280 ms). The
  batch's or the case's worker now imports it with `FIRST_IMPORTS`
  held. The GUI thread's part of the first start is under 1 ms.
- **"Slot '...::' not found"** (K-44). The garbage collector could free
  a list or a tab page before the widget that held it. The last signal
  of the list or the tab then went to a widget that was half gone.
  These signals now use weak-reference connections and reach a widget
  only while it is alive.
- **CI downloads tried again.** Each download of reference data in CI
  makes up to four attempts, a minute apart. The SIL stress workflow
  uses CI's software graphics set-up. The app is unchanged.

No file format changed. `git diff 1b4060c` (the 2.14.0 tag) shows no
change in `schema/`, the templates, the golden files, `tests/data/` or
`packaging/`; in the package only `gui/` changed. The scenario file is
still at schema version 6, so 2.14.0 and 2.14.1 save and open the same
files. The bundled CelesTrak space weather is 2.13.0's (K-13, not
refreshed: CelesTrak reset the connection).

Release pull request #311
was merged as `caabf11`. The tag workflow tagged it at 01:29:52 UTC.
The release workflow published the release with its eleven files 51
minutes after the tag (HISTORY.md, "Release 2.14.1 published").

### Release 2.14.0

2.14.0 is a minor release: it adds features and
an optional scenario field. It holds Monte Carlo phase A
(`docs/developer/monte-carlo-plan.md`), the plan (#305) and the 2.13.1
publication record (#304):
- **Outcomes per run** (#306, plan item A1). Each successful run keeps
  its Overview figures:
  - run length, orbital period, lowest and highest altitude;
  - delta-V, propellant used, mean semi-major axis change;
  - lowest link margin, lowest battery charge;
  - passes, contact time, eclipses, eclipse time and data downlinked.

  The Runs table, its CSV and the command line show them.
- **Requirements** (#306, A2). The scenario's `monte_carlo.requirements`
  limits one outcome per requirement, with a confidence that the user
  sets (no default) and an optional allowed probability. The batch
  counts the runs that do not meet it (k of N) and gives the one-sided
  Clopper-Pearson upper bound. Results › Monte Carlo › Requirements and
  `monte-carlo` show them; `monte-carlo` exits with status 5 when a
  requirement is not shown met.
- **Draws of crashed runs** (#306, A4). The Runs table lists a crashed
  run with its drawn values and the status "crashed".
- **One case run again** (#307, A3). Run This Case (Results › Monte
  Carlo › Runs), `monte-carlo --case N` and `api.monte_carlo_case` run a
  case again with its draws and seeds. A case is refused when the
  scenario or a reference data file changed since the batch. Each case
  of a batch now gets the data folders of the process that started the
  batch (MC-19).

The scenario file moves to schema version 6 (K-47). 2.14.0 opens every
older file. 2.13.1 and earlier refuse every file that 2.14.0 saves, by
its version. The batch summary stays at format 1 with optional keys.

No computed result changed: the golden files are byte-identical, and
the 36 templates changed only in their version line
(`docs/changes.md`, 2026-11-21). The bundled CelesTrak space weather is
2.13.0's (observations to 2026-11-18; K-13, not refreshed: CelesTrak
reset the connection). By the owner's decision of 2026-11-19, the
release pull request may be merged with CI's "Windows (MAX Python)" job
red. This applies only to the Basilisk framework test `LambertInputValidation`
(K-45). Basilisk is unchanged. Outside `SpaceMissionStudio/` only the
front-page `README.md`'s SpaceMissionStudio part changed (section 4).

The release pull request (#308) was merged at 18:34 UTC on 2026-11-22.
As the owner asked, the assistant tagged and published it with the tag
workflow.
- CI ("SpaceMissionStudio") on `develop`'s head `1b4060c`, the merge of
  #308 ([run 45055869064](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/45055869064)), first failed before any
  test: the ITU server answered HTTP 404 for the ITU-R P.676-13 data
  file that CI downloads. The same URL answered 200 (44 100 bytes) a
  few minutes later. The one re-run of the failed jobs passed.
- The tag workflow ([run 45061002580](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/45061002580)), started at
  19:29 UTC with publish on, ran the release check on `1b4060c` and
  passed.
- The tag workflow (github-actions) tagged `spacemissionstudio-v2.14.0` (annotated, not signed,
  D-13) at 19:30 UTC, on commit `1b4060c` (`1b4060c9eedfd9029d0e08e2a33ede0ee36a8792`).
  The release workflow published the GitHub release "SpaceMissionStudio 2.14.0" at
  20:07:07 UTC, after it had counted its eleven files attached
  (<https://github.com/0h3xn4/basilisk_space-mission-studio/releases/tag/spacemissionstudio-v2.14.0>). Its notes are written from the
  CHANGELOG. It was never public without its files.
- Its eleven files were built, installed, checked and attached by the release workflow ([run 45061087902](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/45061087902)). GitHub's SHA-256 digests:

  | File | Size (bytes) | SHA-256 |
  |---|---|---|
  | `.deb` `spacemissionstudio_2.14.0_amd64.deb` | 441 222 632 | `0a4f5edd...cf56` |
  | setup program `spacemissionstudio-2.14.0-setup.exe` | 387 036 160 | `10ee7947...c1bd` |
  | wheel | 9 058 206 | `ce2cdcba...f044` |
  | sdist | 9 364 823 | `23412702...57ac` |
  | the `.deb`'s bill of materials `spacemissionstudio_2.14.0_amd64.cdx.json` | 35 359 | `d2d12f04...fa49` |
  | the setup program's `spacemissionstudio-2.14.0-setup.cdx.json` | 36 459 | `e9368de5...e8e1` |
  | `SHA256SUMS-linux` | – | `28e9c00d...675c` |
  | `SHA256SUMS-windows` | – | `5a45de53...a7a3` |
  | the LGPL sources, the same as 2.13.1's: `qt-everywhere-src-6.11.2.tar.xz` | 1 019 661 552 | `6dcfbca2...6f33` |
  | `pyside-setup-everywhere-src-6.11.2.tar.xz` | 18 053 248 | `cba47efb...fdf8` |
  | `SHA256SUMS-sources` | – | `1301daba...e6f6` |

  Every file's digest equals its checksum in `SHA256SUMS-*`. The `.deb`'s and the setup program's also equal those in the release notes. The wheel, the sdist and both bills of materials, downloaded from the release, give the same digests.

### Release 2.13.1

Published 2026-11-20 (16:50 UTC).
2.13.1 is a patch release. It holds three fixes
and the 2.13.0 publication record (#299):
- **Background-thread crashes** (#302, K-44, partly fixed). Python's
  garbage collector ran in worker threads and destroyed widgets of the
  GUI thread there. Garbage is now collected on the GUI thread only
  (`gui/background_threads.py`). The start-up warm-ups and a run's first
  import of the engine hold one lock. Two more event filters keep no
  Python attribute. Two faults of K-44 were not reproduced and have no
  cause yet.
- **Plot items** (#301, K-46). The event bands, the mode lines and three
  kinds of Timeline events are neutral grey, not series colours or the
  accent. A nearly constant series gets short tick labels. A wheel's
  line carries the wheel's name from the scenario.
- **Small window fixes** (#300, K-46). Run › Thermal › Notes writes
  three significant figures. Budgets › Power and the thermal sweep table
  fit at 1280 px, also with the Inspector open. Home writes "–" for
  "--" in template descriptions. The heater energy reads "Wh".

No interface changed (ICD). `schema/`, the templates, the golden files
and the packaging are unchanged since 2.13.0. The only change outside
`gui/` is `engine/series_names.device_column_labels`, a map of wheel
names for the window; the series, the CSV columns and the exported files
keep `wheel_N`.

The bundled CelesTrak space weather is 2.13.0's
(observations to 2026-11-18; K-13, not refreshed). K-46 is closed, and
K-44 is partly fixed. By the owner's decision of 2026-11-19, the
release pull request may be merged with CI's "Windows (MAX Python)" job
red. This applies only to the Basilisk framework test `LambertInputValidation`
(K-45). Basilisk is unchanged. Outside `SpaceMissionStudio/` only the
front-page `README.md`'s SpaceMissionStudio part changed (section 4).

The release pull request (#303) was merged at 14:50 UTC on 2026-11-20,
after #300 to #302. As the owner asked, the assistant tagged and
published it with the tag workflow.
- On #300, Windows CI first failed two of its own layout tests (the
  Power table did not fit with Windows' wider text). A follow-up commit
  fixed them. Then one Windows timing test failed once, on code that
  #300 does not change: moving the 3D view to its own window took 52 ms
  against a 50 ms limit. The one re-run passed.
- CI ("SpaceMissionStudio") passed on `develop`'s head `a9af24e`, the
  merge of #303 ([run 44757407951](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/44757407951)). The tag workflow
  ([run 44768019598](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/44768019598)), started at 15:54 UTC with publish
  on, ran the release check on `a9af24e` and passed.
- The tag workflow (github-actions) tagged `spacemissionstudio-v2.13.1` (annotated, not signed,
  D-13) at 15:55 UTC, on commit `a9af24e` (`a9af24edc0dc96f94824a592d86a39d7308d5d7a`).
  The release workflow published the GitHub release "SpaceMissionStudio 2.13.1" at
  16:50:10 UTC, after it had counted its eleven files attached
  (<https://github.com/0h3xn4/basilisk_space-mission-studio/releases/tag/spacemissionstudio-v2.13.1>). Its notes are written from the
  CHANGELOG. It was never public without its files.
- Its eleven files were built, installed, checked and attached by the release workflow ([run 44768147987](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/44768147987)). GitHub's SHA-256 digests:

  | File | Size (bytes) | SHA-256 |
  |---|---|---|
  | `.deb` `spacemissionstudio_2.13.1_amd64.deb` | 440 952 896 | `555d775c...606a` |
  | setup program `spacemissionstudio-2.13.1-setup.exe` | 386 996 869 | `87306e25...b04f` |
  | wheel | 9 031 295 | `4da7229c...0632` |
  | sdist | 9 324 195 | `197d61a7...54fe` |
  | the `.deb`'s bill of materials `spacemissionstudio_2.13.1_amd64.cdx.json` | 35 359 | `1ed64958...98da` |
  | the setup program's `spacemissionstudio-2.13.1-setup.cdx.json` | 36 459 | `0e3509ed...e011` |
  | `SHA256SUMS-linux` | – | `19ed2271...704e` |
  | `SHA256SUMS-windows` | – | `16c55dd4...8fa4` |
  | the LGPL sources, the same as 2.13.0's: `qt-everywhere-src-6.11.2.tar.xz` | 1 019 661 552 | `6dcfbca2...6f33` |
  | `pyside-setup-everywhere-src-6.11.2.tar.xz` | 18 053 248 | `cba47efb...fdf8` |
  | `SHA256SUMS-sources` | – | `1301daba...e6f6` |

  Every file's digest equals its checksum in `SHA256SUMS-*`. The `.deb`'s and the setup program's also equal those in the release notes. The wheel, the sdist and both bills of materials, downloaded from the release, give the same digests.

### Release 2.13.0

Published 2026-11-20 (02:02 UTC): the UI audit's batches B2 to B12 (#285
to #295), with the 2.12.0 publication recorded.
- Each view has one primary action, the top bar's Run. It is off with
  its reason when no run can start (B2, #286).
- Every empty view, list and panel says what it waits for, with the
  action that fills it (B3, #285).
- Lists and fields show labels, not codes; the scenario file keeps the
  codes (B4, #288).
- Several values of one thing are a value sheet, with a unit per row
  (B5, #287).
- Every page has one form grid and a 16 px inset (B6, #289).
- The Settings page has real controls and a keyboard table (B7, #290).
- The top bar spans the window, the Inspector starts closed below
  1440 px, and the toasts cover no control (B8, #291).
- Every table has one style (B9, #292).
- The first six plot colours differ clearly in both themes, also with a
  colour-vision deficiency. The display units cover body rates,
  gyroscopes and wheel speeds (B10, #293).
- The thermal page has one Save..., a findings chip, status words and
  named study parameters (B11, #295). Its CI follow-up: the page's
  least width and the toast follower.
- Home's cards, the command palette, the run pages, Run › Log, About and
  the confirmations are reworked (B12, #294).

No interface changed (ICD):
- `schema/` changed only in two comments and their field help;
- the templates did not change;
- 2.12.0 and 2.13.0 save the 36 templates and a file with a `budgets`
  section byte for byte the same; each opens all 37 files of the other.

The golden outputs of the 36 templates are unchanged. The bundled
CelesTrak space weather was refreshed (observations to 2026-11-18;
K-13). Known limits added: K-44 to K-46.

By the owner's decision of 2026-11-19, the release pull request is
merged with CI's "Windows (MAX Python)" job red. It is a Basilisk
framework job, and one framework test fails with MSVC 19.52 (K-45).
Basilisk is unchanged; outside `SpaceMissionStudio/` only the
front-page `README.md`'s SpaceMissionStudio part changed (section 4).

The release pull request (#296) was merged at 20:10 UTC on 2026-11-19.
As the owner asked, the assistant tagged and published it with the tag
workflow.
- The first tag run ([run 44605951583](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/44605951583)) stopped at its
  release check because CI on `develop`'s merge commit `88ac9e01d9` was
  still running; nothing was tagged.
- CI on `88ac9e01d9` then failed one Windows test twice (the one re-run
  included): `test_breakout.py::test_detach_and_attach_take_under_50_ms_on_the_gui_thread`.
  `windowHandle()` returned a stale `QWidgetItem` wrapper in place of
  the new `QWindow`. #297 fixed the cause (layout items read through
  helpers that release their wrappers; K-44) before any tag. On #297,
  one run's Windows job failed once with an access violation in a fresh
  process that builds a plotly figure (`test_the_figure_warm_up_loads_what_the_first_plot_needs`);
  that code path is not changed by #297, the other run on the same
  commit passed, and the one re-run passed (K-44). #297 was merged at
  23:32 UTC with every check green.
- #297 was merged after midnight UTC. The release check needs the
  CHANGELOG section dated the day of the tag: #298 dated the heading
  2026-11-20 and nothing else. It was merged at 01:20 UTC.
- CI ("SpaceMissionStudio") passed on `develop`'s head `c3eeb85`, the
  merge of #298 ([run 44652910748](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/44652910748)); the full suite had
  passed on `feb4880`, the merge of #297, which has the same code
  ([run 44638510711](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/44638510711)). The tag workflow
  ([run 44653376716](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/44653376716)), started at 01:24 UTC with publish
  on, ran the release check on `c3eeb85` and passed.
- The tag workflow (github-actions) tagged `spacemissionstudio-v2.13.0` (annotated, not signed,
  D-13) at 01:25 UTC, on commit `c3eeb85` (`c3eeb852f6a9cae50e9e01508f7e9e9f916aaf7e`).
  The release workflow published the GitHub release "SpaceMissionStudio 2.13.0" at
  02:02:31 UTC, after it had counted its eleven files attached
  (<https://github.com/0h3xn4/basilisk_space-mission-studio/releases/tag/spacemissionstudio-v2.13.0>). Its notes are written from the
  CHANGELOG. It was never public without its files.
- Its eleven files were built, installed, checked and attached by the release workflow ([run 44653476286](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/44653476286)). GitHub's SHA-256 digests:

  | File | Size (bytes) | SHA-256 |
  |---|---|---|
  | `.deb` `spacemissionstudio_2.13.0_amd64.deb` | 441 084 916 | `421431fe...c43f` |
  | setup program `spacemissionstudio-2.13.0-setup.exe` | 386 995 821 | `b206d5ec...e4f3` |
  | wheel | 9 025 467 | `1062792c...ddb9` |
  | sdist | 9 319 691 | `adb1f8cb...581e` |
  | the `.deb`'s bill of materials `spacemissionstudio_2.13.0_amd64.cdx.json` | 35 359 | `9a79bcce...d8ec` |
  | the setup program's `spacemissionstudio-2.13.0-setup.cdx.json` | 36 459 | `7c1442da...9d93` |
  | `SHA256SUMS-linux` | – | `6bf5ad46...63eb` |
  | `SHA256SUMS-windows` | – | `78597cee...e7da` |
  | the LGPL sources, the same as 2.12.0's: `qt-everywhere-src-6.11.2.tar.xz` | 1 019 661 552 | `6dcfbca2...6f33` |
  | `pyside-setup-everywhere-src-6.11.2.tar.xz` | 18 053 248 | `cba47efb...fdf8` |
  | `SHA256SUMS-sources` | – | `1301daba...e6f6` |

  The `.deb`'s, the setup program's and the LGPL sources' digests equal the checksums in `SHA256SUMS-*`. The `.deb`'s and the setup program's also equal those in the release notes. The wheel, the sdist and both bills of materials, downloaded from the release, pass `sha256sum -c`.

### Release 2.12.0

Published 2026-11-18 (09:01 UTC): the
2.12.0 windows and views
(`docs/developer/windows-views-design.md`), with the 2.11.0 publication
recorded (#279).
- **Own windows** (#281; decision "Breakout windows", B-26). Results ›
  3D View, Run › Thermal and the Budgets area can each open in a window
  of their own and come back. The view is the same live widget, so the
  run, the camera, the playback and a live run stay. `Ctrl+Shift+D`,
  **View › Own Windows** and the palette move it. Each window keeps its
  size and place.
- The 3D View recovers a lost WebGL context.
- **Ground tracks and stations** (#282; decision "Ground tracks,
  stations and the live map"). The globe shows the ground track by
  default, solid where flown and dashed ahead. It shows each ground
  station as a glyph with its name and a visibility ring per spacecraft.
- **The live 2D map** (Globe | Map | Both) shows the tracks and the
  stations with their lines of sight and visibility circles (SMAD 5.2).
  It also shows the night side and a grid. It has its own window. A live run is
  extended in a worker.
- **Run › Thermal** is a set of tabs whose plots keep their aspect
  ratio. Each part on the 3D View can take its thermal node's
  temperature as a solved run plays back (#278; T-40 to T-42).
- Every dialog fits a 1280 x 720 screen (#283, UI audit batch B1).
- **The app icon** is a mission scene on a plate, visible on dark and
  light panels. It comes at every hicolor size, as an SVG and as a
  Windows `.ico`. The `.deb` carries AppStream metadata (#276, #280).

No interface changed (ICD):
- the scenario file is still at schema version 5;
- `schema/` is unchanged since 2.11.0;
- 2.11.0 and 2.12.0 save the 36 templates and a file with a `budgets`
  section byte for byte the same; each opens all 37 files of the other.

The golden outputs of the 36 templates are unchanged, and the thermal
plot files are the same byte for byte. The bundled CelesTrak space
weather is 2.8.0's (K-13: not refreshed). Known limits added: K-40 to
K-43. Basilisk is unchanged. Outside `SpaceMissionStudio/` only these
changed (section 4): SpaceMissionStudio's own workflows,
`.claude/settings.json` and the front-page `README.md`'s
SpaceMissionStudio part.

The release pull request (#284) was merged at 07:39 UTC. As the owner
asked, the assistant tagged and published it with the tag workflow.
- CI on the release pull request first failed one test on its first
  commit `24b402f`. One move of the Budgets area into its own window took
  60 ms in the Linux job (the limit is 50 ms). The cause: a full
  garbage collection fell in it.

  The second commit `044c1d8` changes the timing test. Before the moves,
  the test takes the objects that exist out of the full collections. The
  app does the same after start-up.

  The limits are unchanged (`docs/ui/TEST_CHANGES.md`). CI then passed
  on every check.
- CI ("SpaceMissionStudio") passed on `develop`'s head `2718e78`, the
  merge of #284, at 08:11 UTC ([run 44260636345](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/44260636345)). The tag
  workflow ([run 44265090291](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/44265090291)), started at 08:13:04 UTC with publish
  on, ran the release check on that commit and passed.
- The tag workflow (github-actions) tagged `spacemissionstudio-v2.12.0` (annotated, not signed,
  D-13) at 08:14 UTC, on commit `2718e78` (`2718e7807439f2338a4eecd971268b8b7afa19f6`), the
  merge of #284 into `develop`.
  The release workflow published the GitHub release "SpaceMissionStudio 2.12.0" at
  09:01:35 UTC, after it had counted its eleven files attached
  (<https://github.com/0h3xn4/basilisk_space-mission-studio/releases/tag/spacemissionstudio-v2.12.0>). Its notes are written from the
  CHANGELOG. It was never public without its files.
- Its eleven files were built, installed, checked and attached by the release workflow ([run 44265254780](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/44265254780)) at 09:01. GitHub's SHA-256 digests:

  | File | Size (bytes) | SHA-256 |
  |---|---|---|
  | `.deb` `spacemissionstudio_2.12.0_amd64.deb` | 440 688 084 | `c3a41f58...ef5e` |
  | setup program `spacemissionstudio-2.12.0-setup.exe` | 386 952 305 | `df4bb857...d166` |
  | wheel | 8 943 641 | `95c90fcd...dcc1` |
  | sdist | 9 231 488 | `b560e5c3...617c` |
  | the `.deb`'s bill of materials `spacemissionstudio_2.12.0_amd64.cdx.json` | 35 359 | `9eb877b3...4fa7` |
  | the setup program's `spacemissionstudio-2.12.0-setup.cdx.json` | 36 459 | `927642db...9329` |
  | `SHA256SUMS-linux` | – | `4db15a94...ae9f` |
  | `SHA256SUMS-windows` | – | `1f7f4922...480b` |
  | the LGPL sources, the same as 2.11.0's: `qt-everywhere-src-6.11.2.tar.xz` | 1 019 661 552 | `6dcfbca2...6f33` |
  | `pyside-setup-everywhere-src-6.11.2.tar.xz` | 18 053 248 | `cba47efb...fdf8` |
  | `SHA256SUMS-sources` | – | `1301daba...e6f6` |

  The `.deb`'s, the setup program's and the LGPL sources' digests equal the checksums in `SHA256SUMS-*`. The `.deb`'s and the setup program's also equal those in the release notes. The wheel, the sdist and both bills of materials, downloaded from the release, pass `sha256sum -c`.

### Release 2.11.0

Published 2026-11-17 (17:54 UTC): phase 1 of the System Budget Studio
merge. It holds the equipment list and the static power budget (#273,
SRS-F-31) and the Budgets area in the window (#274). It also holds the
merge plan (#270), phase 0 (#272) and the 2.10.0 publication record
(#271).
- **Schema:** the scenario file is at schema version 5 (decision B-01);
  the migration from 4 only sets the version.
- **The budgets section:** each spacecraft can carry a `budgets` section
  with its own version. It has:
  - an equipment list with a sourced mass and sourced powers per power
    mode;
  - system modes;
  - power margins per maturity category, a system margin;
  - a converter efficiency per bus and a distribution loss.
- **Placeholders:** a number can be a placeholder ("TBD"). Every result
  that needs it is then unknown, never zero (B-04).
- **The static power budget** per system mode, per subsystem and per bus
  is System Budget Studio's calculation (its D-040). It is ported with
  its 17 reference cases and their numbers at 1e-12.
- The equipment list adds lines to the mass budget. Five `budget.*`
  findings report what the section leaves unknown.
- `idm-import --budgets` fills the section from an IDM-CIC model.
- **New interfaces** (ICD): the section, the import record target
  `budgets`, the `budgets` command and `api.power_budget`.
- **The Budgets area** of the window (`Ctrl+5`) has the pages Equipment,
  Power, Mass and Propellant (the former Run › Budget). Timeline and
  Reports move to `Ctrl+6` and `Ctrl+7`. The navigation rail shows only
  its icons when the window is short (B-19).
- The run does not use the section yet (phase 2; K-39).

The golden outputs of the 36 templates are unchanged, and the templates
change only in their `schema_version` line. 2.10.0 and earlier refuse
every file 2.11.0 saves, by its version (K-38). 2.11.0 opens every
earlier file. The bundled CelesTrak space weather is 2.8.0's (K-13:
CelesTrak reset the connection). Basilisk is unchanged. Nothing outside
`SpaceMissionStudio/` changed but the front-page `README.md`'s
SpaceMissionStudio part.

The release pull request (#275) was merged at 16:13 UTC. At the owner's
request the assistant tagged and published it with the tag workflow.
- The first tag workflow run
  ([run 44123360812](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/44123360812)), started at
  16:13:52 UTC, stopped at the release check. CI had not yet finished on
  the merge commit ("CI has not passed on this commit"). Every other
  check passed. It tagged nothing.
- CI ("SpaceMissionStudio") passed on `develop`'s head `d387dc5` at
  17:02 UTC ([run 44123329286](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/44123329286)). The tag
  workflow ([run 44133160433](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/44133160433)), started at
  17:05:47 UTC with publish on, ran the release check on that commit and
  passed.
- The tag workflow (github-actions) tagged `spacemissionstudio-v2.11.0` (annotated, not signed,
  D-13) at 17:06 UTC, on commit `d387dc5` (`d387dc547a472c95b22a9645cdd3ce95e3f43740`), the
  merge of #275 into `develop`.
  The release workflow published the GitHub release "SpaceMissionStudio 2.11.0" at
  17:54:47 UTC, after it had counted its eleven files attached
  (<https://github.com/0h3xn4/basilisk_space-mission-studio/releases/tag/spacemissionstudio-v2.11.0>). Its notes are written from the
  CHANGELOG. It was never public without its files.
- Its eleven files were built, installed, checked and attached by the release workflow ([run 44133393083](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/44133393083)) at 17:54. GitHub's SHA-256 digests:

  | File | Size (bytes) | SHA-256 |
  |---|---|---|
  | `.deb` `spacemissionstudio_2.11.0_amd64.deb` | 440 286 236 | `26991a79...a160` |
  | setup program `spacemissionstudio-2.11.0-setup.exe` | 386 388 046 | `6d5a0f54...a0b6` |
  | wheel | 8 886 880 | `acf3201e...3f37` |
  | sdist | 9 172 698 | `1983a04e...c893` |
  | the `.deb`'s bill of materials `spacemissionstudio_2.11.0_amd64.cdx.json` | 35 359 | `35b1cc2f...933f` |
  | the setup program's `spacemissionstudio-2.11.0-setup.cdx.json` | 36 459 | `9a92f880...8fa2` |
  | `SHA256SUMS-linux` | – | `abdbead3...4776` |
  | `SHA256SUMS-windows` | – | `de0afd72...8b87` |
  | the LGPL sources, the same as 2.10.0's: `qt-everywhere-src-6.11.2.tar.xz` | 1 019 661 552 | `6dcfbca2...6f33` |
  | `pyside-setup-everywhere-src-6.11.2.tar.xz` | 18 053 248 | `cba47efb...fdf8` |
  | `SHA256SUMS-sources` | – | `1301daba...e6f6` |

  The `.deb`'s, the setup program's and the LGPL sources' digests equal the checksums in `SHA256SUMS-*` and in the release notes. The wheel, the sdist and both bills of materials, downloaded from the release, pass `sha256sum -c`.

### Release 2.10.0

Published 2026-11-17 (10:37 UTC): mission operations planning (#268,
SRS-F-30), with the upstream Basilisk sync (#258) and the 2.9.0
publication recorded (#267).
- **The operations section:** a scenario can carry an optional
  `operations` section (schema version still 4). It has:
  - targets as points or polygons (also from CSV or GeoJSON);
  - activity types, requests;
  - station masks, capacity and outages;
  - each spacecraft's limits.
- **The planner** takes its geometry from a run, an orbit-only Basilisk
  propagation or an analytic model. It finds the target windows, passes
  and eclipses. It schedules a horizon with a deterministic, seeded
  scheduler (decisions O-10 to O-13). The scheduler respects:
  - slews from the attitude controller;
  - battery and memory sample by sample;
  - per-orbit and per-day limits;
  - station capacity and contention;
  - locked activities.

  It gives a reason for every request not placed.
- **The plan in the run:** two of SpaceMissionStudio's own `SysModel`s,
  `PlanWriter` and `PlanArbitrator`, fly the plan inside the run. The
  flight is compared with the plan (O-14, O-19, O-25, O-26).
- **Products:** the plan is exported as operations products with
  provenance. They are: passes as CSV and iCalendar, activities, a
  command schedule, pointing predictions, OEM and AEM 2.0, a report.
- What-if events, replanning, a seeded robustness batch and plan
  comparison complete it.
- **New interfaces** (ICD): **Run › Plan**, the `plan` command and the
  API's `plan_*` functions.
- Templates 35 and 36 show it.

The golden outputs of the 34 earlier templates are unchanged. 2.9.0
opens the files 2.10.0 saves, except those with an `operations`
section, which it refuses by name (K-36). The bundled CelesTrak space
weather is 2.8.0's (K-13: CelesTrak reset the connection).

The feature changed nothing in Basilisk and nothing outside
`SpaceMissionStudio/` but the front-page `README.md`'s
SpaceMissionStudio part. The upstream sync (#258) brought upstream
Basilisk's `develop` into the repository, which the installers do not
use (section 4).

The release pull request (#269) was merged once CI was green. At the owner's request the assistant tagged and published it with
the tag workflow.
- CI ("SpaceMissionStudio") passed on `develop`'s head `b074260` at
  09:56 UTC ([run 44054252128](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/44054252128)). The tag
  workflow ([run 44060467004](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/44060467004)), started at
  09:58 UTC with publish on, ran the release check on that commit and
  passed.
- The tag workflow (github-actions) tagged `spacemissionstudio-v2.10.0` (annotated, not signed,
  D-13) at 09:59 UTC, on commit `b074260` (`b074260f6b05f1b4f176ec1c7960857d35e05e0f`), the
  merge of #269 into `develop`.
  The release workflow published the GitHub release "SpaceMissionStudio 2.10.0" at
  10:37:39 UTC, after it had counted its eleven files attached
  (<https://github.com/0h3xn4/basilisk_space-mission-studio/releases/tag/spacemissionstudio-v2.10.0>). Its notes are written from the
  CHANGELOG. It was never public without its files.
- Its eleven files were built, installed, checked and attached by the release workflow ([run 44060591211](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/44060591211)) at 10:37. GitHub's SHA-256 digests:

  | File | Size (bytes) | SHA-256 |
  |---|---|---|
  | `.deb` `spacemissionstudio_2.10.0_amd64.deb` | 440 095 796 | `7bedbeee...8c2d` |
  | setup program `spacemissionstudio-2.10.0-setup.exe` | 386 352 223 | `dd882645...ec9f` |
  | wheel | 8 848 074 | `8a6098ad...0c58` |
  | sdist | 9 117 174 | `2fc5ce94...bf7a` |
  | the `.deb`'s bill of materials `spacemissionstudio_2.10.0_amd64.cdx.json` | 35 359 | `37e049a1...df17` |
  | the setup program's `spacemissionstudio-2.10.0-setup.cdx.json` | 36 459 | `feab839c...fd9b` |
  | `SHA256SUMS-linux` | – | `e9a9925e...2d53` |
  | `SHA256SUMS-windows` | – | `4ed9fd82...99b2` |
  | the LGPL sources, the same as 2.9.0's: `qt-everywhere-src-6.11.2.tar.xz` | 1 019 661 552 | `6dcfbca2...6f33` |
  | `pyside-setup-everywhere-src-6.11.2.tar.xz` | 18 053 248 | `cba47efb...fdf8` |
  | `SHA256SUMS-sources` | – | `1301daba...e6f6` |

  The `.deb`'s and the setup program's digests equal the checksums in the release notes.

### Release 2.9.0

Published 2026-11-16 (19:03 UTC): spacecraft thermal analysis (#265,
SRS-F-29), with NASA MSFC's November 2026 solar-cycle prediction (#264,
K-33 closed) and the 2.8.0 publication recorded (#263).
- **The model:** a spacecraft with a 3D model can carry a
  lumped-parameter thermal model (the optional `thermal` section; schema
  version still 4). It is generated from its parts and refined in the 3D
  model editor.
- **The solution:** after a run, **Run › Thermal** solves it on the
  run's orbit, attitude and eclipses. It uses NASA's nominal, hot and
  cold cases (NASA/TM-2001-211221) or the user's. Basilisk's `albedo`
  module runs stand-alone through its public interface.
- **The results:** temperatures against limits, heat flows, heaters,
  radiators, limit events and checks, exported with provenance.
- **Studies:** sweeps, a one-at-a-time sensitivity and a seeded thermal
  Monte Carlo run on the same fluxes.
- The 3D model can be coloured by temperature. Flexible solar arrays are
  nodes that turn with the recorded hinge angle. Specific heat and
  conductivity can follow tables.
- Templates 33 and 34 show it. The material library gained 26 coatings
  from NASA RP-1121.
- **New interfaces** (ICD): the thermal record, the `thermal` command
  and a Monte Carlo summary of kind `thermal`.

The golden outputs changed since 2.8.0 only through two causes:
- the MSFC prediction (lifetimes, and runs that start after CelesTrak's
  forecast, by millimetres);
- the two new templates.

2.8.0 opens the files 2.9.0 saves, except those with a thermal model,
which it refuses by name. The bundled CelesTrak space weather is 2.8.0's
(K-13: CelesTrak refused the connection). Basilisk is unchanged.
Nothing outside `SpaceMissionStudio/` changed but the front-page
`README.md`'s SpaceMissionStudio part.

The release pull request (#266) was merged once CI was green. Its first
run found template 27's wheel speeds 1.04e-6 of their scale off, fixed
by a named tolerance (HISTORY). At the owner's request the assistant tagged
and published it with the tag workflow.
- CI ("SpaceMissionStudio") passed on `develop`'s head `8646823` at
  18:16 UTC ([run 43921940617](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/43921940617)). The tag
  workflow ([run 43930553885](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/43930553885)), started at
  18:36 UTC with publish on, ran the release check on that commit and
  passed.
- The tag workflow (github-actions) tagged `spacemissionstudio-v2.9.0` (annotated, not signed,
  D-13) at 18:37:03 UTC, on commit `8646823` (`86468233e3d83c7e6564f09b4b60113f8893b3c0`), the
  merge of #266 into `develop`.
  The release workflow published the GitHub release "SpaceMissionStudio 2.9.0" at
  19:03:35 UTC, after it had counted its eleven files attached
  (<https://github.com/0h3xn4/basilisk_space-mission-studio/releases/tag/spacemissionstudio-v2.9.0>). Its notes are written from the
  CHANGELOG. It was never public without its files.
- Its eleven files were built, installed, checked and attached by the release workflow ([run 43930715195](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/43930715195)) at 19:03. GitHub's SHA-256 digests:

  | File | Size (bytes) | SHA-256 |
  |---|---|---|
  | `.deb` `spacemissionstudio_2.9.0_amd64.deb` | 439 908 004 | `b39e0f90...d281` |
  | setup program `spacemissionstudio-2.9.0-setup.exe` | 385 992 328 | `9f03cd5a...c869` |
  | wheel | 8 730 400 | `cd1f0d47...7128` |
  | sdist | 8 994 245 | `8f2ce5a5...c76f` |
  | the `.deb`'s bill of materials `spacemissionstudio_2.9.0_amd64.cdx.json` | 35 354 | `a86d8354...4b4e` |
  | the setup program's `spacemissionstudio-2.9.0-setup.cdx.json` | 36 454 | `4cf33e6c...6dab` |
  | `SHA256SUMS-linux` | – | `a9347678...5270` |
  | `SHA256SUMS-windows` | – | `19f30124...751f` |
  | the LGPL sources, the same as 2.8.0's: `qt-everywhere-src-6.11.2.tar.xz` | 1 019 661 552 | `6dcfbca2...6f33` |
  | `pyside-setup-everywhere-src-6.11.2.tar.xz` | 18 053 248 | `cba47efb...fdf8` |
  | `SHA256SUMS-sources` | – | `1301daba...e6f6` |

  The `.deb`'s and the setup program's digests equal the checksums in the release notes.

### Release 2.8.0

Published 2026-11-16 (00:35 UTC): a calmer interface that is easier to
read, with what the tool computes unchanged.
- #257: the menu bar (File, Edit, View, Go, Run, Tools, Help) built
  from the action registry; drop-down lists that open below their field
  and filter a long list; dialogs that grow to fit their wrapped text;
  values as sheets and tables in the 3D model editor and the orbit-type
  switch; the optional reference files shown as "not downloaded" rather
  than missing; plots that fill their grid, and the Results
  buttons in one row.
- #259: Home's cards and details folded; the side panels put aside on
  Home; a status bar that shows only what needs attention; the plot list
  in levels; grouped 3D View notes; the relative orbital elements named
  by their effect.
- #261: notes, warnings and findings as lists, and the remaining
  sentences of numbers as sheets on every page.

With them:
- the release check and tag workflows (#255);
- the compliance lists pointing to ECSS clauses instead of quoting them
  (#254);
- the 2.7.0 publication recorded (#253);
- private vulnerability reporting on (#256);
- tornado 6.6.1 and two pillow advisories accepted (#260, K-25);
- the documentation's screenshots retaken.

No golden file, template, scenario field, command or exit status
changed (schema version 4). Every template's outputs are as in 2.7.0,
and 2.7.0 opens the files 2.8.0 saves. The bundled CelesTrak space
weather was refreshed (observations to 2026-11-14; K-13). NASA MSFC's
November 2026 prediction is still not adopted (K-33).

The release pull request (#262) was merged once CI was green. At the
owner's request the assistant tagged and published it with the tag
workflow. It was the first release made that way: the environment cannot
push tags, but can start a workflow.
- CI ("SpaceMissionStudio") passed on `develop`'s head `db58ba6` at
  23:16 UTC on 2026-11-15. The tag workflow
  ([run 43778375893](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/43778375893)), started at 00:06 UTC
  on 2026-11-16 with publish on, ran the release check on that commit
  and passed. The check found: CI passed on it, the CHANGELOG dated
  2026-11-16, nothing under Unreleased, the tag new, pip-audit with no
  advisory not accepted.
- The tag workflow (github-actions) tagged `spacemissionstudio-v2.8.0` (annotated, not signed,
  D-13) at 00:07:05 UTC, on commit `db58ba6` (`db58ba665d6c97cb8ccd945e822cf72fe1731406`), the
  merge of #262 into `develop`.
  The release workflow published the GitHub release "SpaceMissionStudio 2.8.0" at
  00:35:50 UTC, after it had counted its eleven files attached
  (<https://github.com/0h3xn4/basilisk_space-mission-studio/releases/tag/spacemissionstudio-v2.8.0>). Its notes are written from the
  CHANGELOG. It was never public without its files.
- Its eleven files were built, installed, checked and attached by the release workflow ([run 43778461245](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/43778461245)) at 00:35. GitHub's SHA-256 digests:

  | File | Size (bytes) | SHA-256 |
  |---|---|---|
  | `.deb` `spacemissionstudio_2.8.0_amd64.deb` | 439 911 352 | `b96388d8...d44f` |
  | setup program `spacemissionstudio-2.8.0-setup.exe` | 385 849 282 | `0ee31cf9...5e5c` |
  | wheel | 8 633 311 | `1c85b074...0f55` |
  | sdist | 8 888 369 | `e23e0b0a...bea7` |
  | the `.deb`'s bill of materials `spacemissionstudio_2.8.0_amd64.cdx.json` | 35 354 | `36393ff6...631a` |
  | the setup program's `spacemissionstudio-2.8.0-setup.cdx.json` | 36 454 | `b281d693...f687` |
  | `SHA256SUMS-linux` | – | `d0666fcd...4735` |
  | `SHA256SUMS-windows` | – | `65b35670...a0b1` |
  | the LGPL sources, the same as 2.7.0's: `qt-everywhere-src-6.11.2.tar.xz` | 1 019 661 552 | `6dcfbca2...6f33` |
  | `pyside-setup-everywhere-src-6.11.2.tar.xz` | 18 053 248 | `cba47efb...fdf8` |
  | `SHA256SUMS-sources` | – | `1301daba...e6f6` |

### Release 2.7.0

Published 2026-11-11 (18:25 UTC). It holds:
- **Results › 3D View** as a renderer (#248, SRS-F-16) that can show a
  run live while it is computed (#249, SRS-F-16);
- the start on Home with no scenario open (#246, SRS-O-02);
- the external viewer support removed (#247; SRS-I-08, ICD-08 and
  security analysis S-05, S-06 and S-11 retired);
- the legal groundwork:
  - the licence inventory, gate and notices of every package (#241,
    milestone M1);
  - the licence change to EUPL-1.2 with the provenance scan (#242, M2
    and M3);
  - the owner's decisions on it (#243): no copyright claimed;
    ITU-R P.676-13's data file and the GPL-only Qt modules left out of
    the installers; the Qt and PySide6 sources with every release;
  - the risk register, security policy, sign-off check, signed build
    provenance and the Windows licence gate (#245, M4);
- the 2.6.0 publication and the repository's new name recorded (#244).

**The 3D View** is drawn by three.js 0.187.0 (MIT, bundled) in the
lazily created web view. It shows:
- the Earth with NASA's Blue Marble, turning by the IERS Earth rotation
  angle and lit by the Sun;
- NASA's star map (J2000) and the Moon;
- each spacecraft's model shaded with its path, body axes, fields of
  view and plumes;
- the ground stations with their line of sight, and the ground track.

It shows them from the whole orbit, a followed spacecraft, the Earth's
frame or along a body axis or instrument.

**Show in 3D View while running:** with this option, a probe samples
each spacecraft about 200 times an orbit. The probe is last in the
dynamics task. It writes into a feed
that the view draws as the run goes, optionally paced at 1×, 10×, 100×
or 1000× real time. Every series of every template is equal bit for bit
with and without it.

The app opens on Home with no scenario open and lists only the open
scenario's runs. Nothing of the external viewer is left: its settings,
run options, exports, commands, CLI options and the five scenario
fields. Older files still carry those fields. They are dropped on load
and recorded in the run's provenance (schema version 4, unchanged).
From 2.7.0 the app is licensed under the EUPL-1.2 (1.0.0 to 2.6.0 stay
ISC).

No golden file changed and no scenario field was added (the templates
lost only the external viewer's fields). Every template's outputs are
as in 2.6.0, and 2.6.0 opens the files 2.7.0 saves. This was checked
with 2.6.0's code on the 32 templates as 2.7.0 saves them: all open and
validate with no message. The bundled CelesTrak space weather was
refreshed (observations to 2026-11-09; K-13). NASA MSFC's November 2026
prediction was not adopted (K-33).

The release pull request (#250) was merged once CI was green. Then
followed #251 (the release notes' links lead to the tag; the 2.7.0
entry no longer names the removed viewer) and #252 (below). Tagging and
publishing were the user's (the environment cannot push tags).
- A first tag, on `d3d2534e1` (#250's merge) at 07:19 UTC, was deleted
  too early. Its release run's Windows job had not fetched it yet (run
  42978636332 failed at checkout).
- The user then published the release from the web at 09:31 UTC, with
  notes written for it. This made the tag on `96a2ec22f` (#251's merge).
  The release was public without files.
- That run
  ([42995929426](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/42995929426))
  passed every test and built, installed and ran both installers. But it
  failed at pip-audit, so it attached nothing. The cause:
  PYSEC-2026-4363 (CVE-2026-112902), a pillow 12.2.0 advisory in the
  TIFF encoder, found that day. #252 accepted it with
  its reason (K-25) and dated the CHANGELOG heading 2026-11-11. The user
  deleted the tag, which turned the release into a draft that kept its
  notes, and tagged again.
- Tagged `spacemissionstudio-v2.7.0` (annotated, not signed, D-13) on
  commit `ae5525cb8` (`ae5525cb8528c887697af4affb8669fb0aca0cef`), the
  merge of #252 into `develop`, by the user, at 17:22 UTC. GitHub release
  "Space Mission Studio 2.7.0", published by the user at 18:25:30 UTC,
  after the files were attached, with the notes written for it
  (<https://github.com/0h3xn4/basilisk_space-mission-studio/releases/tag/spacemissionstudio-v2.7.0>).
- Its eleven files were built, installed, checked and attached by the release workflow ([run 43067454786](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/43067454786)) at 18:00, which kept the release's notes. GitHub's SHA-256 digests:

  | File | Size (bytes) | SHA-256 |
  |---|---|---|
  | `.deb` `spacemissionstudio_2.7.0_amd64.deb` | 439 988 856 | `8992453f...1424` |
  | setup program `spacemissionstudio-2.7.0-setup.exe` | 385 855 125 | `03711aed...3921` |
  | wheel | 8 754 116 | `fdb7a4cd...c7f0` |
  | sdist | 9 011 632 | `92ca1133...61eb` |
  | the `.deb`'s bill of materials `spacemissionstudio_2.7.0_amd64.cdx.json` | 35 346 | `1bf39004...f449` |
  | the setup program's `spacemissionstudio-2.7.0-setup.cdx.json` | 36 446 | `84891b5d...e138` |
  | `SHA256SUMS-linux` | – | `6ce7f48b...a6b4` |
  | `SHA256SUMS-windows` | – | `132d578e...6245` |
  | the LGPL sources: `qt-everywhere-src-6.11.2.tar.xz` | 1 019 661 552 | `6dcfbca2...6f33` |
  | `pyside-setup-everywhere-src-6.11.2.tar.xz` | 18 053 248 | `cba47efb...fdf8` |
  | `SHA256SUMS-sources` | – | `1301daba...e6f6` |

### Release 2.6.0

Published 2026-11-10 (06:51 UTC). It holds:
- the run in 3D inside the app in place of the external viewer's
  download (#239, SRS-F-16);
- network use enforced and offline mode (#235, SRS-S-05), the network
  audit (#236);
- hash-checked installers with a bill of materials (#237, security
  analysis S-08);
- the documentation brought up to 2.5.0 and the 2.5.0 publication
  recorded (#234).

**Results › 3D View** draws the run from its own series with the app's
plotly.js. It shows:
- the Earth turning by the IERS Earth rotation angle and shaded by
  Basilisk's albedo map;
- each spacecraft's path and 3D model turned by its attitude;
- the ground stations and the Sun's direction.

It plays them back and keeps them with the shared time cursor. It
follows one spacecraft at true size with its body axes.

**The external viewer** that AVS Lab publishes has Unity Analytics
switched on. This was read from the program, not run: its project
settings, Unity's analytics libraries, AVS Lab's Unity project ID and
Unity's event addresses. Thus the tool no longer downloads the external
viewer, no longer looks for one and ignores a copy an earlier version
downloaded. Only an external viewer that the user chooses is started
(K-32).

**Network use:**
- Every download goes through one gateway that knows its hosts.
- Offline mode, set by the user or locked by an administrator's policy
  file, switches them all off.
- A Python audit hook refuses any other network use in every process
  the tool starts, and every use is logged.
- The network audit traces every network call of a full GUI and
  command-line session. It fails on any call to another computer (CI on
  every change; here: 146 processes, none to another computer).

**Installers:** both install every package against its recorded
SHA-256, from wheels only. Each carries a CycloneDX 1.6 bill of
materials, attached to the release beside them.

No template, golden file or scenario field changed. Every template's
outputs are as in 2.5.0, and 2.5.0 opens the files 2.6.0 saves. This
was checked with 2.5.0's code on the 32 templates as 2.6.0 saves them. The bundled
space weather is still 1.3.0's: CelesTrak reset the connection again
(K-13).

The release pull request (#240) was merged once CI was green. Tagging
and publishing were the user's (the environment cannot push tags).
- Tagged `spacemissionstudio-v2.6.0` (not signed, D-13) on commit
  `dcbb95e09` (`dcbb95e097c42013433438cc92196ee78139f97d`), the merge of
  #240 into `develop`, by the user. GitHub release "Space Mission Studio
  2.6.0", published by the user with notes written for it
  (<https://github.com/0h3xn4/basilisk_space-mission-studio/releases/tag/spacemissionstudio-v2.6.0>).
  The user saved it as a draft first and published it at 06:51:54 UTC.
  That was about 1 minute 40 s after the tag started the release
  workflow. Thus it was public without files until the workflow attached
  them at 07:29.
- Its eight files were built, installed, checked and attached by the release workflow ([run 42771178369](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/42771178369)), which kept the release's notes. GitHub's SHA-256 digests:

  | File | Size (bytes) | SHA-256 |
  |---|---|---|
  | `.deb` `spacemissionstudio_2.6.0_amd64.deb` | 451 353 268 | `a853e7b6...4505` |
  | setup program `spacemissionstudio-2.6.0-setup.exe` | 395 789 722 | `1d655470...2c9e` |
  | wheel | 4 952 642 | `b56926b2...e541` |
  | sdist | 5 155 285 | `37515fb5...73f4` |
  | the `.deb`'s bill of materials `spacemissionstudio_2.6.0_amd64.cdx.json` | 36 033 | `f3dd942b...2c5b` |
  | the setup program's `spacemissionstudio-2.6.0-setup.cdx.json` | 37 155 | `f9748a6f...c1c5` |
  | `SHA256SUMS-linux` | – | `1df98586...dae5` |
  | `SHA256SUMS-windows` | – | `514a9fe8...74cc` |

- The repository was renamed on 2026-11-10, after the release, from
  `0h3xn4/basilisk-SpaceMissionStudio` to
  `0h3xn4/basilisk_space-mission-studio`. GitHub redirects the old
  addresses, so the release's notes, which use them, still work; this
  document and the others now use the new name.

### Release 2.5.0

Published 2026-11-08 (19:29 UTC). It holds thrusters from the IDM-CIC
model (#230, SRS-F-28, decision IDM-32). It holds the JSON page as a
code editor (#231, #232, SRS-F-15, decisions JE-01 to JE-10). It also holds
the documentation brought up to 2.4.0 and the 2.4.0 publication record
(#229).

**Thrusters:** a thruster whose plume the team drew as a cone is now
added to the 3D model's equipment, where the design checks use it.
- It is placed where the plume starts, pushing against it.
- It has the plume's half-angle and the thrust of the catalog product
  or of a mapped property (`thruster.MaxThrust`, N or mN).
- It has no mass: the equipment's mass is counted already.

**The JSON page** (**Form · JSON**):
- colours the text, numbers its lines, shows the matching bracket;
- marks every problem of the **Problems** list where it is;
- offers completion from the scenario's own records: fields with their
  defaults, choices, names, a device's and a mission step's `params`;
- describes the key under the cursor;
- renames a spacecraft, ground station or 3D model part everywhere (F2);
- goes to a name's definition (F12), offers quick fixes (Ctrl+.) and
  formats the text (Shift+Alt+F).

No template, golden file or scenario field changed. Every template's
outputs are as in 2.4.0, and 2.4.0 opens the files 2.5.0 saves. This
was checked with 2.4.0's code on a file with a thruster imported at the
centre of gravity; its design checks run on the thruster. The bundled
space weather is still 1.3.0's: CelesTrak refused the connection again
(K-13).

The release pull request (#233) was merged once CI was green. Tagging
and publishing were the user's (the environment cannot push tags).
- Tagged `spacemissionstudio-v2.5.0` (not signed, D-13) on commit
  `1951a028c` (`1951a028ce436c6ba0452056da4c4dfed2c05b6c`), the merge of
  #233 into `develop`, by the user. GitHub release "Space Mission Studio
  2.5.0", published by the user with notes written for it
  (<https://github.com/0h3xn4/basilisk_space-mission-studio/releases/tag/spacemissionstudio-v2.5.0>).
  It was published at 19:29:07 UTC, one second before the release
  workflow started. Thus it was public without files until the workflow
  attached them at 20:01.
- Its six files were built, installed, checked and attached by the release workflow ([run 42515265320](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/42515265320)), which kept the release's notes. GitHub's SHA-256 digests:

  | File | Size (bytes) | SHA-256 |
  |---|---|---|
  | `.deb` `spacemissionstudio_2.5.0_amd64.deb` | 451 057 276 | `ef4d8e89...a530` |
  | setup program `spacemissionstudio-2.5.0-setup.exe` | 395 336 265 | `0a8842a2...e884` |
  | wheel | 4 786 182 | `c4131028...ca91` |
  | sdist | 4 983 209 | `17d2bf77...7515` |
  | `SHA256SUMS-linux` | – | `dc4881a3...bbd2` |
  | `SHA256SUMS-windows` | – | `4d046517...deac` |

### Release 2.4.0

Published 2026-11-05 (20:58 UTC). It holds each device's axis from the
IDM-CIC model (#227, SRS-F-28, decision IDM-30). It also holds the body
frame's origin at the centre of gravity (decision IDM-31). The user
asked for it on the release branch while the release was prepared.

**Device axes:** the import already placed a sensor or actuator as its
equipment is placed. It now also reads which way it points or spins
from the equipment's shapes:
- a field-of-view cone gives a sensor's boresight and field of view
  (shown in the 3D view, not simulated);
- a cylinder gives a wheel's spin axis or a magnetorquer's rod axis;
- +z of the equipment frame is kept when the shapes show none.

On the example models it gives the magnetorquers their rod axes, which
the +z rule of 2.3.0 had swapped.

**The origin:** on request, the import puts the origin of the body frame
at the model's centre of gravity. In the example satellites that is
0.35 m and 0.39 m from the element's origin. It moves every position of
the spacecraft with it. By default the origin stays the element's, as
before.

No template, golden file or scenario field changed. Every template's
outputs are as in 2.3.0, and 2.3.0 and 2.4.0 open each other's files.
This was checked with 2.3.0's code on files with devices imported along
the model's axes and with the origin at the centre of gravity. A 2.3.0
re-import of a spacecraft centred by 2.4.0 does not keep it centred
(K-31). The bundled space weather is still 1.3.0's: CelesTrak refused
the connection again (K-13).

The release pull request (#228) was merged once CI was green. Tagging
and publishing were the user's (the environment cannot push tags).
- Tagged `spacemissionstudio-v2.4.0` (not signed, D-13) on commit
  `ac4b90065` (`ac4b9006573dee84f68bcb1cf7800edc2a843544`), the merge of
  #228 into `develop`, by the user. GitHub release "Space Mission Studio
  2.4.0", published by the user with notes written for it
  (<https://github.com/0h3xn4/basilisk_space-mission-studio/releases/tag/spacemissionstudio-v2.4.0>).
  It was published at 20:58:24 UTC, two seconds before the release
  workflow started. Thus it was public without files until the workflow
  attached them at 21:33.
- Its six files were built, installed, checked and attached by the release workflow ([run 42108301360](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/42108301360)), which kept the release's notes. GitHub's SHA-256 digests:

  | File | Size (bytes) | SHA-256 |
  |---|---|---|
  | `.deb` `spacemissionstudio_2.4.0_amd64.deb` | 451 140 540 | `890a7bc9...71a7` |
  | setup program `spacemissionstudio-2.4.0-setup.exe` | 395 007 143 | `51fe6365...d442` |
  | wheel | 4 670 778 | `7d9e5360...67b4` |
  | sdist | 4 860 633 | `a277c3c1...a708` |
  | `SHA256SUMS-linux` | – | `ee7cd196...cb81` |
  | `SHA256SUMS-windows` | – | `bddb791d...882b` |

### Release 2.3.0

Published 2026-11-05 (16:17 UTC): the satellite's components from
IDM-CIC, and a Walker constellation that holds its spacing.
- The IDM-CIC import (SRS-F-28):
  - finds the sensors and actuators that an IDM-CIC model names (#222);
  - sets the power budget's bus load from the model's power modes and
    its panel from the solar arrays' shapes (#223);
  - reads the values that a team keeps as properties, through a mapping
    that the user gives (#224).
- The Walker generator can give every plane's satellites phasing
  keeping on its first (#220, SRS-F-10).

Nothing is estimated: what the file does not give stays a product's,
Basilisk's or the editor's, and the pre-run checks say so
(`import.device_defaults`, `import.power_defaults`).

No template or golden file changed: every
template's outputs are as in 2.2.0. The scenario format gained the
import record targets `devices` and `power`. 2.2.0 refuses a file that
has one (K-30) and opens every other file 2.3.0 saves. 2.3.0 opens every
2.2.0 file. The bundled space weather is still 1.3.0's: CelesTrak reset
the connection again (K-13).

The release pull request (#225) was merged
once CI was green. Tagging and publishing were the user's (the
environment cannot push tags).
- Tagged `spacemissionstudio-v2.3.0` (not signed, D-13) on commit
  `3f11a0227` (`3f11a022715c41bc16094d34937b586c1eb0910b`), the merge of
  #225 into `develop`, by the user. GitHub release "Space Mission Studio
  2.3.0", published by the user with notes written for it
  (<https://github.com/0h3xn4/basilisk_space-mission-studio/releases/tag/spacemissionstudio-v2.3.0>).
  It was published at 16:17:58 UTC, two seconds before the release
  workflow started. Thus it was public without files until the workflow
  attached them at 16:56.
- Its six files were built, installed, checked and attached by the release workflow ([run 42062956336](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/42062956336)), which kept the release's notes. GitHub's SHA-256 digests:

  | File | Size (bytes) | SHA-256 |
  |---|---|---|
  | `.deb` `spacemissionstudio_2.3.0_amd64.deb` | 451 386 808 | `d5622c3b...b616` |
  | setup program `spacemissionstudio-2.3.0-setup.exe` | 395 189 224 | `d494bb23...8b0d` |
  | wheel | 4 662 880 | `c2009352...931a` |
  | sdist | 4 847 062 | `e5b3469c...5e7d` |
  | `SHA256SUMS-linux` | – | `33822d77...499f` |
  | `SHA256SUMS-windows` | – | `d55fdf53...6dee` |

### Release 2.2.0

Published 2026-11-05 (08:55 UTC): CCSDS orbit files in the app (#218,
SRS-F-14). What the command line already did with CCSDS 502.0-B-3 orbit
messages, the GUI now does too. Both use one module
(`spacemissionstudio.ccsds_files`):
- import a spacecraft's orbit from an OPM or a TLE-based OMM (recorded
  as `ccsds-import` records it);
- export the starting orbits (OPM, or OMM for a TLE) and a run's OEMs;
- check an OPM, OMM or OEM against the standard.

The windows read beside the main window are windows of their own:
change history, CCSDS check, input differences, manual, reference data,
run record. Since 2.1.1 no scenario field, template or golden file
changed, and the command line writes the same files. Every template's
outputs are as in 2.1.1, and 2.1.1 and 2.2.0 open each other's files. The bundled space weather is still 1.3.0's: CelesTrak
reset the connection again (K-13). The release pull request (#219) was
merged once CI was green. Tagging and publishing were the user's (the
environment cannot push tags).
- Tagged `spacemissionstudio-v2.2.0` (not signed, D-13) on commit
  `fa9d2b6b9` (`fa9d2b6b9f015d70cdec7f21360a762b2d26fd22`), the merge of
  #219 into `develop`, by the user. GitHub release "Space Mission Studio
  2.2.0", published by the user with notes written for it
  (<https://github.com/0h3xn4/basilisk_space-mission-studio/releases/tag/spacemissionstudio-v2.2.0>).
  It was published at 08:55:50 UTC, two seconds before the release
  workflow started. Thus it was public without files until the workflow
  attached them at 09:34.
- Its six files were built, installed, checked and attached by the release workflow ([run 41998260915](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/41998260915)), which kept the release's notes. GitHub's SHA-256 digests:

  | File | Size (bytes) | SHA-256 |
  |---|---|---|
  | `.deb` `spacemissionstudio_2.2.0_amd64.deb` | 450 735 196 | `2e4cfab3...72ae` |
  | setup program `spacemissionstudio-2.2.0-setup.exe` | 395 168 677 | `68715e0b...9b52` |
  | wheel | 4 629 618 | `cf71e95e...5f99` |
  | sdist | 4 804 357 | `eeffa315...b7ee` |
  | `SHA256SUMS-linux` | – | `f58d682e...96de` |
  | `SHA256SUMS-windows` | – | `5530d333...0372` |

### Release 2.1.1

Published 2026-11-04 (19:58 UTC): fixes to problems reported on 2.1.0
(#215, K-29).
- The 3D model editor is a window of its own. It was a modal dialog,
  which GNOME moved with the main window.
- The editor no longer writes into the built-in templates' folder (an
  IDM-CIC import from a template failed with "Permission denied").
- A failed IDM-CIC import changes nothing (it left parts naming a mesh
  file that the model did not have).
- The external viewer's battery panel shows watt-hours (it showed
  watt-seconds).

Since 2.1.0 no scenario field, template or golden file changed. In the
code only the external viewer's engine module, `idm_import.py` and four
GUI modules changed. Every template's outputs are as in 2.1.0, and
2.1.0 and 2.1.1 open each other's files. The bundled space weather is
still 1.3.0's: CelesTrak reset the connection again (K-13). The release
pull request (#216) was merged once CI was green. Tagging and publishing
were the user's (the environment cannot push tags).
- Tagged `spacemissionstudio-v2.1.1` (not signed, D-13) on commit
  `a6413c1cb` (`a6413c1cb44fa3ec98c47ed11cd43b254b5f44c2`), the merge of
  #216 into `develop`, by the user. GitHub release "Space Mission Studio
  2.1.1", published by the user with notes written for it
  (<https://github.com/0h3xn4/basilisk_space-mission-studio/releases/tag/spacemissionstudio-v2.1.1>).
  It was published at 19:58:37 UTC, two seconds before the release
  workflow started. Thus it was public without files until the workflow
  attached them at 20:33.
- Its six files were built, installed, checked and attached by the release workflow ([run 41902117432](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/41902117432)), which kept the release's notes. GitHub's SHA-256 digests:

  | File | Size (bytes) | SHA-256 |
  |---|---|---|
  | `.deb` `spacemissionstudio_2.1.1_amd64.deb` | 451 169 664 | `4e8533e5...8909` |
  | setup program `spacemissionstudio-2.1.1-setup.exe` | 394 813 391 | `275df5b9...2b62` |
  | wheel | 4 619 166 | `a1673f6a...a8eb` |
  | sdist | 4 793 047 | `ed2b28cf...fbda` |
  | `SHA256SUMS-linux` | – | `bc123a74...f328` |
  | `SHA256SUMS-windows` | – | `0fb42dad...3ce0` |

### Release 2.1.0

Published 2026-11-04 (14:57 UTC): the spacecraft as designed. It holds:
- the analyses built on the 3D model (#209):
  - mounted equipment, a stowed configuration, materials and maturity;
  - design checks of fields of view, thrusters and plumes, the mass
    budget and the launcher envelope;
  - disturbance torques, blinding, antenna obstruction, array shading,
    exposure and brightness after a run;
  - a preliminary re-entry casualty estimate;
- the 3D model editor's tabs for all of it (#210, #211);
- the import of IDM-CIC models (#212; IDM-CIC is (c) CNES, read by the
  tool's own code).

Requirements SRS-F-25 to F-28, ICD-12. Every new scenario field is
optional and written only when set. Every template's outputs are as in
2.0.0 (the golden baseline). 2.0.0 opens a file 2.1.0 saves unless it
uses them (K-27). The bundled
space weather is still 1.3.0's: CelesTrak reset the connection again
(K-13).

The release pull request (#213) was merged once CI was green.
Tagging and publishing were the user's.
- Tagged `spacemissionstudio-v2.1.0` (not signed, D-13) on commit
  `4346b4189` (`4346b41899378824855e190f2a6834d506ceb8c7`), the merge of
  #213 into `develop`, by the user. GitHub release "Space Mission Studio
  2.1.0", published by the user with notes written for it
  (<https://github.com/0h3xn4/basilisk_space-mission-studio/releases/tag/spacemissionstudio-v2.1.0>).
  It was published at 14:57:45 UTC, two seconds before the release
  workflow started. Thus it was public without files until the workflow
  attached them at 15:34.
- Its six files were built, installed, checked and attached by the release workflow ([run 41852813354](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/41852813354)), which kept the release's notes. GitHub's SHA-256 digests:

  | File | Size (bytes) | SHA-256 |
  |---|---|---|
  | `.deb` `spacemissionstudio_2.1.0_amd64.deb` | 451 211 836 | `5bacd782...cb04` |
  | setup program `spacemissionstudio-2.1.0-setup.exe` | 395 109 752 | `b930ab76...7b94` |
  | wheel | 4 615 131 | `b7e363c9...fe3e` |
  | sdist | 4 788 403 | `fb695401...3dd2` |
  | `SHA256SUMS-linux` | – | `0a91eb5c...0b00` |
  | `SHA256SUMS-windows` | – | `ddbd3093...b376` |

### Release 2.0.0

Published 2026-11-03 (12:30 UTC): a
glass box, and Python 3.14. It takes the audit of 2026-10-27 (#120 to
#148: engine E1-E5, interface G1-G10, robustness R1-R14) and the
transparency work (`docs/transparency_audit.md`, Phases 0 to 10, #149
to #205). The transparency work gives:
- every figure with its calculation;
- every rule a parameter that a project file can change;
- a record of what each run, lifetime, budget and batch came from;
- a reproduction bundle;
- value marks for computed, overridden, preset and imported values;
- a change history, plugins, units everywhere and a Python API. `docs/definition-of-done.md` says how each
of its four criteria is checked. The major version is for Python 3.14
only (`requires-python = ">=3.14"`) and for the scenario files 2.0.0
saves, which 1.3.1 and earlier do not open (K-26).

Results change where a defect was fixed, each with its before and after
values:
- the audit's fixes in `CHANGELOG.md` 2.0.0 and RD1:
  - the propellant budget's rocket equation, E2: 232 kg for a 1 km/s
    transfer, now 93 kg;
  - the lifetime at the critical inclination, E1;
  - the integrator's tolerances, E3;
  - the generators' mean elements, E4;
  - the noise seeds, E5;
- the transparency work's fixes in `docs/changes.md`.

Since Phase 1a (2026-10-29) the golden baseline of every template's
outputs (`tests/golden/`) has held every other result. The export files
are still tested byte for byte against those 1.1.0 wrote
(`tests/gui/test_export_files.py`). The exceptions are the keys added
since and the Monte Carlo table's new provenance file.

The bundled space weather is 1.3.0's (observations to 2026-10-24,
updated 2026-10-25): CelesTrak refused the download for this release
(K-13). By the user's instruction of 2026-11-03 the release pull request
(#206) was merged without asking. The tag could not be pushed from the
environment that prepared it (the git proxy refused it, HTTP 403). Thus
tagging and publishing were the user's.
- Tagged `spacemissionstudio-v2.0.0` (not signed, D-13) on commit
  `6608682a3` (`6608682a34c3694a1df7de86b5553d85e7ea9167`), the merge of
  #206 into `develop`, by the user. GitHub release "Space Mission Studio
  2.0.0", published by the user with notes written for it
  (<https://github.com/0h3xn4/basilisk_space-mission-studio/releases/tag/spacemissionstudio-v2.0.0>).
  It was published at 12:30:59 UTC, before the release workflow had
  started. Thus it was public without files until the workflow attached
  them at 13:02.
- Its six files were built, installed, checked and attached by the release workflow ([run 41636370025](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/41636370025)), which kept the release's notes. GitHub's SHA-256 digests:

  | File | Size (bytes) | SHA-256 |
  |---|---|---|
  | `.deb` `spacemissionstudio_2.0.0_amd64.deb` | 450 924 188 | `c54f6dad...1fb7` |
  | setup program `spacemissionstudio-2.0.0-setup.exe` | 394 949 676 | `84da6c46...0fbf` |
  | wheel | 4 433 556 | `3af733a6...fb9f` |
  | sdist | 4 617 680 | `ddabb97a...c2d8` |
  | `SHA256SUMS-linux` | – | `d7aded00...23ea` |
  | `SHA256SUMS-windows` | – | `84b0360a...3e05` |

### Release 1.3.1

Published 2026-10-27 (06:05 UTC): a faster window (#116, #117, #118).
What the tool computes is unchanged from 1.3.0. Since commit
`7bdfa21ac` the only change in `engine/`, `schema/`, `sil/`,
`fsw_export/`, `model3d/`, `cli.py` or `output_provenance.py` is in
`engine/spaceweather.py`. There, `real_data_path` takes each file's
last observed day from a value found once per file
(`CelestrakData.last_observed`). It is the same day as before
(`test_the_last_observed_day_is_found_once`).

No template, data file or golden file changed, packaging only in the
version, and nothing outside `SpaceMissionStudio/`. The export files are still tested byte for byte
against those 1.1.0 wrote (`tests/gui/test_export_files.py`). The
bundled space weather is 1.3.0's (observations to 2026-10-24, updated
2026-10-25). Merging the release pull request (#119), tagging and
publishing were the user's.
- Tagged `spacemissionstudio-v1.3.1` (not signed, D-13) on commit
  `081f74079` (`081f7407938d97abf8bcff3aae402b8235ea7c86`), the merge of
  #119 into `develop`. GitHub release "Space Mission Studio 1.3.1",
  published by the user:
  <https://github.com/0h3xn4/basilisk_space-mission-studio/releases/tag/spacemissionstudio-v1.3.1>.
  It was published at 06:05:53 UTC, before the release workflow had
  started. Thus it was public without files or notes until the workflow
  attached them at 06:18. The tagged `CHANGELOG.md` heading reads
  "1.3.1 (2026-10-26)", the day the release was prepared. `develop` has
  2026-10-27, the day it was published.
- Its six files were built, installed, checked and attached by the release workflow ([run 40459074482](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/40459074482)), which also wrote the notes because the release had none. GitHub's SHA-256 digests:

  | File | Size (bytes) | SHA-256 |
  |---|---|---|
  | `.deb` `spacemissionstudio_1.3.1_amd64.deb` | 447 262 520 | `09d9a34c...4f44` |
  | setup program `spacemissionstudio-1.3.1-setup.exe` | 395 406 016 | `486abd52...0a7e` |
  | wheel | 4 210 164 | `a5b687ae...5593` |
  | sdist | 4 303 416 | `8ffad3c5...1154` |
  | `SHA256SUMS-linux` | – | `71ab4063...1f3f` |
  | `SHA256SUMS-windows` | – | `2b4dbc8e...e1a9` |

### Release 1.3.0

Published 2026-10-26 (11:55 UTC), the UI overhaul
(`docs/ui/UI_OVERHAUL_PLAN.md`, milestones M2a to M9, PRs #96 to #107;
the user's brief, `docs/ui/UI_OVERHAUL.md`). What the tool computes is
unchanged from 1.2.0:
- since commit `c92f90040` nothing changed in `engine/`, `schema/`,
  `sil/`, `fsw_export/`, `model3d/`, `cli.py` or `output_provenance.py`;
- three templates changed their description text only;
- the golden files are unchanged. The export files are tested
byte for byte against those 1.1.0 wrote (`tests/gui/test_export_files.py`;
1.2.0's code writes the same bytes). Merging the release pull request,
tagging and publishing were the user's (decision of 2026-10-19, HISTORY
"Towards release 1.1.0"). After the preparation it also took:
- the documentation refresh (#109);
- the Alt+Backspace fix and the engine messages (#110);
- the space weather refreshed to 2026-10-24 (#111). This changes drag on
  dates from 2026-09-09 to 2026-12-07 and in 2027-01 and 2027-02;
- the MSFC check (#112), the theme switch (#113) and the spacecraft
  page built a section at a time (#114).
- Tagged `spacemissionstudio-v1.3.0` (a lightweight tag, not signed,
  D-13) on commit `7bdfa21ac` (`7bdfa21ac8262e358e18ae040972ed95944c4246`),
  the merge of #114 into `develop`. GitHub release "Space Mission Studio
  1.3.0", published by the user:
  <https://github.com/0h3xn4/basilisk_space-mission-studio/releases/tag/spacemissionstudio-v1.3.0>.
  It was published at 11:55 UTC, before the release workflow had attached
  anything. Thus it was public without files or notes until the workflow
  finished at 12:07. The tagged `CHANGELOG.md` still reads "1.3.0 (not
  yet released)". `develop` has the date.
- Its six files were built, installed, checked and attached by the release workflow ([run 40318662400](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/40318662400)), which also wrote the notes because the release had none. GitHub's SHA-256 digests:

  | File | Size (bytes) | SHA-256 |
  |---|---|---|
  | `.deb` `spacemissionstudio_1.3.0_amd64.deb` | 447 092 940 | `77cae8f5...5d8f` |
  | setup program `spacemissionstudio-1.3.0-setup.exe` | 395 419 705 | `d36d40c8...036a` |
  | wheel | 4 207 447 | `f1c69d00...0fd2` |
  | sdist | 4 300 623 | `f0aaa103...9fd7` |
  | `SHA256SUMS-linux` | – | `cbaef561...bc7c` |
  | `SHA256SUMS-windows` | – | `e95391ec...7964` |

### Release 1.2.0

Published 2026-10-21 (17:20 UTC), starting a
mission from scratch, guided, and the end of macOS support:
- Tagged `spacemissionstudio-v1.2.0` (a lightweight tag, not signed,
  D-13) on commit `c92f90040` (`c92f9004075bb28bbad361d55408b827670c0e1a`),
  the merge of the release pull request (#94) into `develop`. GitHub
  release "Space Mission Studio 1.2.0", published by the user:
  <https://github.com/0h3xn4/basilisk_space-mission-studio/releases/tag/spacemissionstudio-v1.2.0>.
  It was published at 17:20 UTC, before the release workflow had
  attached anything. Thus it was public without files or notes until the
  workflow finished at 17:33.
- Its six files were built, installed, checked and attached by the release workflow ([run 39642864007](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/39642864007)). GitHub's SHA-256 digests:

  | File | Size (bytes) | SHA-256 |
  |---|---|---|
  | `.deb` `spacemissionstudio_1.2.0_amd64.deb` | 446 730 028 | `92760538...0809` |
  | setup program `spacemissionstudio-1.2.0-setup.exe` | 394 968 402 | `747bdee3...f3bc` |
  | wheel | 4 066 610 | `db73117d...3d23` |
  | sdist | 4 177 942 | `6b940d87...8a5d` |
  | `SHA256SUMS-linux` | – | `50ec7c8c...c4ed` |
  | `SHA256SUMS-windows` | – | `fec5c2f8...46e0` |

- Its release notes were the first the workflow wrote itself
  (`packaging/release_notes.py`, from `CHANGELOG.md` 1.2.0).

### Releases 1.1.1 and 1.1.0

- **1.1.1:** published 2026-10-21 (tag `spacemissionstudio-v1.1.1` on
  `57a54ae92`, PR #90), the self-contained installers.
- **1.1.0:** published 2026-10-20 (tag `spacemissionstudio-v1.1.0` on
  `1f8ad1663`, PR #86). Its installers made a virtual environment
  while installing. They needed internet access and, for the setup
  program, Python 3.11 on `PATH` (K-20).
