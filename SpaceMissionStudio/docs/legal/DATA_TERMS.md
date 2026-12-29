# Reference data: provider, terms, redistribution

Milestone M1 of [`PHASE1_PLAN.md`](PHASE1_PLAN.md). This is not legal advice.
It records what each provider's own page says, read on **2026-11-09** by a
helper agent from the URL shown. I re-read three of the sources myself (ECSS,
NAIF, ITU) and they match. `VERIFIED` means the provider's page states the
term. `OPEN` means no term was found or the page could not be read.

The same facts are in `packaging/legal/components.json` (field
`redistribution_status`). The licence gate fails on `open` and on
`restricted` unless the entry has a `waived_by` record
(`packaging/legal/README.md`).

**Owner's rule (Burki, 2026-12-11, audit question Q-02):** a package
carries a data file only where its licence allows redistribution; anything
unclear is left out. So D2, D4 and D6 are decided below: the wheel, the
`.deb` and the Windows setup program leave those files out, and the app
fetches them on first start, with the user's consent. The repository keeps
its copies for the tests.

## Decisions needed from you

| # | Item | Why | Options |
|---|---|---|---|
| D1 | **DECIDED 2026-11-10: not bundled, no contact with ITU** (owner). Before: **ITU-R P.676-13 data file, bundled in both installers** | ITU: "No part of this publication may be reproduced, by any means whatsoever, without written permission of ITU." The data file is "an integral part of this Recommendation". Status: `restricted`. | (a) Write to `jur@itu.int` for permission and keep the file; (b) stop bundling it: the app already fetches it on request (`gaseous-attenuation --fetch`), but the installers are meant to work offline, so this changes what the installers do. Until you decide, the Linux bundle build **fails the licence gate**. |
| D2 | **DECIDED 2026-12-13: not in any package, fetched on first start** (Q-02). Before: **CelesTrak `SW-All.txt`, in the repository and the wheel** | No CelesTrak page states a licence or redistribution term. The data folder's README says CelesTrak permits it, but the pages I could read do not say so. | Ask CelesTrak (Dr. T.S. Kelso) in writing, or stop bundling and use the fetch. |
| D3 | **ECSS requirement text in `compliance/requirements/*.csv`** | ESA holds the copyright; "No ECSS document may be reproduced in any form without the explicit consent of ESA." See §8. | **Done 2026-11-11:** the wording is replaced by a reference to the standard and the requirement (clause and ID) in the four ECSS lists and the compliance matrix; the extraction tool writes the reference itself (risk register R4). |
| D4 | **DECIDED 2026-12-13: left out of the installers, fetched on first start** (Q-02; `packaging/bundle_python.py`, `leave_out_unclear_data`). Before: **Seven Basilisk support-data files** (GGM03S, GGM2B, two albedo maps, US 1976, Earth-GRAM, NRLMSISE-00 tables) | No term found for any of them. | Read the providers' pages (more hosts needed), ask, or drop files the app does not need. |
| D5 | **CCSDS 502.0-B-3 example messages** (`tests/data/ccsds/*.txt`) and requirement text | The CCSDS site could not be read from this sandbox. | Allow `public.ccsds.org` or paste the Blue Book's copyright notice. |
| D6 | **DECIDED 2026-12-13: not in any package; fetched from NASA's page with the space weather file** (Q-02). Before: **MSFC solar-cycle table** | NASA says its content is "generally not subject to copyright in the United States" (media guideline); no statement for this data file; its inputs come from SILSO, Environment Canada and GFZ. | Write to the MSFC contact on the page. |
| D7 | **IERS C04 excerpt in `tests/data/validation/`** | No licence or citation term on any Paris Observatory page read. | Ask the EOP Product Centre; the excerpt is a test fixture, so it can also be replaced by synthetic data. |

## 1. NASA/JPL NAIF SPICE kernels: VERIFIED

Used: `naif0012.tls`, `de430.bsp`, `de-403-masses.tpc`, `pck00010.tpc`, the
Earth-orientation `earth_*_combined.bpc` and `earth_latest_high_prec.bpc`
(bundled), 433 Eros kernels (fetched at run time only).

