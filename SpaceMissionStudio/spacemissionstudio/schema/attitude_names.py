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
"""The names of the attitude modes, without any other module of the
schema, so that every section can check one."""

from __future__ import annotations

SUPPORTED_FSW_MODES = ("inertial3D", "hillPoint", "velocityPoint", "sunSafePoint", "locationPointing",
                       "attitudeTimeline", "spinStabilised", "momentumBias")
# Schema 19 (42 review I42-09, engine.attitude_modes): the two modes whose
# controller is SMS's own instead of mrpFeedback.
SCHEMA_18_FSW_MODES = ("spinStabilised", "momentumBias")

#: The attitude modes a run can be in without a guidance mode of its own: an operations plan's pointing modes
#: (``operations.execution.MODES``); comms pointing switches between "sun" and "station".
PLAN_ATTITUDE_MODES = ("sun", "nadir", "target", "station", "inertial")

#: The attitude modes a hold power can be given for (``budgets.run.pointing_loads``).
HOLD_MODES = SUPPORTED_FSW_MODES + PLAN_ATTITUDE_MODES
