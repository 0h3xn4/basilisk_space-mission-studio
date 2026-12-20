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
#
#
#


"""Firmware in the loop (FIL): build the user's own C code and test it
against a simulated device (``docs/developer/firmware-in-the-loop-design.md``,
decisions FIL-1 to FIL-12).

* :mod:`.compilers` -- find, identify and probe the C compilers of this
  computer, and keep the user's choice (decision FIL-1, slice FIL-02).
* :mod:`.flags` -- the flag profiles and the refused flags (slice FIL-04).
* :mod:`.build` -- snapshot, parallel compile, link, probe, build key,
  reuse and ``build.json`` (slices FIL-04, FIL-05).
* :mod:`.diagnostics` -- compiler output as findings (slice FIL-05).
* :mod:`.export_build` -- build an exported flight software in the app
  (FSW review slice SW-06).
* :mod:`.guard` -- the process guard: limits, a clean environment, a Job
  Object, a network namespace, an output cap (slice FIL-07).
* :mod:`.interfaces` -- the device interfaces as data, one module per
  device (slices FIL-12, FIL-13); :mod:`.codegen` writes their C files and
  ICD; :mod:`.device_build` builds a device firmware.
* :mod:`.plants` -- plant models Basilisk does not have: the wheel's motor
  drive (slice FIL-14).
* :mod:`.device_bridge` -- one session with one device firmware;
  :mod:`.bench` -- the wheel bench (slice FIL-15).
* :mod:`.metrics` -- the metric library; :mod:`.cases` -- profiles,
  criteria and verdicts (slice FIL-16); :mod:`.library` -- the standard
  cases of each interface (slice FIL-17).
* :mod:`.report` -- the report, its offline HTML page and the evidence
  folder (slice FIL-18).
"""
