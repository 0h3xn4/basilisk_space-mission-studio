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

"""A run on the Software Bus of NASA cFS, the open flight software framework
(docs/cfs/CFS_PLAN.md). The user builds and starts cFS; the app has none of
its code. The messages go through CI_LAB and TO_LAB, two apps of the cFS
bundle, which take and send UDP datagrams.

* :mod:`.messages`: the message IDs, and what the adapter takes.
* :mod:`.flight_software`: the ports, parameters and modules of a built run.
* :mod:`.control`: cFS before a run: is it there, which version, how quick.
* :mod:`.session`: joins a run with cFS.
* :mod:`.report`: what the link did, for a person.

In a step only the modules in C++ run (``cpp/cfs``, decision NP-1). Without
a session a run has none of them."""