* Source: <https://naif.jpl.nasa.gov/naif/rules.html> (page last modified 2024-04-20), <https://naif.jpl.nasa.gov/naif/credit.html>.
* "Redistribution of SPICE kernels distributed by NAIF is permitted as long as they have not been modified. If a kernel distributed by NAIF has been modified in any way, any embedded or otherwise allied attribution of the original kernel producer must be replaced with the name and institution of whomever has made the last modification." (quotation)
* "No fees or licensing are required. Acknowledgement of the use of NASA's SPICE system is encouraged." (quotation)
* The page also carries a disclaimer and an indemnity clause for recipients of NAIF *software*; kernels are data.
* **What the project does:** keeps the kernels byte-identical with the registry hashes (the bundle checks Basilisk's checksums), cites Acton 1996 and Acton et al. 2018 in `THIRD_PARTY_NOTICES`.
* **Open:** the Eros kernel path and its kernel comments; kernels from "any other entity" follow that entity's rules.

## 2. CelesTrak space-weather file: OPEN

* Pages read: <https://celestrak.org/SpaceData/>, `.../SpaceWx-format.php`, <https://celestrak.org/webmaster.php>. None has a copyright, licence, redistribution or citation statement. A direct download from this sandbox was reset by the server.
* The data derive from GFZ Potsdam (Kp/ap), SILSO (sunspot number), spaceweather.gc.ca (F10.7), NOAA SWPC (forecasts) and NASA (monthly predictions); their terms were not read (hosts not allowed).
* The repository's own data README quotes Dr. Kelso: only the URL is asked. That is a statement in this repository; I found no matching statement on a CelesTrak page. **Decision D2.**

## 3. NASA MSFC solar-cycle prediction: partly open

* <https://www.nasa.gov/solar-cycle-progression-and-forecast/>; media guideline <https://www.nasa.gov/nasa-brand-center/images-and-media/>.
* "generally are not subject to copyright in the United States"; "NASA's use does not convey any rights to others to use the same material" for third-party material. The NASA insignia is not in the public domain (the project does not use it).
* The page names third-party inputs (SILSO, Environment Canada, GFZ). **Decision D6.**

## 4. ITU-R P.676-13 data file Part 1: restricted

* <https://www.itu.int/oth/R1101000002/en>, <https://www.itu.int/en/Pages/copyright.aspx>, the Recommendation PDF.
* Recommendation, first page: "(c) ITU 2022 All rights reserved. No part of this publication may be reproduced, by any means whatsoever, without written permission of ITU."
* Website copyright page: "ITU holds copyright in the information available on this Web site, unless otherwise stated." "Request for permission to reproduce the ITU materials available on this Web site should be sent to jur@itu.int." (quotation, re-read by me)
* The data file has no licence header. "Free" on ITU's page describes access, not redistribution. **Decision D1.**

## 5. NOAA/NCEI World Magnetic Model WMM2025: VERIFIED

* <https://www.ncei.noaa.gov/products/world-magnetic-model>.
* "The WMM source code is in the public domain and not licensed or under copyright. The information and software may be used freely by the public. As required by 17 U.S.C. 403, third parties producing copyrighted works consisting predominantly of the material produced by U.S. government agencies must provide notice with such work(s) identifying the U.S. Government material incorporated and stating that such material is not subject to copyright protection." (quotation)
* Citation: NOAA NCEI Geomagnetic Modeling Team; British Geological Survey. 2024: World Magnetic Model 2025. doi:10.25921/aqfd-sd83. The citation and the 17 U.S.C. 403 notice are in `THIRD_PARTY_NOTICES`.
* **Open (small):** compare the checksum of the bundled `WMM2025.COF` with NCEI's current file.

## 6. Basilisk support data (as fetched by Basilisk's data fetcher)

Basilisk's repository documents no licence or source for these files except
the atmosphere README ("All of the data provided here are from publicly
available sources and not export-controlled", which is not a licence grant).

| File | What Basilisk says | Provider's terms | Status |
|---|---|---|---|
| `GGM03S.txt` | nothing | UT Austin Center for Space Research; page not readable here | OPEN |
| `GGM2BData.txt` | nothing | NASA PDS; host not allowed | OPEN |
| `Earth_ALB_2018_CERES_All_5x5.csv` | from CERES, converted to CSV | NASA CERES; host not allowed | OPEN |
| `Mars_ALB_TES_5x5.csv` | from TES, converted to CSV | ASU Mars Space Flight Facility; host not allowed | OPEN |
| `USStandardAtmosphere1976.csv` | table from a third-party web app (digitaldutch.com) | web app's terms not read; the 1976 report is NOAA/NASA/USAF | OPEN |
| `EarthGRAMNominal.txt` | output of Earth-GRAM2016, "under General Public Release from NASA but must be requested for download" | `software.nasa.gov`; host not allowed | OPEN |
| `NRLMSISE00Nominal.txt` | output of CCMC ModelWeb | CCMC publication policy asks for acknowledgement; says nothing about redistribution | OPEN |

**Decision D4.** The app uses only part of these; the notices will name the
sources and credits once the terms are read.

## 7. IERS Earth-orientation parameters (test fixture)

<https://hpiers.obspm.fr/iers/eop/eopc04/>: no licence, copyright or citation
statement on the directory, the readme or the file header. The file header
names a person's e-mail address; the repository copy keeps it as the source
file has it. **Decision D7.**

## 8. Standards: ECSS and CCSDS

**ECSS: VERIFIED** (<https://ecss.nl/license-agreement-disclaimer/>, re-read by me; it quotes ECSS-P-00C clause 5.8):

* "The European Space Agency, on behalf of the participating members, holds copyright for all ECSS documents. No ECSS document may be reproduced in any form without the explicit consent of ESA." (quotation)
* For non-members: "direct use of ECSS standards themselves should be made rather than rewriting using quotation of ECSS standards." Where text is used, "ECSS copyright is acknowledged, quotations clearly identified in the document together with exact reference/version" and the Steering Board decides. Contact: `ecss-secretariat@esa.int`.
* **Consequence:** `compliance/requirements/ECSS-*.csv` (1,374 rows of requirement text) was a reproduction. **Decision D3, done 2026-11-11:** each row now points to the standard and the requirement instead of quoting it (risk register R4).

**CCSDS: OPEN.** `public.ccsds.org` was blocked. No statement was read.

## 9. Qt and Qt WebEngine (LGPL-3.0)

* The Qt Company, <https://www.qt.io/development/open-source-lgpl-obligations> (read 2026-11-09): "Complete corresponding source code of the library used with the application or the device built using LGPL, including all modifications to the library, should be delivered with the application (or alternatively provide a written offer with instructions on how to get the source code). It should be noted that the complete corresponding source code has to be delivered even if the library has not been modified at all." The user must be allowed "to change and re-link the library". A copy of the LGPL text and "a prominent notice about using the LGPL library" are needed. (quotations)
* Qt WebEngine: "users need to comply to both the licenses of the Qt WebEngine part ... as well as the licenses that are part of Chromium"; the Chromium part's most restrictive licence is LGPL-2.1; the list has about 100 components (<https://doc.qt.io/qt-6.11/qtwebengine-licensing.html>).
* Some Qt modules are **GPL only** for open-source use (for example Qt Graphs, Qt Quick 3D, Qt Virtual Keyboard, Qt Wayland Compositor, Qt MQTT, Qt HTTP Server; <https://doc.qt.io/qt-6/licensing.html>). The `PySide6_Addons` wheel is installed whole. **Open:** list which of these modules' libraries sit in the bundle; the app does not use them. A measure in your power: remove unused Qt modules from the installers (a change of packaging contents, to decide).
* Source archives, Qt 6.11.3 (<https://download.qt.io/official_releases/qt/6.11/6.11.3/>): `qtbase` 48 MB (`.tar.xz`), `qtwebengine` 554 MB (`.tar.xz`), the whole `single` archive 973 MB. The 6.11 folder also lists CVE patches for several modules. The bundled version is 6.11.2, so the matching archive is in `6.11.2/`. **Open:** my plan to attach the exact archives to each release (the largest is under GitHub's 2 GiB limit per file; I did not verify that limit from GitHub's page).

## 10. NASA images of the 3D View: VERIFIED

Used, in the repository, the wheel and the installers:

* `gui/assets/mission_view/earth_day_tiles/*.tiles`, `earth_day_4k.jpg` and `earth_day_2k.jpg`, from the Blue Marble: Next Generation of July 2004 with topography and bathymetry, NASA Earth Observatory (since 2026-12-29; before, SVS 2915);
* `stars_4k.jpg` and `stars_2k.jpg`, from SVS 4851, Deep Star Maps 2020.

**The Earth.**

* Terms: <https://earthobservatory.nasa.gov/ImageUse> and <https://www.visibleearth.nasa.gov/image-use-policy>, read 2026-12-29: images are "freely available for re-publication or re-use, including commercial purposes", except where a copyright is indicated; "The only mandatory credit is NASA." (quotations)
* <https://science.nasa.gov/earth/earth-observatory/blue-marble-next-generation/>, read 2026-12-29, indicates no copyright and asks: "Anyone using or republishing Blue Marble: Next Generation please credit 'NASA Earth Observatory.'" (quotation)
* The data set's read-me file names its sources: MODIS for the land; SRTM, GTOPO30 and RAMP II for the relief; the 1 arc-minute grid of GEBCO for the sea floor. It states no terms of its own.
* Not read: the page of the single image of July 2004 on Visible Earth. The site did not answer on 2026-12-29.

**The stars.**

* Source: <https://svs.gsfc.nasa.gov/help/>, read 2026-11-10: "All of our content is in the public domain (unless otherwise noted), meaning that it is free to download, use, and redistribute for whatever purposes you see fit. For more information, see NASA's media usage guidelines." (quotation)
* The page of the visualization (<https://svs.gsfc.nasa.gov/4851>; its API record `/api/4851`, read 2026-11-10) notes no exception. The only exception the help page names is licensed music in some videos; these are still images.
* Credits asked: "NASA Goddard Space Flight Center Scientific Visualization Studio"; the star map names its catalogues (Hipparcos, Tycho-2, UCAC3, Gaia DR2). All are in `NASA_IMAGES.txt` beside the images and in `THIRD_PARTY_NOTICES`.

* **What the project does with both:** ships resized copies (JPEG and WebP; the dark blue of the deep sea is made lighter) made by `scripts/prepare_mission_view_textures.py` from originals checked by SHA-256 (`docs/THIRD_PARTY_ASSETS.md`); does not use the NASA insignia; does not suggest NASA endorsement.

## 11. NASA trapped proton maps AP8 MIN and AP8 MAX: VERIFIED

Used: `spacemissionstudio/data/radiation/ap8min.txt` and `ap8max.txt`, in
the repository, the wheel and the installers.

* Source: the tape files `DC019260_EXTRACTED_TAPE-READ00003.dat` and `-READ00004.dat` in <https://spdf.gsfc.nasa.gov/pub/data/aaa_special-purpose-datasets/trapped_radiation_coefficients/ap8min/DC019260/tap/>, NASA's Space Physics Data Facility (SPDF).
* Terms: <https://spdf.gsfc.nasa.gov/data_use_policy.html>, read 2026-12-25: "Unless otherwise noted, the content, data, documentation, code, and related materials associated with HDRL, SDAC, and SPDF and its services is public domain and made available with a Creative Commons Zero (CC0) dedication." "You can copy, modify, distribute, and perform the work, even for commercial purposes, all without asking permission." (quotations). The folder of the tape notes nothing else.
* The policy asks for a citation of the data and of the original publication: Sawyer and Vette, 1976, NSSDC/WDC-A-R&S 76-06. Both are in `THIRD_PARTY_NOTICES`.
* **What the project does:** `scripts/build_radiation_data.py` checks the tape files by SHA-256, puts one card on a line and sorts the cards by their printed number. It changes no value.

## 12. IGRF-14 coefficients: VERIFIED

Used: `spacemissionstudio/data/radiation/igrf14coeffs.txt`, in the
repository, the wheel and the installers. The file is not changed.

* Source: <https://www.ngdc.noaa.gov/IAGA/vmod/coeffs/igrf14coeffs.txt> (NOAA NCEI hosts it for IAGA Division V, Working Group V-MOD).
* Terms: IAGA's own release, <https://zenodo.org/records/14012303> (Version v1, 22 November 2024), has the file `igrf14coeffs.txt` under "Creative Commons Attribution 4.0 International" (read 2026-12-25 from a stored copy of the page). NCEI's page states no terms for the coefficients.
* CC BY 4.0 permits redistribution with the credit, the licence and a note of changes. The credit, the DOI and the text of the licence are in `THIRD_PARTY_NOTICES`; the text is also beside the file.
* **Open (small):** compare the checksum with the file on Zenodo. The host was not reachable from the build environment.

## 13. NASA trapped electron maps AE8 MIN and AE8 MAX: never bundled

* SPDF's public catalogue does not have them (its whole file list was searched on 2026-12-25). The folders beside AP8 have older maps only.
* NASA's package `radbelt` 0.1.8 (<https://pypi.org/project/radbelt/>) contains them, under the NASA Open Source Agreement 1.3. That agreement keeps its own terms on each copy, which do not agree with the EUPL. So the files are in no package and not in the repository, tests included.
* **What the project does:** the app downloads the two files, and none of the package's code, when the user asks. It shows the source and the licence first, and accepts only files with the pinned SHA-256. Without them the analysis works for protons and says that the electrons are missing. `ELECTRON_SOURCE` in `engine/radiation_belts.py` is the one place that names the source.

## 14. NIST depth-dose tables of SHIELDOSE-2: VERIFIED

Used: `spacemissionstudio/data/radiation/protbas2.txt` and `elbrbas2.txt`,
in the repository, the wheel and the installers. They are the numbers of
the two data files of NIST's program SHIELDOSE-2. No code of the program is
used.

* Source: S. M. Seltzer, *Updated calculations for routine space-shielding radiation dose estimates: SHIELDOSE-2*, NISTIR 5477, National Institute of Standards and Technology, December 1994, <https://nvlpubs.nist.gov/nistpubs/Legacy/IR/nistir5477.pdf>. The author was an employee of NIST. The work was done for NASA.
* Terms of the report (read 2026-12-26): "The software for SHIELDOSE-2 should be considered as open" (quotation).
* Terms of NIST for its data and works: <https://www.nist.gov/open/license>, read 2026-12-26 from a stored copy of the page. Works of NIST employees are "not subject to copyright protection in the United States" (17 U.S.C. 105). For other countries, NIST gives a royalty-free right to use, copy, change and distribute them. It asks for an acknowledgement of NIST and a note of changes, and gives no warranty. Both are in `NIST_TABLES.txt` beside the files and in `THIRD_PARTY_NOTICES`.
* The page makes one exception, NIST's Standard Reference Data (15 U.S.C. 290e). Neither the page nor the report says that SHIELDOSE-2 is part of it.
* The path of the numbers: NIST does not have the two files online. The IRBEM library (LGPL) has their numbers in its file `prot_and_elbr_bas2.f`, and the source package of SpacePy 0.8.0 on PyPI contains that file. The project takes the numbers only, and no code, comments or text of IRBEM or SpacePy. A number of NIST in a different file stays a number of NIST.
* **What the project does:** `scripts/build_shielding_data.py` checks the package by SHA-256, reads the numbers and writes them in the order of NIST's files. It changes no number. Two tables of the bremsstrahlung have their places exchanged for ten materials, because NIST's file has them in the wrong order (NASA/TM-20230010640, section 7.1.4).
* **Open (small):** a comparison with NIST's original files, if somebody has them.

## 15. Gravity fields of the Moon, Venus, Mercury and Jupiter: VERIFIED

Used: the four files of `spacemissionstudio/data/gravity/`, in the
repository, the wheel and the installers. The README beside them has the
sources and the changes.

* **Moon (GRGM900C, NASA GSFC) and Venus (MGNP180U, JPL).** Source: `application/data/gravity/luna/grgm900c.cof` and `venus/MGNP180U.cof` of NASA's General Mission Analysis Tool, <https://github.com/0h3xn4/GMAT_forked> at `cecc225`. Terms: GMAT's `License.txt`, the Apache License 2.0, read 2026-12-26. GMAT's repository states no other terms for its data folder, and the two files have no terms of their own. Apache-2.0 permits redistribution with the licence and a note of the changes: the text is `spacemissionstudio/engine/GMAT_LICENSE.txt`, and the changes are in the README.
* **Mercury (HgM008, NASA GSFC).** Source: `ggmes_100v08_sha.tab` of the MESSENGER radio science archive (data set MESS-H-RSS/MLA-5-SDP-V1.0) at the Geosciences Node of NASA's Planetary Data System, <https://pds-geosciences.wustl.edu/messenger/mess-h-rss_mla-5-sdp-v1/messrs_1001/data/shadr/>. Terms: "Data sets archived in the PDS are in the public domain." (<https://pds-geosciences.wustl.edu/faq.html>, read 2026-12-26). The same page asks for a citation: Genova et al., 2019, Geophys. Res. Lett., doi:10.1029/2018GL081135. The label of the file has no terms of its own, and names NASA Goddard Space Flight Center as the producer.
* **Jupiter (JUP365, JPL).** Nine terms, the GM and the reference radius, from the comments of NAIF's kernel `jup365.bsp` (`jup365.cmt`, item 1). They are normalised, and the README names the change.
* **What the project does:** `scripts/build_gravity_data.py` checks the source files by SHA-256 and writes the four files. The **Reference data** window checks them against their SHA-256.

## 16. Maps of the planets and the Moon in the 3D View: VERIFIED

Used: `mars_*.jpg`, `mercury_*.jpg`, `venus_*.jpg`, `moon_*.jpg` and
`jupiter_*.jpg` in `gui/assets/mission_view/`, in the repository, the wheel
and the installers.

* **Mars, Mercury, Venus and the Moon.** Source: mosaics of the USGS Astrogeology Science Center. The page of each map has the access constraint "public domain" (read 2026-12-27). Mars: <https://astrogeology.usgs.gov/search/map/mars_viking_global_color_mosaic_925m>. Mercury: <https://astrogeology.usgs.gov/search/map/mercury_messenger_mdis_global_color_mosaic_665m>. Venus: <https://astrogeology.usgs.gov/search/map/venus_magellan_global_c3_mdir_mosaic_2025m>. Moon: <https://astrogeology.usgs.gov/search/map/moon_lro_lroc_wac_global_morphology_mosaic_100m>.
* The pages of Mercury and the Moon ask to cite the authors (Arizona State University). The other two have no use constraint. The colourised Venus map of the same site has no page with terms, so the project does not use it.
* **Jupiter.** Source: PIA07782, <https://science.nasa.gov/photojournal/cassinis-best-maps-of-jupiter-cylindrical-map/>, credit "NASA/JPL/Space Science Institute". JPL's image use policy, <https://www.jpl.nasa.gov/jpl-image-use-policy/> (read 2026-12-27), allows any purpose without prior permission. It asks for the credit line. It does not allow the insignia or a suggestion of endorsement.
* **What the project does:** ships resized JPEG copies made by `scripts/prepare_mission_view_textures.py` from originals checked by SHA-256 (`docs/THIRD_PARTY_ASSETS.md`). The credits and the changes are in `PLANET_IMAGES.txt` beside the images and in `THIRD_PARTY_NOTICES`.
