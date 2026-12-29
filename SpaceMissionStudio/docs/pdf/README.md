# PDF editions

The SpaceMissionStudio documents as PDF files, to read offline, print or
send. Each PDF has a cover, a document control page, contents with page
numbers, bookmarks and links.

**The installers carry them** (decision PDF-29). The .deb puts them in
`/usr/share/doc/spacemissionstudio/pdf/`. The Windows setup puts them in
the `docs` folder of the installation, with a Start Menu shortcut
"SpaceMissionStudio Documents (PDF)". In the app, Help › PDF documents
opens that folder. A release has no separate PDF files.

**These PDFs match the last release.** The cover of each PDF shows the
software version and the commit that it was built from. The Markdown
sources are the reference, and they are current. A change after the
release is in the Markdown; the PDFs get it at the next release.
The developer guide tells how to
[build a PDF from the current text](../developer/README.md#4-generated-files-regenerate-never-edit).

## User and reference documents

| Document | ID | Pages | What it contains |
|---|---|---|---|
| [User Manual](SMS-UM.pdf) | SMS-UM | 150 | How to use the app, from the first run to each feature; annexes: getting started, troubleshooting, FAQ, tips, glossary |
| [How-to Guide](SMS-HOWTO.pdf) | SMS-HOWTO | 193 | One task in each chapter, with the clicks and the commands |
| [Models and Methods Reference](SMS-MMR.pdf) | SMS-MMR | 214 | How each model calculates: its rules with value, unit and source, and its assumptions |
| [Reference Guide](SMS-REF.pdf) | SMS-REF | 81 | The Python API, where each feature is, the capabilities and limits, the network use, the data and standards |
| [Input and Output Formats](SMS-IOF.pdf) | SMS-IOF | 7 | The files that the app reads and writes, for exchange with other tools |
| [Developer Guide](SMS-DEV.pdf) | SMS-DEV | 192 | Set-up, tests, releases, the architecture and the design of the features |

## ECSS documents

The documents of [`compliance/docs`](../../compliance/README.md), each
with its own issue and DRD.

| Document | ID | Pages | What it contains |
|---|---|---|---|
| [Interface Control Document](SMS-ICD.pdf) | SMS-ICD | 142 | The interfaces of the app; annexes: the scenario file fields and the command-line interface |
| [Software Requirements Specification](SMS-SRS.pdf) | SMS-SRS | 22 | The requirements, each with its source |
| [Coordinate Systems Document](SMS-CSD.pdf) | SMS-CSD | 12 | The coordinate systems and time scales, one section for each frame |
| [Software Design Document](SMS-SDD.pdf) | SMS-SDD | 87 | The design; annex: the component descriptions |
| [Software User Manual](SMS-SUM.pdf) | SMS-SUM | 13 | The ECSS user manual: the purpose of the app, an overview and its operation |
| [Software Development Plan](SMS-SDP.pdf) | SMS-SDP | 13 | How the software is developed, with the configuration management |
| [Software Product Assurance Plan](SMS-SPAP.pdf) | SMS-SPAP | 9 | The product assurance plan, an outline |
| [Software Maintenance Plan](SMS-SMP.pdf) | SMS-SMP | 9 | How the software is maintained and released |
| [Software Verification Plan](SMS-SVerP.pdf) | SMS-SVerP | 8 | How the software is verified |
| [Software Validation Plan](SMS-SValP.pdf) | SMS-SValP | 9 | How the software is validated |
| [Software Unit and Integration Test Plan](SMS-SUITP.pdf) | SMS-SUITP | 620 | The test plan; annex: the unit and integration test cases |
| [Software Validation Specification](SMS-SVS.pdf) | SMS-SVS | 13 | The validation tests; annex: the validation test cases |
| [Software Verification Report](SMS-SVR.pdf) | SMS-SVR | 10 | The results of the verification |
| [Software Reuse File](SMS-SRF.pdf) | SMS-SRF | 10 | The software that the app reuses, its evaluation and the corrective actions |
| [Software Product Assurance Milestone Report](SMS-SPAMR.pdf) | SMS-SPAMR | 7 | The product assurance status: the verification, the standards, the metrics and the tests |
| [Software Release Document](SMS-SRelD.pdf) | SMS-SRelD | 104 | The contents, known problems and records of each release |

## How they are kept current

Each release rebuilds the 22 PDFs after its version step
([Releasing](../developer/releasing.md), section 3). The build writes
the page counts into this table. `tests/test_pdf_docs.py` fails when a
PDF is missing, is 10 000 KiB or larger, or shows another version than
the release on its cover.
