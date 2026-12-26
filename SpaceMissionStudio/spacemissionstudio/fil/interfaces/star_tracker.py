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
"""The star tracker interface, version 1 (slice FIL-32, phase P2f of
design section 15.1). The firmware handles one star tracker's frames: it
checks each frame's quaternion, age and the tracker's own status, turns
the case's attitude into the body's and says whether it is valid.

Quaternions are scalar first: ``q[0]`` is the scalar. ``q_case`` is the
inertial-to-case attitude that the tracker sends; ``q_BC`` in the
configuration turns the case into the body. ``q_BN`` comes out with its
scalar 0 or more. Status bits of ``status_flags``: see
:data:`STATUS_BITS`.
"""

from __future__ import annotations

from .core import Interface, Signal, register

#: The bits of ``status_flags`` that the test criteria read; bits 8 to 31 are the user's own.
STATUS_BITS = {"stale": 0, "tracker_invalid": 1, "norm_error": 2, "jump": 3, "internal_fault": 5}
#: The header's constants (``fil.codegen.constants``).
CONSTANTS = tuple((f"FIL_ST_STATUS_{name.upper()}", f"(1u << {bit})", f"status_flags bit {bit}")
                  for name, bit in STATUS_BITS.items()) + (
    ("FIL_ST_TRACKER_NOT_TRACKING", "(1u << 0)", "st_status bit 0: the tracker has no attitude"),)

STAR_TRACKER_V1 = register(Interface(
    kind="star_tracker",
    version=1,
    title="Star tracker, version 1",
    prefix="st",
    description=("A star tracker's frame handling: each frame's quaternion, time tag and status in; the body's "
                 "checked attitude and its validity out."),
    default_rate_hz=5.0,  # [Hz]
    min_rate_hz=0.1,  # [Hz]
    max_rate_hz=100.0,  # [Hz]
    config=(
        Signal("rate_ns", "uint64_t", "[ns]", "The device period: the time between two steps",
               "10 000 000 to 10 000 000 000"),
        Signal("q_BC", "float", "[-]", "The case-to-body turn, scalar first", count=4),
        Signal("max_age_ns", "uint64_t", "[ns]", "The oldest frame the firmware may use", "more than 0"),
        Signal("norm_tolerance", "float", "[-]", "The largest |norm - 1| of a frame's quaternion", "more than 0"),
        Signal("max_jump_deg", "float", "[deg]", "The largest turn between two frames that the firmware accepts",
               "more than 0"),
    ),
    inputs=(
        Signal("time_ns", "uint64_t", "[ns]", "Simulation time since the reset"),
        Signal("frame_time_ns", "uint64_t", "[ns]", "The newest frame's time tag"),
        Signal("q_case", "float", "[-]", "The newest frame's inertial-to-case quaternion, scalar first; either "
               "sign", count=4),
        Signal("frame_count", "uint32_t", "[-]", "The tracker's frame counter: one more for each new frame"),
        Signal("st_status", "uint32_t", "[-]", "The tracker's own status word: bit 0 not tracking; 0 when it "
               "tracks"),
    ),
    outputs=(
        Signal("q_BN", "float", "[-]", "The body's inertial-to-body quaternion, scalar first and 0 or more",
               count=4),
        Signal("valid", "uint32_t", "[-]", "1: q_BN holds the attitude; 0: it does not", "0 or 1"),
        Signal("status_flags", "uint32_t", "[-]", "Bits: 0 stale frame, 1 the tracker is not tracking, 2 norm "
               "error, 3 jump, 5 internal fault, 8 to 31 your own"),
    ),
    telemetry=(
        Signal("debug", "float", "[-]", "Your own values: plotted, not judged", count=8),
    ),
    notes=(
        "The order inside a step: Basilisk's starTracker samples the attitude at the step's time, with its "
        "noise; the bench sends its quaternion as the newest frame; the firmware checks it, and the bench "
        "compares the result with the truth of that time.",
        "A quaternion and its negative are the same attitude: the frame may come with either sign.",
        "Each output must be written in each step, or the step counts as not written.",
    ),
    constants=CONSTANTS,
))
