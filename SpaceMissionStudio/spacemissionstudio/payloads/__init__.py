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
"""What the payloads of a scenario give (``schema.payloads``, decisions PAY-1 to PAY-6;
``docs/models/payload-camera.md``), beside the run. Numpy only.

* :mod:`.geometry`: a payload that looks down from one altitude, over a sphere.
* :mod:`.optical`: resolution, signal-to-noise ratio, sharpness and data of a camera.
* :mod:`.design`: the design case of a payload of any kind, as rows of values.
* :mod:`.over_run`: what a payload saw along a run's recorded orbit and attitude.
* :mod:`.outline`: the edge of what it sees, as directions in the body frame.
"""
