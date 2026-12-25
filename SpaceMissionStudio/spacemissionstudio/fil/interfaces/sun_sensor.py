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
"""The Sun sensor interface, version 1 (slice FIL-32, phase P2c of design
section 15.1). The firmware processes the coarse Sun sensors: it turns
each cell's current into the Sun's direction in the body frame and says
whether it is valid.

Up to :data:`CELLS_MAX` cells, one array element each; ``num_cells`` in
the configuration says how many are fitted. Cell ``i``'s normal is
``normal_B[3 i]`` to ``normal_B[3 i + 2]``. Status bits of
``status_flags``: see :data:`STATUS_BITS`.
"""

from __future__ import annotations

from .core import Interface, Signal, register

CELLS_MAX = 8  # [-] the array size of each per-cell signal
#: The bits of ``status_flags`` that the test criteria read; bits 8 to 31 are the user's own.
STATUS_BITS = {"no_sun": 0, "degraded": 1, "cell_fault": 2, "internal_fault": 5}
#: The header's constants (``fil.codegen.constants``).
CONSTANTS = tuple((f"FIL_CSS_STATUS_{name.upper()}", f"(1u << {bit})", f"status_flags bit {bit}")
                  for name, bit in STATUS_BITS.items()) + (
    ("FIL_CSS_CELLS_MAX", f"{CELLS_MAX}u", "the array size of each per-cell signal"),)

SUN_SENSOR_V1 = register(Interface(
    kind="sun_sensor",
    version=1,
    title="Sun sensors, version 1",
    prefix="css",
    description=("The coarse Sun sensors' processing: each cell's current in; the Sun's direction in the body "
                 "frame, its validity and the cells used out."),
    default_rate_hz=5.0,  # [Hz]
    min_rate_hz=0.1,  # [Hz]
    max_rate_hz=100.0,  # [Hz]
    config=(
        Signal("rate_ns", "uint64_t", "[ns]", "The device period: the time between two steps",
               "10 000 000 to 10 000 000 000"),
        Signal("num_cells", "uint32_t", "[-]", "How many cells are fitted; the arrays' first elements", "1 to 8"),
        Signal("full_sun_current_A", "float", "[A]", "A cell's current in full Sun along its normal",
               "more than 0"),
        Signal("normal_B", "float", "[-]", "Each cell's unit normal in the body frame: cell i at 3 i to 3 i + 2",
               count=3 * CELLS_MAX),
        Signal("fov_half_deg", "float", "[deg]", "Each cell's field of view, half the cone's angle",
               "0 to 90", count=CELLS_MAX),
    ),
    inputs=(
        Signal("time_ns", "uint64_t", "[ns]", "Simulation time since the reset"),
        Signal("cell_current_A", "float", "[A]", "Each cell's current", "0 or more", count=CELLS_MAX),
    ),
    outputs=(
        Signal("sun_vector_B", "float", "[-]", "The Sun's unit direction in the body frame", count=3),
        Signal("valid", "uint32_t", "[-]", "1: sun_vector_B holds the Sun's direction; 0: no Sun", "0 or 1"),
        Signal("cells_used", "uint32_t", "[-]", "How many cells the direction came from", "0 to 8"),
        Signal("status_flags", "uint32_t", "[-]", "Bits: 0 no Sun, 1 degraded (fewer than three cells), 2 cell "
               "fault, 5 internal fault, 8 to 31 your own"),
    ),
    telemetry=(
        Signal("debug", "float", "[-]", "Your own values: plotted, not judged", count=8),
    ),
    notes=(
        "The order inside a step: Basilisk's coarseSunSensor cells sample the Sun at the step's time, the "
        "firmware turns their currents into the Sun's direction, and the bench compares it with the truth of "
        "that time.",
        "A cell's current is full_sun_current_A times the cosine of the Sun's angle from its normal, with its "
        "noise; 0 outside its field of view and in shadow.",
        "Each output must be written in each step, or the step counts as not written.",
    ),
    constants=CONSTANTS,
))
