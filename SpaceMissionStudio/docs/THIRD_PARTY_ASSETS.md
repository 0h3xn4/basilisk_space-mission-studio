# Third-party assets and GUI dependencies

The licence report for what the GUI bundles or needs (the brief's
"SBOM/licence report", `docs/ui/UI_OVERHAUL.md`). Everything listed is
used offline: nothing is fetched at run time. (The reference data that
the packages leave out is listed under "In the installers" below.) Since milestone M1 of the legal work,
the packages are also checked by `packaging/legal/licences.py`, which lists
every file and every licence text (`docs/legal/OBLIGATIONS.md`,
`docs/legal/DATA_TERMS.md`); this table stays the hand-written overview. A change to any row is
recorded here and in `docs/DECISIONS.md`.

## Bundled in the package

| Asset | Version | Licence | Files | Source |
|---|---|---|---|---|
| Inter | 4.1 | SIL Open Font License 1.1 | `gui/assets/fonts/inter/Inter-{Regular,Medium,SemiBold}.ttf`, `OFL.txt` | <https://github.com/rsms/inter/releases/tag/v4.1> (`Inter-4.1.zip`, `extras/ttf/`) |
| JetBrains Mono | 2.304 | SIL Open Font License 1.1 | `gui/assets/fonts/jetbrains-mono/JetBrainsMono-{Regular,Medium}.ttf`, `OFL.txt` | <https://github.com/JetBrains/JetBrainsMono/releases/tag/v2.304> (`JetBrainsMono-2.304.zip`, `fonts/ttf/`) |
| Lucide icons | 1.52.0 (`lucide-static`) | ISC; the icons derived from Feather also MIT (both texts in `LICENSE`) | 58 SVGs in `gui/assets/icons/lucide/`, `LICENSE` | npm `lucide-static@1.52.0` (`package/icons/`) |
| three.js (with its `OrbitControls`) | 0.187.0 | MIT (`THREE_LICENSE.txt`, the package's `LICENSE`) | `gui/assets/mission_view/three.bundle.min.js`, `THREE_LICENSE.txt` | npm `three@0.187.0`, bundled by esbuild 0.25.10 (`scripts/build_three_bundle.py`) |
| NASA Blue Marble: Next Generation, July 2004, topography and bathymetry | 2005 release, 500 m | NASA Earth Observatory image use policy (credit in `NASA_IMAGES.txt`; `docs/legal/DATA_TERMS.md` item 10) | `gui/assets/mission_view/earth_day_tiles/*.tiles`, `earth_day_4k.jpg`, `earth_day_2k.jpg` (`earth_day_2k.jpg` also in the app icon, `gui/icons.py`) | <https://science.nasa.gov/earth/earth-observatory/blue-marble-next-generation/>: `world.topo.bathy.200407.3x21600x21600.{A1..D2}.jpg` (`scripts/prepare_mission_view_textures.py`) |
| NASA Deep Star Maps 2020 (SVS 4851) | 2020 release | public domain (NASA SVS; credit in `NASA_IMAGES.txt`) | `gui/assets/mission_view/stars_4k.jpg`, `stars_2k.jpg`, `NASA_IMAGES.txt` | <https://svs.gsfc.nasa.gov/4851>: `starmap_2020_4k.exr` (same script) |
| USGS maps of Mars, Mercury, Venus and the Moon | Viking 925 m, MESSENGER 665 m v3, Magellan C3-MDIR 2025 m, LROC WAC 100 m (June 2013) | public domain (credits in `PLANET_IMAGES.txt`; `docs/legal/DATA_TERMS.md` item 16) | `gui/assets/mission_view/{mars,mercury,venus,moon}_{4k,2k}.jpg`, `PLANET_IMAGES.txt` | <https://astrogeology.usgs.gov/search>, the files under "Checksums" (same script) |
| Cassini's map of Jupiter | PIA07782 | JPL Image Use Policy (credit in `PLANET_IMAGES.txt`; item 16) | `gui/assets/mission_view/jupiter_{4k,2k}.jpg` | <https://science.nasa.gov/photojournal/cassinis-best-maps-of-jupiter-cylindrical-map/> (same script) |
| NASA trapped proton maps AP8 MIN and MAX | 1976 | public domain, CC0-1.0 (`CC0-1.0.txt`) | `data/radiation/ap8min.txt`, `ap8max.txt` | NASA SPDF, tape DC019260 (`scripts/build_radiation_data.py`; `docs/legal/DATA_TERMS.md` item 11) |
| IGRF-14 coefficients (IAGA V-MOD) | 14, 2024 | CC-BY-4.0 (`CC-BY-4.0.txt`) | `data/radiation/igrf14coeffs.txt` | <https://www.ngdc.noaa.gov/IAGA/vmod/coeffs/igrf14coeffs.txt>, doi:10.5281/zenodo.14012303 (item 12) |
| NIST depth-dose tables of SHIELDOSE-2 | 1994 | NIST, not subject to copyright in the USA (`NIST_TABLES.txt`) | `data/radiation/protbas2.txt`, `elbrbas2.txt` | NISTIR 5477; the numbers are taken from the source package of SpacePy 0.8.0 (`scripts/build_shielding_data.py`; item 14) |
| Gravity fields GRGM900C (Moon) and MGNP180U (Venus) from GMAT | GMAT R2026a | Apache-2.0 (`engine/GMAT_LICENSE.txt`) | `data/gravity/grgm900c.txt`, `mgnp180u.txt` | GMAT, `application/data/gravity` (`scripts/build_gravity_data.py`; item 15) |
| Gravity field HgM008 of Mercury (NASA GSFC) | 2019 | public domain (NASA's Planetary Data System) | `data/gravity/hgm008.txt` | `ggmes_100v08_sha.tab`, PDS Geosciences Node (same script; item 15) |
| Zonal gravity terms of Jupiter (JUP365) | 2021 | NAIF's rules | `data/gravity/jup365.txt` | NAIF `jup365.cmt` (same script; item 15) |

- **Unmodified.** The font files are the release's own TTFs (the one
  change to a licence text: a trailing space on line 21 of JetBrains Mono's
  `OFL.txt`, removed for the repository's whitespace check); the icons are
  the package's SVGs, each still carrying its `@license lucide-static
  v1.52.0 - ISC` comment. The GUI tints an icon at run time by replacing
  `currentColor` in memory or in a temporary copy, never in the package.
- **TTF, not WOFF2:** Qt's font database reads TrueType on every platform;
  WOFF2 support depends on how Qt was built.
- **The icons bundled:** activity, box, check, chevron-down, chevron-right,
  chevron-up, circle-alert, circle-check, circle-dot, circle-minus,
  circle-stop, circle-x, code, dices, file-check, file-plus, file-text,
  folder-open, git-branch, info, moon, octagon-alert, orbit,
  play, repeat, rocket, route, save, search, sun,
  triangle-alert, variable, x (monitor-play was removed with the command
  that used it; sliders-horizontal is the 3D View's Show button). Of these, check, the chevrons, code, info,
  moon, search, x and the three alert icons (Feather's `alert-*`) are
  derived from Feather (MIT).
- **Added in M2a** (the navigation rail and the top bar), from the same
  archive, checked again against the SHA-256 and npm integrity below:
  chart-gantt, chart-line, circle-help, file-output, house,
  panel-left-close, panel-left-open, redo-2, settings, undo-2. The ISC
  and MIT texts in `LICENSE` cover them; which of these ten derive from
  Feather was not checked.
- **Added in 2.11.0** (the Budgets area), from the same archive, its
  SHA-256 checked again: calculator (decision B-20 of
  `docs/developer/system-budget-decisions.md`).
- **Added in 2.12.0** (views in their own windows), from the same
  archive, downloaded again from npm on 2026-11-17 and its SHA-256
  checked: external-link and square-arrow-down-left (decision "Breakout
  windows" in `docs/DECISIONS.md`). The ISC and MIT texts in `LICENSE`
  cover them.
- **Added for the home screen review (2026-12-16)**, from the same
  archive, downloaded again from npm and its SHA-256 checked:
  pin and pin-off (pinned recent scenarios), history (Continue) and
  book-open (Learn). None of them derives from Feather. The ISC text in
  `LICENSE` covers them.
- **Added for the subject workspaces (workspaces review 2026-12, slice
  W0-2)**, from the same archive, downloaded again from npm on 2026-12-19
  and its SHA-256 checked: rotate-3d (Attitude), zap (Power) and
  satellite-dish (Comms), the rail icons of three workspaces to come
  (Spacecraft model and Orbit use box and orbit). zap derives from Feather
  (MIT); the ISC and MIT texts in `LICENSE` cover them.
- **Removed in 1.1.0:** IBM Plex Sans and Mono (`.woff`, SIL OFL 1.1) and
  the app's 23 hand-drawn SVG glyphs.
- **The 3D View's page (added after 2.6.0, `gui/assets/mission_view/`):**
  three.js is one classic script built from the pinned npm packages
  (`scripts/three_bundle/package-lock.json` holds npm's SHA-512 of every
  tarball; `npm ci --ignore-scripts`; esbuild `--bundle --minify
  --format=iife --global-name=THREE --legal-comments=eof`, so three.js's
  licence comment stays at the end of the bundle). `python
  scripts/build_three_bundle.py --check` rebuilds it and compares: the
  same bytes (checked 2026-11-10). A page opened from a `file://` URL
  cannot load ES modules, hence one script. The NASA images are resized
  copies: Blue Marble's eight pictures of 21600 x 21600, 90 degrees each,
  resized to 16384 x 16384, the dark blue of the deep sea made lighter
  (decision GLB-3), then halved three times, cut into squares of
  512 x 512 (JPEG; decision GLB-2), and the whole Earth at 4096 x 2048
  (JPEG quality 88) and 2048 x 1024 (quality 85);
  the star map's half-float linear values clipped to [0, 1], encoded with
  the sRGB curve, 4096 x 2048 and (2 x 2 averaged) 2048 x 1024, JPEG
  quality 85, in NASA's orientation (right ascension 0 h in the middle,
  increasing to the left). Pillow 13.0.0 and OpenEXR 3.5.3 made them;
  neither is a dependency of the app. The page's own `mission_view.html`
  and `mission_view.js` are the app's code (EUPL-1.2). 4.7 MB in all,
  90 MB of squares of the Earth (2026-12-29) and 9.4 MB of maps of the
  other bodies (2026-12-27).

### Checksums (SHA-256)

Archives as downloaded:

| Archive | SHA-256 |
|---|---|
| `Inter-4.1.zip` | `9883fdd4a49d4fb66bd8177ba6625ef9a64aa45899767dde3d36aa425756b11e` |
| `JetBrainsMono-2.304.zip` | `6f6376c6ed2960ea8a963cd7387ec9d76e3f629125bc33d1fdcd7eb7012f7bbf` |
| `lucide-static-1.52.0.tgz` | `4d2aa079171e4eba4c704844b8b0c9edb6e4cfb2fb8bd86f7b14353994f04a87` (npm integrity `sha512-0zZYihAze4ZmUCcyNa9OkWYqn/Y5f9AdTh02AZIxMtP5ravcTTfoSIAnUPBH6ZvKxt+ZW28JB0ldzLRyD82fcw==`, checked) |

| `three-0.187.0.tgz` | npm integrity `sha512-Qiu7R+Cmh8CstZsY1uJOSWnVlfo7ZtNLV7mF8Jltk3LB3AtDu9cRZlcnRKkAk8Y4z6KKw35z7Y7Urd7jWY8etA==` (in `scripts/three_bundle/package-lock.json`, checked by `npm ci`) |
| `world.topo.bathy.200407.3x21600x21600.A1.jpg` (NASA Earth Observatory) | `cda310b5a180c7a7da95a605bc3a3a3fa082ecf870e0d9ea48994813216bcb70` |
| `world.topo.bathy.200407.3x21600x21600.B1.jpg` (NASA Earth Observatory) | `15d8ceb55676e6b3e7fdcd72217d1edd665b5e7f7396c606e7b98c427b28558e` |
| `world.topo.bathy.200407.3x21600x21600.C1.jpg` (NASA Earth Observatory) | `ee8490ab1eb35d620d8d1ad8e69b3234c0b050e4eddb80e7232a2d165e475aa0` |
| `world.topo.bathy.200407.3x21600x21600.D1.jpg` (NASA Earth Observatory) | `47480a4e98289d830adc689c32356771a83cd55a003cdbf32db7ade2a6609b56` |
| `world.topo.bathy.200407.3x21600x21600.A2.jpg` (NASA Earth Observatory) | `1f0b66979774a6a5704d6e597024e80b9e1fe71ab64ca871d195763ae625ad02` |
| `world.topo.bathy.200407.3x21600x21600.B2.jpg` (NASA Earth Observatory) | `37ce4c49ff093781eb1da10c14876cea317dfdf4d93af44d8e0c3b394bcd86d7` |
| `world.topo.bathy.200407.3x21600x21600.C2.jpg` (NASA Earth Observatory) | `3237e61c6ed8eaab15d7cdf797b6de3ee5c62314aa05381478b76dabcba2660b` |
| `world.topo.bathy.200407.3x21600x21600.D2.jpg` (NASA Earth Observatory) | `6883c2d0141b8165e0c336a3df7535bd494d56e75b0d1bce6d25719644237ea5` |
| `starmap_2020_4k.exr` (SVS 4851) | `69b841cd048c2ef35543eb1c5819b322530e78aa4b0cab97ec1de3ef56a4ddcd` |
| `Mars_Viking_ClrMosaic_global_925m.tif` (USGS) | `5b3c6bea36cec0ec65b9ce5927db6b1c555c5fae60a227c774f9fcaecdf5bb33` |
| `Mercury_MESSENGER_ClrMosaic_global_665m_v3.tif` (USGS) | `dfd0af2895bc91b028576359b2a0da6c86b5381619fd8e6d58d7d62876362032` |
| `Venus_Magellan_C3-MDIR_Global_Mosaic_2025m.tif` (USGS) | `833d5368564b626a787b6d0a2b2432a0afaa89f72d4b46e5221a19b3a01ec380` |
| `Lunar_LRO_LROC-WAC_Mosaic_global_100m_June2013.tif` (USGS) | `87159ead1888ae31bb647e957ec60943022b707ec804cb5353a304575936fd55` |
| `PIA07782.jpg` (NASA) | `6b835ddd8036ea9efd25def04f75aa60b69b096025a37eeae5e9b6978e0a2281` |

The pictures of the Earth were downloaded on 2026-12-29 from the
addresses in `scripts/prepare_mission_view_textures.py`, the star map on
2026-11-10 from `https://svs.gsfc.nasa.gov/vis/a000000/a004800/a004851/`.
The maps of the planets and the Moon were downloaded on 2026-12-27 from
the addresses in `scripts/prepare_mission_view_textures.py`. Pillow 12.2.0
made the copies.

Files in the package:

| File | SHA-256 |
|---|---|
| `fonts/inter/Inter-Regular.ttf` | `40d692fce188e4471e2b3cba937be967878f631ad3ebbbdcd587687c7ebe0c82` |
| `fonts/inter/Inter-Medium.ttf` | `97ad806f526e41546d46365bb3a393145f75b7b1568913db74549ad8b8dba872` |
| `fonts/inter/Inter-SemiBold.ttf` | `78a843fade9d4612a5567302fb595b56976eb5fcebf4fea5a5912d638bafcde3` |
| `fonts/inter/OFL.txt` | `262481e844521b326f5ecd053e59b98c8b2da78c8ee1bdbb6e8174305e54935a` |
| `fonts/jetbrains-mono/JetBrainsMono-Regular.ttf` | `a0bf60ef0f83c5ed4d7a75d45838548b1f6873372dfac88f71804491898d138f` |
| `fonts/jetbrains-mono/JetBrainsMono-Medium.ttf` | `31c92d01a8a08528b718a43addf0ad3df0af2ca4b7b3290a452f70f358e14d3d` |
| `fonts/jetbrains-mono/OFL.txt` | `60d55f23c6ce05a81099a762cb67ca2c9b6ea251c7912720998b4c89ebfd4faa` (the release's text with one trailing space removed, for the repository's whitespace check) |
| `mission_view/three.bundle.min.js` (769,928 bytes) | `cbe5b681be63dee0b83dda9946b5992c95be4372fddd8904789956d527a2ba4c` |
| `mission_view/THREE_LICENSE.txt` | `8b378ebe60e2fe500158cb0ac71cb5e8b7d92953c2abcc63a0eb90499653b5bc` |
| `mission_view/earth_day_4k.jpg` (1,199,581 bytes) | `a3997d5a26790747d29fd03756daf5ac5d3724efaab9c74ddfee26b83e259cf0` |
| `mission_view/earth_day_2k.jpg` (303,143 bytes) | `fa04110c3a37ad1e01b5cbe370a719ca4f94ac905eb0c686bdfa1de87a59b684` |
| `mission_view/earth_day_tiles/01.tiles` (8,989,110 bytes) | `a113d71addd20bb8ac9b725c2f5bcdb500bbb2805895797754abaca34e4d197c` |
| `mission_view/earth_day_tiles/02.tiles` (8,963,313 bytes) | `5b42b85cfc57f7cce0d542af82e137101768c5a891ef18eee8a46a7f00f3f683` |
| `mission_view/earth_day_tiles/03.tiles` (8,993,243 bytes) | `0b6225502e2182e74f07e06ef3751d1313078d7e7bb0faf1adac78cb6617ff84` |
| `mission_view/earth_day_tiles/04.tiles` (9,011,754 bytes) | `bdcbe757cb5f6180763061f404c657dc9fb156fde76d7881320d211956143cec` |
| `mission_view/earth_day_tiles/05.tiles` (9,010,344 bytes) | `24db8410b4514312324bd4eac060db71a283a3eca8baa6da160009166b9e8380` |
| `mission_view/earth_day_tiles/06.tiles` (8,997,097 bytes) | `2ab1f2af48cd109f0956e7049b813a6f42fd46f330e9e2b1bc2cec4cbd30929a` |
| `mission_view/earth_day_tiles/07.tiles` (9,000,513 bytes) | `826ddbb733cd03c34689f165d0e10249b24b59182ed29001a3c6679db7c8cc6f` |
| `mission_view/earth_day_tiles/08.tiles` (8,962,169 bytes) | `41e6372ae8cdc945b1e46c26ba3732d3a60d9c637d1aa719a6861cc3df1e144d` |
| `mission_view/earth_day_tiles/09.tiles` (9,009,540 bytes) | `14a16e45729dfe67d95d0421412a7e2cdb2449e0c8c121ce648f1a3341adfd4e` |
| `mission_view/earth_day_tiles/10.tiles` (8,744,872 bytes) | `da1b3520a99074866a98c29d9b57577ae754037b1f1cc12b1a69f7c57e81ee7b` |
| `mission_view/stars_4k.jpg` (1,969,330 bytes) | `84a3c7f1c3e3bc1c599bf3ba79b64713c752d69f26fecd1bbd6075d295038b44` |
| `mission_view/stars_2k.jpg` (439,343 bytes) | `27ec5f012197a30cb34a8a68fadb71ba8e8cd175925c51eac36bcb5dc74a6da7` |
| `mission_view/mars_4k.jpg` (858,732 bytes) | `e31c3e5cec2084b06e35bccde76df242ba11fdc650ab96655ab513b1fa2dca2b` |
| `mission_view/mars_2k.jpg` (228,720 bytes) | `494621848a218a3ef934c92e901f6cabed3e3b47e88745a828f300bbb076ad00` |
| `mission_view/mercury_4k.jpg` (1,904,552 bytes) | `52c037647a424e2af56fc6ccb7269a1803800027832fa077b36bf033a3835d7c` |
| `mission_view/mercury_2k.jpg` (447,116 bytes) | `46e0f5c02326b12e06d0bfaaac4bd07fb85cd45c3063ae6e9fa5efe5a4d8cc1f` |
| `mission_view/venus_4k.jpg` (1,436,274 bytes) | `2eb53b65f1fd3ad187af28d5e9a3a02f09c592f2951ffb8e4511c42d07041145` |
| `mission_view/venus_2k.jpg` (348,135 bytes) | `fe910a303fab5050280169bcc5f91d6f553c00e5b6540b348290bdce65fb3e5f` |
| `mission_view/moon_4k.jpg` (2,540,131 bytes) | `1bde60aafd81dc4f362f1242b8d6c63086b8bc4d41a2f7d1a324b4fdad4839cc` |
| `mission_view/moon_2k.jpg` (614,898 bytes) | `26ac861b7b711143b7bfc9ebaaa7f90d5f157da9b2abf171a979c70c5de60ce0` |
| `mission_view/jupiter_4k.jpg` (716,409 bytes) | `cfb946853039a39ef890451d9c38c4a87b2bc2c70004bd6c7e94a863d9b94c88` |
| `mission_view/jupiter_2k.jpg` (229,552 bytes) | `a217d91ccdda8cce4660e9fe676db601bf880cd2a4cee50f5fe6904d1fd7cf56` |

## Used from installed packages (not copied)

| Package | Version range (`gui` extra) | Version verified | Licence | Used for |
|---|---|---|---|---|
| PySide6 (Qt for Python) | `>=6.6` | 6.11.2 (Qt 6.11.2) | LGPL-3.0 (Qt and PySide6, as installed from PyPI) | Widgets, `QtSvg` (icon rendering), Qt OpenGL Widgets (the 3D views of the installers), Qt WebEngine (the plots and the 3D views of an install from source) |
| plotly | `>=5.0` | 7.1.0 | MIT | Figures and the 3D model view; `plotly.min.js` loaded from `plotly/package_data/` by local file URL (Results › 3D View no longer uses it) |
| PyYAML | `>=6.0` (a core dependency) | 6.0.3 | MIT | Project configuration files (`config/files.py`, transparency plan Phase 3b); it came with `bsk[all]` before it was declared |

No new run-time dependency came with the new look (1.1.0) or the new
interface (1.3.0): the fonts and icons are files, not packages. Nor with
the 3D model's analyses and the IDM-CIC import (2.1.0 to 2.5.0): the
IDM-CIC reader uses Python's own `zipfile` and `xml.etree`, and no CNES
software is bundled. Nor with the JSON page's code editor (2.5.0): it is
Qt's own text editor (`QPlainTextEdit`), not a bundled web editor. Nor with the 3D View's renderer: three.js is a bundled file built by a script, not a run-time package, and nothing is fetched from npm or NASA at run time. `plotly.min.js` is not copied into the
package (it already ships with plotly; a copy would add 4.8 MB).

The PDF editions of the documents (`scripts/build_pdf_docs.py`,
decision PDF-1) add no package either. They use tools of the developer's
machine that are not shipped and not pinned by the project: pandoc,
Node.js with Playwright and its Chromium, poppler-utils (`pdfinfo`,
`pdftotext`) and qpdf (Apache License 2.0), which compresses each PDF
(decision PDF-20). The PDFs embed the bundled Inter and JetBrains Mono
files above; the SIL Open Font License 1.1 allows fonts embedded in
documents. The PDFs committed in `docs/pdf/` (decision PDF-21) hold
only this project's text and images and these fonts.

## Optional, installed by the user (not in the installers)

| Package | Version (`step` extra) | Licence | Used for |
|---|---|---|---|
| cascadio | `==0.1.1` (pinned) | MIT; its wheels contain Open CASCADE Technology (LGPL-2.1 with the OCCT exception), linked into `cascadio/_core` | The 3D model editor's STEP import (review slice S11): STEP to glTF in memory |

`pip install "spacemissionstudio[step]"` installs it. The installers,
the `.deb` and the setup program do not contain it (decision ST-1), so
they bundle no Open CASCADE code. CI installs it for the tests only
(`packaging/constraints-dev.txt`), and pip-audit checks it there.

## In the installers (the bundled Python)

The `.deb` and the Windows setup program carry a whole Python
environment (`packaging/bundle_python.py`), so they redistribute what is
installed in it. The exact versions of each build are in its
`SPACEMISSIONSTUDIO_RUNTIME.json` (in the bundled Python's folder:
`/opt/spacemissionstudio/python` on Linux, `{app}\python` on Windows),
which also lists every data file with its SHA-256.

| Component | Version | Licence | Source |
|---|---|---|---|
| CPython (Linux) | 3.14.8 | PSF-2.0 (text: `lib/python3.14/LICENSE.txt`) | python-build-standalone 20261013, `install_only_stripped`, SHA-256 pinned in `bundle_python.py` |
| Libraries CPython is built with (OpenSSL, SQLite, libffi, XZ, zlib, ...) | as in that build | as documented by python-build-standalone ("Licensing" in its `docs/running.rst`): it builds against libedit, not readline, and leaves out `_gdbm`, so no GPL library is linked | same archive |
| Basilisk (`bsk`, `bsk-opnav`) | 2.13.0 | ISC | PyPI wheel |
| Libraries inside `bsk`: MuJoCo, CSPICE, Eigen, Protocol Buffers, libzmq, cppzmq, CFITSIO, Abseil, Rust standard library and crates | 3.17.0, N0067, 5.0.1, 6.33.5, 4.3.5, 4.11.0, 4.6.3, 20260107, 1.100.1 | Apache-2.0, NAIF rules, MPL-2.0, BSD-3-Clause and MIT, MPL-2.0, MIT, CFITSIO, Apache-2.0, Apache-2.0 | in the same wheels, unmodified; texts in `packaging/legal/texts/basilisk-2.13.0/` |
| Libraries inside `bsk-opnav`: OpenCV, FlatBuffers, libjpeg, libpng, zlib (and Eigen, Protocol Buffers, Abseil) | 4.14.0, 25.9.23, 9f, 1.6.58, 1.3.2 | Apache-2.0 (with BSD-3-Clause parts), Apache-2.0, IJG, libpng-2.0, Zlib | in the same wheels, unmodified; texts in the same folder |
| PySide6, PySide6-Essentials, PySide6-Addons, shiboken6 (Qt 6.11.2) | 6.11.2 | LGPL-3.0-only (offered also under GPL-2.0/3.0) | PyPI wheels, unmodified; Qt stays in separate shared libraries in `site-packages/PySide6`, which a user can replace |
| numpy | 2.4.6 | BSD-3-Clause (with 0BSD, MIT, Zlib, CC0-1.0 parts) | PyPI |
| pandas, matplotlib, contourpy, kiwisolver, cycler, pyparsing, fonttools, pillow, python-dateutil, six, bokeh, Jinja2, MarkupSafe, tornado, xyzservices, narwhals, PyYAML | from `constraints.txt` or as resolved | BSD, MIT, PSF (matplotlib), MIT-CMU (pillow), Apache-2.0 (tornado; dateutil partly) | PyPI (dependencies of `bsk[all]`) |
| plotly, sgp4, pyerfa, platformdirs, PyYAML | from `constraints.txt` or as resolved | MIT, MIT, BSD-3-Clause, MIT, MIT | PyPI (SpaceMissionStudio's own dependencies; PyYAML also a dependency of `bsk[all]`) |
| pooch, requests, urllib3, idna, charset-normalizer, certifi, tqdm, protobuf, packaging, colorama | from `constraints.txt` or as resolved | BSD-3-Clause, Apache-2.0, MIT, BSD-3-Clause, MIT, MPL-2.0, MPL-2.0 and MIT, BSD-3-Clause, Apache-2.0 or BSD-2-Clause, BSD | PyPI |
| pip, setuptools | as in the build | MIT | PyPI |

The table gives the Linux package. In the Windows setup
program, Python, Qt, PySide6, Basilisk and the compiled packages are
built with GCC and the libraries of MSYS2
(`packaging/windows/gcc/README.md`, decision WIN-3). It holds no file of
Microsoft. `packaging/legal/msys2.json` has the licence of each library.

The licences above are each package's own metadata in the bundle
(`License-Expression`, else its licence classifiers), read on
2026-10-20 from a Linux build. Each package's licence text is in its
`*.dist-info` folder.

**The C compiler in the installers** (firmware in the loop, slice
FIL-22). `packaging/bundle_zig.py` takes zig from its PyPI wheel,
checks the wheel's pinned SHA-256 and cuts the tree to the host. It goes
to `/opt/spacemissionstudio/compiler/zig` on Linux and
`{app}\compiler\zig` on Windows. The tree's `NOTICES.txt` lists each part
kept with every licence text.

| Component | Version | Licence | Source |
|---|---|---|---|
| zig | 0.17.1 | MIT | the `ziglang` wheel on PyPI (the zig project's builds) |
| LLVM, Clang and LLD (in the zig executable), Clang's headers (`lib/include`) | as in zig 0.17.1 | Apache-2.0 WITH LLVM-exception | same wheel |
| musl (Linux only: `lib/libc/musl`, its headers) | as in zig 0.17.1 | MIT | same wheel |
| Linux kernel user headers (Linux only: `lib/libc/include/*-linux-any`) | as in zig 0.17.1 | GPL-2.0-only WITH Linux-syscall-note: programs may use them | same wheel |
| MinGW-w64 runtime and headers (Windows only) | as in zig 0.17.1 | ZPL-2.1 and public domain | same wheel |

No glibc or other LGPL file is in the Linux tree, as the app builds
static musl programs (owner answer Q3).

**Data files in the installers** (fetched while building, with
Basilisk's own registry checksums or, for the Earth orientation files,
the tool's own check), the same files the install scripts and the
Reference data dialog download:

| Data | Files | Source |
|---|---|---|
| SPICE kernels | `naif0012.tls`, `de430.bsp`, `de-403-masses.tpc`, `pck00010.tpc` | NASA NAIF, `naif.jpl.nasa.gov/pub/naif/generic_kernels/` (the URLs Basilisk's registry gives) |
| Magnetic field (WMM-2025) | `WMM2025.COF` | Basilisk's `supportData` folder (`raw.githubusercontent.com/AVSLab/basilisk/.../supportData/`), the files Basilisk itself downloads |
| Earth orientation | the current `earth_*_combined.bpc` and `earth_latest_high_prec.bpc`, with their comment files | NASA NAIF, `naif.jpl.nasa.gov/pub/naif/generic_kernels/pck/` |

ITU-R P.676-13's data file Part 1 is not in the installers (owner's decision,
`docs/legal/DATA_TERMS.md` D1); a user who chooses that model downloads it
from ITU.

NASA's trapped electron maps AE8 are in no package and not in the
repository. Their licence, the NASA Open Source Agreement 1.3, does not
agree with the EUPL (`docs/legal/DATA_TERMS.md` item 13). A user
downloads them on request, after the app shows the licence.

Left out of every package (owner's rule Q-02, 2026-12-11: only data whose
licence allows redistribution; `DATA_TERMS.md` D2, D4, D6): the gravity
fields `GGM03S.txt` and `GGM2BData.txt`, the albedo maps
`Earth_ALB_2018_CERES_All_5x5.csv` and `Mars_ALB_TES_5x5.csv`, the
atmosphere tables `USStandardAtmosphere1976.csv`, `EarthGRAMNominal.txt`
and `NRLMSISE00Nominal.txt`, CelesTrak's `SW-All.txt` and NASA MSFC's
solar-cycle prediction. The app fetches them on first start, with the
user's consent. `bundle_python.py` takes the list from
`packaging/legal/components.json` (every data set marked `open` without a
`waived_by` record), so a data set marked `verified` later comes back in.
