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

r"""
Scenario schema migrations: one function per version bump, applied in
order by :func:`migrate` so a scenario file written by an older version of
this tool keeps loading correctly.

Adding a migration
-------------------
When a change to ``schema.scenario`` would break older files (a field
renamed/removed/re-typed -- purely *additive* fields with a sensible
default do NOT need a migration, since ``from_dict`` already tolerates
missing keys via dataclass defaults):

1. Bump ``schema.scenario.CURRENT_SCHEMA_VERSION`` by one.
2. Add a ``_migrate_<old>_to_<new>(data: dict) -> dict`` function here that
   transforms a raw dict at the OLD version into one valid at the NEW
   version, and sets ``data["schema_version"] = <new>``.
3. Register it in ``MIGRATIONS`` keyed by the OLD version number.

:func:`migrate` then walks forward one step at a time from whatever
version the file declares up to ``CURRENT_SCHEMA_VERSION``, so a very old
file still loads even after several schema versions have shipped.
"""

import copy
from collections.abc import Callable

from .base import CURRENT_SCHEMA_VERSION, ScenarioValidationError


def _migrate_1_to_2(data: dict) -> dict:
    """v1 -> v2: ``SpaceWeatherConfig.source`` dropped ``"celestrak"`` --
    the closed-off/offline policy change removed this app's own ability
    to fetch it automatically at RUN time (see ``engine.spaceweather``'s
    own "Closed-off/offline policy" docstring); it is no longer a valid
    ``source`` value at all. ``"celestrak"`` was also the v1 DEFAULT, so
    this covers essentially every scenario file ever saved by an older
    version of this tool, not just ones that explicitly chose it.

    Rewrites ``space_weather.source == "celestrak"`` to ``"synthetic"``
    -- the same safe, always-available, no-file/no-network default this
    tool itself now falls back to. A ``"conservative"`` activity_level
    paired with the old ``"celestrak"`` source is downgraded to
    ``"nominal"`` too: ``"conservative"`` is now ``"local_file"``-only
    (see ``SpaceWeatherConfig``'s own docstring), so migrating only
    ``source`` would otherwise still leave a file that LOADS fine but
    fails the moment it's actually resolved at run time, with no schema
    -level warning anywhere along the way.
    """
    space_weather = data.get("space_weather")
    if isinstance(space_weather, dict) and space_weather.get("source") == "celestrak":
        space_weather["source"] = "synthetic"
        if space_weather.get("activity_level") == "conservative":
            space_weather["activity_level"] = "nominal"
    data["schema_version"] = 2
    return data


def _migrate_2_to_3(data: dict) -> dict:
    """v2 -> v3: ``SpaceWeatherConfig.source`` dropped ``"synthetic"``
    (user requirement: real space-weather data only). It was the v2
    default, so it covers most older files. Rewrites it to ``"bundled"``:
    the real CelesTrak data shipped with the app."""
    space_weather = data.get("space_weather")
    if isinstance(space_weather, dict) and space_weather.get("source") == "synthetic":
        space_weather["source"] = "bundled"
    data["schema_version"] = 3
    return data


def _migrate_3_to_4(data: dict) -> dict:
    """v3 -> v4: ``SpaceWeatherConfig.activity_level`` and
    ``activity_percentile`` removed. "conservative" held F10.7/Ap at a
    percentile of the historical record; it now means what ESA AD10 Sec.
    5.9 prescribes, NASA MSFC's 95th-percentile prediction, so it becomes
    ``forecast_percentile = 95``."""
    space_weather = data.get("space_weather")
    if isinstance(space_weather, dict):
        if space_weather.pop("activity_level", None) == "conservative":
            space_weather["forecast_percentile"] = 95.0
        space_weather.pop("activity_percentile", None)
    data["schema_version"] = 4
    return data


def _migrate_4_to_5(data: dict) -> dict:
    """v4 -> v5: a spacecraft can have a ``budgets`` section (the equipment
    list, the system modes and the static power budget;
    ``schema/budgets.py``, decision B-01). The section is new and optional,
    so a version 4 file has none, and nothing else changes: the step only
    sets the version. Version 5 marks the files that 2.10.0 and earlier
    cannot read."""
    data["schema_version"] = 5
    return data


def _migrate_5_to_6(data: dict) -> dict:
    """v5 -> v6: the Monte Carlo section can hold ``requirements`` on the
    runs' outcomes (decision MC-4 of the Monte Carlo plan). The list is new
    and optional, so a version 5 file has none, and nothing else changes:
    the step only sets the version, as the step to 5 did. Version 6 marks
    the files that 2.13.1 and earlier cannot read."""
    data["schema_version"] = 6
    return data


def _migrate_6_to_7(data: dict) -> dict:
    """v6 -> v7: the Monte Carlo section can hold a batch ``seed``, and a
    spacecraft's thermal Monte Carlo a ``confidence`` (Monte Carlo plan B1
    and B4, decisions MC-20 and MC-22). Both are new and optional, so a
    version 6 file has neither, and nothing else changes: the step only
    sets the version, as the step to 6 did. Version 7 marks the files that
    2.14.2 and earlier cannot read."""
    data["schema_version"] = 7
    return data


def _migrate_7_to_8(data: dict) -> dict:
    """v7 -> v8: a Monte Carlo dispersion can be ``density_scale``, a scale
    on the atmospheric density that drag reads, with an empty
    ``spacecraft`` (Monte Carlo plan C1, decision MC-37). The quantity is
    new, so a version 7 file has none, and nothing else changes: the step
    only sets the version, as the steps to 6 and 7 did. Version 8 marks the
    files that 2.15.0 and earlier cannot read."""
    data["schema_version"] = 8
    return data


def _migrate_8_to_9(data: dict) -> dict:
    """v8 -> v9: a Monte Carlo dispersion can be ``burn_magnitude_error`` or
    ``burn_direction_error``, the execution errors of a spacecraft's burns
    (Monte Carlo plan C1, decision MC-42). The quantities are new, so a
    version 8 file has none, and nothing else changes: the step only sets the
    version, as the steps to 6, 7 and 8 did. Version 9 marks the files that
    2.21.0 and earlier cannot read."""
    data["schema_version"] = 9
    return data


def _migrate_9_to_10(data: dict) -> dict:
    """v9 -> v10: a scenario can hold a ``scenario_id``, which study the file
    is (audit HF-06); the app lists a file's earlier runs by it. It is new
    and optional, so a version 9 file has none, and nothing else changes:
    the step only sets the version, as the steps to 6 to 9 did. The app
    gives a file its ID when it is next saved. Version 10 marks the files
    that 2.25.0 and earlier cannot read."""
    data["schema_version"] = 10
    return data


def _migrate_10_to_11(data: dict) -> dict:
    """v10 -> v11: a solar array can sit on a drive: ``drive``
    ("sun_tracking" turns it toward the Sun), ``drive_max_rate_deg_s`` and
    ``drive_initial_angle_deg`` (42 review I42-05, decision SAD-1). They
    are new and optional, so a version 10 file has none and its arrays
    stay fixed as before, and nothing else changes: the step only sets the
    version, as the steps to 6 to 10 did. Version 11 marks the files that
    2.29.0 and earlier cannot read."""
    data["schema_version"] = 11
    return data


def _migrate_11_to_12(data: dict) -> dict:
    """v11 -> v12: a scenario can hold ``links``, radio links between two
    terminals (crosslinks, downlinks and uplinks with Doppler; decision
    XL-1). The list is new and optional, so a version 11 file has none, and
    nothing else changes: the step only sets the version, as the steps to 6
    to 11 did. Version 12 marks the files that 2.29.0 and earlier cannot
    read."""
    data["schema_version"] = 12
    return data


def _migrate_12_to_13(data: dict) -> dict:
    """v12 -> v13: a spacecraft can fly an ``attitude_timeline`` with
    ``fsw_mode: "attitudeTimeline"`` (pointing entries that start at a time
    or at an event; 42 review I42-01, decision AT-1). Both are new and
    optional, so a version 12 file has neither, and nothing else changes:
    the step only sets the version, as the steps to 6 to 12 did. Version 13
    marks the files that the versions before it cannot read."""
    data["schema_version"] = 13
    return data


def _migrate_13_to_14(data: dict) -> dict:
    """v13 -> v14: an orbit can be a libration-point orbit: ``type``
    "libration_point" with ``libration_system``, ``libration_point``,
    ``libration_family``, ``libration_branch``, ``libration_amplitude_km``
    and ``libration_phase_deg`` (42 review I42-12, decisions LP-1 to
    LP-14). They are new and written only for that type, so a version 13
    file has none, and nothing else changes: the step only sets the
    version, as the steps to 6 to 13 did. Version 14 marks the files that
    the versions before it cannot read."""
    data["schema_version"] = 14
    return data


def _migrate_14_to_15(data: dict) -> dict:
    """v14 -> v15: a spacecraft can hold ``control_design``, the bandwidth
    (``natural_frequency_hz``), ``damping_ratio`` and ``inertia_axis``
    that its attitude gains K and P were worked out from (42 review
    I42-02 step 2, decision GD-1). It is new, optional and written only
    when set, so a version 14 file has none, and nothing else changes: the
    step only sets the version, as the steps to 6 to 14 did. Version 15
    marks the files that the versions before it cannot read."""
    data["schema_version"] = 15
    return data


def _migrate_15_to_16(data: dict) -> dict:
    """v15 -> v16: ``sim_settings.integrator`` can be "dp87", the
    Prince-Dormand 8(7) integrator for long orbit-only runs (decisions
    LRI-1 to LRI-6). A version 15 file never holds it, and nothing else
    changes: the step only sets the version, as the steps to 6 to 15 did.
    Version 16 marks the files that the versions before it cannot read."""
    data["schema_version"] = 16
    return data


def _migrate_16_to_17(data: dict) -> dict:
    """v16 -> v17: a spacecraft's 3D model can hold ``joints``, hinges
    that turn its parts (model editor review slice S13, decisions ART-1 to
    ART-9). A version 16 file holds none, and nothing else changes: the
    step only sets the version. Version 17 marks the files that the
    versions before it cannot read."""
    data["schema_version"] = 17
    return data


def _migrate_17_to_18(data: dict) -> dict:
    """v17 -> v18: three more sensor kinds, ``gnss_receiver``,
    ``fine_sun_sensor`` and ``accelerometer`` (42 review I42-07), and a
    navigation error's optional ``blinded_drift_deg_h``, the attitude drift
    while every star tracker is blinded (I42-08; decisions SEN-1 to SEN-8).
    A version 17 file has neither, and nothing else changes: the step only
    sets the version. Version 18 marks the files that the versions before
    it cannot read."""
    data["schema_version"] = 18
    return data


def _migrate_18_to_19(data: dict) -> dict:
    """v18 -> v19: two attitude modes with SMS's own controllers,
    ``fsw_mode`` ``spinStabilised`` and ``momentumBias`` (42 review I42-09),
    and the actuator kind ``control_moment_gyro`` (I42-11; decisions ATM-1
    to ATM-8). A version 18 file has none of them, and nothing else
    changes: the step only sets the version. Version 19 marks the files
    that the versions before it cannot read."""
    data["schema_version"] = 19
    return data


def _migrate_19_to_20(data: dict) -> dict:
    """v19 -> v20: a spacecraft's optional ``slosh``, propellant slosh
    modes as spring-mass or pendulum models (42 review I42-10; decisions
    SL-1 to SL-6). A version 19 file has none, and nothing else changes:
    the step only sets the version. Version 20 marks the files that the
    versions before it cannot read."""
    data["schema_version"] = 20
    return data


def _migrate_20_to_21(data: dict) -> dict:
    """v20 -> v21: the ``space_weather.atmosphere_model`` value
    ``"jacchia_roberts"`` (GMAT's Jacchia-Roberts, ported; 42 review
    I42-14, decisions JR-1 to JR-7). A version 20
    file has none of it, and nothing else changes: the step only sets the
    version. Version 21 marks the files that the versions before it cannot
    read."""
    data["schema_version"] = 21
    return data


def _migrate_21_to_22(data: dict) -> dict:
    """v21 -> v22: a spacecraft's ``facet_shadowing`` (the facets shaded by
    the 3D model; 42 review I42-16, decisions FS-1 to FS-9). A version 21
    file has none of it, and nothing else changes: the step only sets the
    version. Version 22 marks the files that the versions before it cannot
    read."""
    data["schema_version"] = 22
    return data


def _migrate_22_to_23(data: dict) -> dict:
    """v22 -> v23: the scenario can have a ``firmware`` section, the
    firmware projects of the firmware-in-the-loop bench (schema.firmware,
    decisions FWS-1 to FWS-9). A version 22 file never holds it, and an
    empty section is not written: the step only sets the version, as the
    steps to 6 to 22 did. Version 23 marks the files that the versions
    before it cannot read."""
    data["schema_version"] = 23
    return data


def _migrate_23_to_24(data: dict) -> dict:
    """v23 -> v24: a libration-point orbit can be at L3, L4 or L5, and of
    the "lissajous" or "short_period" family; a Lissajous orbit has the
    new ``libration_y_amplitude_km`` and ``libration_z_phase_deg``
    (follow-up FU-LP, decisions LP-15 to LP-17); a spacecraft can have a
    ``libration_station_keeping`` block (LP-19 to LP-22). A version 23
    file holds none of them, and nothing else changes: the step only sets
    the version, as the steps to 6 to 23 did. Version 24 marks the files
    that the versions before it cannot read."""
    data["schema_version"] = 24
    return data


def _migrate_24_to_25(data: dict) -> dict:
    """v24 -> v25: a link can have a body-fixed antenna at a spacecraft end
    (``tx_``/``rx_antenna_boresight_b`` with ``tx_``/``rx_antenna_beamwidth_deg``)
    and can forward another link's data (``forward_from``) (follow-up
    FU-XL, decisions XL-7 and XL-8). A version 24 file holds none of them,
    and nothing else changes: the step only sets the version, as the steps
    to 6 to 24 did. Version 25 marks the files that the versions before it
    cannot read."""
    data["schema_version"] = 25
    return data


def _migrate_25_to_26(data: dict) -> dict:
    """v25 -> v26: a Sun-tracking solar array can have end stops
    (``drive_min_angle_deg``, ``drive_max_angle_deg``), the drive
    ``sun_tracking_two_axis`` with ``drive_elevation_limit_deg`` and
    ``drive_initial_elevation_deg``, and a ``drive_power_w`` (follow-up
    FU-SAD, decisions SAD-8 to SAD-10). A version 25 file holds none of
    them, and nothing else changes: the step only sets the version, as the
    steps to 6 to 25 did. Version 26 marks the files that the versions
    before it cannot read."""
    data["schema_version"] = 26
    return data


def _migrate_26_to_27(data: dict) -> dict:
    """v26 -> v27: ``sim_settings`` can hold ``environment_task_rate_s``
    and ``fsw_task_rate_s``, the rates of the environment and of the
    attitude flight software (transparency R4, decisions TRATE-1 to
    TRATE-7), ``gravity`` can hold ``central_body_order``, the field's
    order below its degree (decision GO-1), and ``space_weather`` can hold
    ``atmosphere_table_file`` for the table ``user`` (decision AT-1) and
    ``constant_density_kg_m3`` for the model ``constant`` (decision AT-2).
    They are new, optional and written only when set; empty means every
    dynamics step, a full field and the atmospheres as before. A version
    26 file has none, and nothing else changes: the step only sets the
    version. Version 27 marks the files that the versions before it cannot
    read."""
    data["schema_version"] = 27
    return data


def _migrate_27_to_28(data: dict) -> dict:
    """v27 -> v28: a classical_elements orbit can have ``element_frame``
    "body_equator", elements referred to the central body's equator
    (audit 2026-12 SIM-07, decision EF-1). A version 27 file never holds
    it: without the key the elements are EME2000 elements, as before, and
    nothing else changes. Version 28 marks the files that the versions
    before it cannot read."""
    data["schema_version"] = 28
    return data


def _migrate_28_to_29(data: dict) -> dict:
    """v28 -> v29: a scenario can have a ``sweep`` section, a grid of
    chosen values each flown as a run (UXR-S4, decision PS-1). A version
    28 file never holds it, and without it nothing changes. Version 29
    marks the files that the versions before it cannot read."""
    data["schema_version"] = 29
    return data


def _migrate_29_to_30(data: dict) -> dict:
    """v29 -> v30: ``sim_settings`` can hold ``ephemeris``, the planetary
    ephemeris the run reads: "DE430" (the default, as before) or "DE440"
    (transparency R4-15, decisions EPH-1 to EPH-5). Written only when not
    DE430, so a version 29 file has none and reads DE430, as it always
    did. The step only sets the version, as the steps 6 to 29 did."""
    data["schema_version"] = 30
    return data


def _migrate_30_to_31(data: dict) -> dict:
    """v30 -> v31: a scenario can have a ``solve`` section, values to find
    so that goals are met right after labelled Mission Sequence commands
    (UXR-S6, decision TG-1). A version 30 file never holds it, and without
    it nothing changes. Version 31 marks the files that the versions
    before it cannot read."""
    data["schema_version"] = 31
    return data


def _migrate_31_to_32(data: dict) -> dict:
    """v31 -> v32: a scenario can hold ``overrides``, values, messages and
    modules of the built simulation replaced on purpose, each with its
    reason (transparency R6-01, decision OV-1). The list is new and
    optional, so a version 31 file has none and builds as before. The step
    only sets the version, as the steps 6 to 31 did."""
    data["schema_version"] = 32
    return data


def _migrate_32_to_33(data: dict) -> dict:
    """v32 -> v33: a Monte Carlo dispersion can draw a module attribute,
    quantity ``attribute`` with its ``target`` as Run › Pipeline names it
    (transparency R6-19, decision MCA-1). Both are new and optional, so a
    version 32 file has none and runs as before. The step only sets the
    version, as the steps 6 to 32 did."""
    data["schema_version"] = 33
    return data


def _migrate_33_to_34(data: dict) -> dict:
    """v33 -> v34: a spacecraft can have ``earth_radiation_pressure``, the
    push of the Earth's albedo and infrared (decisions ERP-1 to ERP-8). A
    version 33 file never holds it, and without it nothing changes. Version
    34 marks the files that the versions before it cannot read."""
    data["schema_version"] = 34
    return data


def _migrate_34_to_35(data: dict) -> dict:
    """v34 -> v35: ``gravity.central_body_degree`` can be above 0 around the
    Moon, Venus, Mercury and Jupiter, and magnetic devices work around
    Mercury and Jupiter (decisions GF-1 to GF-6). A version 34 file has
    none of it, and nothing else changes: the step only sets the version.
    Version 35 marks the files that the versions before it cannot read."""
    data["schema_version"] = 35
    return data


def _migrate_35_to_36(data: dict) -> dict:
    """v35 -> v36: optional parts of a spacecraft's flight software: its
    ``flight_software`` section (modules, pointing modes and the changes
    between them), the ``commands`` of a ``firmware.sil`` entry and the
    ``source.build`` of a firmware project (decisions FCM-1, CMD-1, OBC-1
    and FCM-8). A version 35 file has none of them, and nothing else
    changes: the step only sets the version. Version 36 marks the files
    that the versions before it cannot read."""
    data["schema_version"] = 36
    return data


def _migrate_36_to_37(data: dict) -> dict:
    """v36 -> v37: a spacecraft's optional ``detumble`` section (B-dot
    detumble with its torque rods, then its attitude control; decisions
    BD-1 to BD-8). A version 36 file has none, and nothing else changes:
    the step only sets the version. Version 37 marks the files that the
    versions before it cannot read."""
    data["schema_version"] = 37
    return data


def _migrate_37_to_38(data: dict) -> dict:
    """v37 -> v38: a ``propagate`` step can stop at more events (the nodes, a
    true anomaly, a height, a distance, a latitude, an eclipse) and a
    ``maneuver`` step can be a finite burn (decisions SE-1 to SE-6 and FB-1
    to FB-8). A version 37 file has neither, and nothing else changes: the
    step only sets the version. Version 38 marks the files that the versions
    before it cannot read."""
    data["schema_version"] = 38
    return data


def _migrate_38_to_39(data: dict) -> dict:
    """v38 -> v39: a spacecraft's optional ``hinged_segments`` and
    ``sliding_segments`` (arms and booms on joints; decisions MB-1 to
    MB-8). A version 38 file has neither, and nothing else changes: the
    step only sets the version. Version 39 marks the files that the versions
    before it cannot read."""
    data["schema_version"] = 39
    return data


def _migrate_39_to_40(data: dict) -> dict:
    """v39 -> v40: a segment of an arm or a boom can be opened by a spring,
    latch and carry solar cells (``drive``, ``latches``, ``cell_area_m2``,
    ``cell_normal_b``, ``cells_covered_until_move``; decisions MB-9 to
    MB-12). A version 39 file has none of them, and their defaults are what
    it did: the step only sets the version. Version 40 marks the files that
    the versions before it cannot read."""
    data["schema_version"] = 40
    return data


def _migrate_40_to_41(data: dict) -> dict:
    """v40 -> v41: two spacecraft can fly joined at their ports, join and
    separate (``dockings``; decisions MB-13 to MB-18). It is written only
    when set, so a version 40 file has none: the step only sets the
    version. Version 41 marks the files that the versions before it cannot
    read."""
    data["schema_version"] = 41
    return data


def _migrate_41_to_42(data: dict) -> dict:
    """v41 -> v42: studies of two bodies that touch (``contact_studies``;
    decisions MB-19 to MB-24). They are written only when set, so a version
    41 file has none: the step only sets the version. Version 42 marks the
    files that the versions before it cannot read."""
    data["schema_version"] = 42
    return data


def _migrate_42_to_43(data: dict) -> dict:
    """v42 -> v43: a docking can have a guided ``approach`` (decisions
    MB-25 to MB-29). It is written only when set, so a version 42 file has
    none: the step only sets the version. Version 43 marks the files that
    the versions before it cannot read."""
    data["schema_version"] = 43
    return data


def _migrate_43_to_44(data: dict) -> dict:
    """v43 -> v44: port 1 of a docking can be on a segment of an arm or a
    boom (``port_1_segment``; decisions MB-30 to MB-33). It is written only
    when set, so a version 43 file has none: the step only sets the
    version. Version 44 marks the files that the versions before it cannot
    read."""
    data["schema_version"] = 44
    return data


def _migrate_44_to_45(data: dict) -> dict:
    """v44 -> v45: the ``payloads`` section (``schema.payloads``; decision
    PAY-1). It is written only when set, so a version 44 file has none: the
    step only sets the version. Version 45 marks the files that the versions
    before it cannot read."""
    data["schema_version"] = 45
    return data


def _migrate_45_to_46(data: dict) -> dict:
    """v45 -> v46: a spacecraft can have a ``ground_link`` (decision GL-18):
    which packets its ground link sends and how often, and the arguments of
    its flight software program's commands. It is written only when set, so
    a version 45 file has none: the step only sets the version. Version 46
    marks the files that the versions before it cannot read."""
    data["schema_version"] = 46
    return data


def _migrate_46_to_47(data: dict) -> dict:
    """v46 -> v47: a spacecraft can have a block ``cfs`` (decision CFS-19):
    the message IDs, the intervals and the time of the NASA cFS that its
    flight software speaks to. It is written only when set, so a version 46
    file has none: the step only sets the version. Version 47 marks the
    files that the versions before it cannot read."""
    data["schema_version"] = 47
    return data


def _migrate_47_to_48(data: dict) -> dict:
    """v47 -> v48: a module of ``flight_software.chain`` can be the user's
    own controller, with its table in ``design`` (decision CTL-7). It is
    written only when set, so a version 47 file has none: the step only sets
    the version. Version 48 marks the files that the versions before it
    cannot read."""
    data["schema_version"] = 48
    return data


def _migrate_48_to_49(data: dict) -> dict:
    """v48 -> v49: a firmware project can be a spacecraft's control law in C,
    with the interface ``control_law`` (decision CTL-9). A version 48 file has
    none: the step only sets the version. Version 49 marks the files that the
    versions before it cannot read."""
    data["schema_version"] = 49
    return data


#: Fields this version no longer has, dropped on load whatever the file's
#: version (step "retired fields"): a spacecraft's and its 3D model's.
#: Files without them also open in versions that still had them (they had
#: defaults), so the schema version did not change.
RETIRED_SPACECRAFT_FIELDS = ("vizard_model_path", "vizard_model_offset_m", "vizard_model_rotation_deg",
                             "vizard_model_scale")
RETIRED_MODEL_FIELDS = ("use_for_vizard",)
RETIRED_STEP = "retired fields"


def drop_retired_spacecraft_fields(spacecraft: dict) -> None:
    """Removes :data:`RETIRED_SPACECRAFT_FIELDS` from one spacecraft's dict."""
    for name in RETIRED_SPACECRAFT_FIELDS:
        spacecraft.pop(name, None)


def drop_retired_model_fields(model: dict) -> None:
    """Removes :data:`RETIRED_MODEL_FIELDS` from one 3D model's dict."""
    for name in RETIRED_MODEL_FIELDS:
        model.pop(name, None)


def _drop_retired_fields(data: dict) -> dict:
    """``data`` with the retired fields of every spacecraft removed."""
    spacecraft = data.get("spacecraft")
    for sc in spacecraft if isinstance(spacecraft, list) else ():
        if isinstance(sc, dict):
            drop_retired_spacecraft_fields(sc)
            if isinstance(sc.get("model"), dict):
                drop_retired_model_fields(sc["model"])
    return data


# {old_version: migration_function}.
MIGRATIONS: dict[int, Callable[[dict], dict]] = {
    1: _migrate_1_to_2,
    2: _migrate_2_to_3,
    3: _migrate_3_to_4,
    4: _migrate_4_to_5,
    5: _migrate_5_to_6,
    6: _migrate_6_to_7,
    7: _migrate_7_to_8,
    8: _migrate_8_to_9,
    9: _migrate_9_to_10,
    10: _migrate_10_to_11,
    11: _migrate_11_to_12,
    12: _migrate_12_to_13,
    13: _migrate_13_to_14,
    14: _migrate_14_to_15,
    15: _migrate_15_to_16,
    16: _migrate_16_to_17,
    17: _migrate_17_to_18,
    18: _migrate_18_to_19,
    19: _migrate_19_to_20,
    20: _migrate_20_to_21,
    21: _migrate_21_to_22,
    22: _migrate_22_to_23,
    23: _migrate_23_to_24,
    24: _migrate_24_to_25,
    25: _migrate_25_to_26,
    26: _migrate_26_to_27,
    27: _migrate_27_to_28,
    28: _migrate_28_to_29,
    29: _migrate_29_to_30,
    30: _migrate_30_to_31,
    31: _migrate_31_to_32,
    32: _migrate_32_to_33,
    33: _migrate_33_to_34,
    34: _migrate_34_to_35,
    35: _migrate_35_to_36,
    36: _migrate_36_to_37,
    37: _migrate_37_to_38,
    38: _migrate_38_to_39,
    39: _migrate_39_to_40,
    40: _migrate_40_to_41,
    41: _migrate_41_to_42,
    42: _migrate_42_to_43,
    43: _migrate_43_to_44,
    44: _migrate_44_to_45,
    45: _migrate_45_to_46,
    46: _migrate_46_to_47,
    47: _migrate_47_to_48,
    48: _migrate_48_to_49,
}


def _diff(before, after, path: str, step: str, out: list) -> None:
    """The values that differ between ``before`` and ``after``, as
    ``{"step", "path", "before", "after"}`` entries in ``out``; a value
    added has no ``before``, one removed no ``after``."""
    if isinstance(before, dict) and isinstance(after, dict):
        for key in sorted(set(before) | set(after), key=str):
            inner = f"{path}.{key}" if path else str(key)
            if key not in after:
                out.append({"step": step, "path": inner, "before": before[key]})
            elif key not in before:
                out.append({"step": step, "path": inner, "after": after[key]})
            else:
                _diff(before[key], after[key], inner, step, out)
    elif isinstance(before, list) and isinstance(after, list) and len(before) == len(after):
        for index, (old, new) in enumerate(zip(before, after)):
            _diff(old, new, f"{path}[{index}]", step, out)
    elif before != after:
        out.append({"step": step, "path": path, "before": before, "after": after})


def migrate(data: dict, changes: list | None = None) -> dict:
    """``data``, a scenario file's JSON, brought up to
    ``CURRENT_SCHEMA_VERSION`` one step at a time. With ``changes``, each
    value a step changed, added or removed is appended to it (``_diff``;
    the version number itself left out): what loading the file changed,
    for the run's provenance (transparency audit, Phase 2c). The retired
    fields are then dropped, at any version, and recorded the same way
    (step :data:`RETIRED_STEP`)."""
    version = data.get("schema_version")
    # bool is a subclass of int in Python (isinstance(True, int) is True),
    # so a malformed file with "schema_version": true/false would
    # otherwise pass this check and silently end up stored as a literal
    # True/False rather than a real version number.
    if not isinstance(version, int) or isinstance(version, bool):
        raise ScenarioValidationError(
            f"schema_version must be an integer, got {version!r}"
        )
    if version > CURRENT_SCHEMA_VERSION:
        raise ScenarioValidationError(
            f"scenario file is schema_version {version}, but this build of SpaceMissionStudio "
            f"only understands up to version {CURRENT_SCHEMA_VERSION} -- upgrade SpaceMissionStudio "
            f"to open it, or use the version that wrote it."
        )
    if version < 1:
        # Version 0 or below was never written; it reported "a bug in
        # SpaceMissionStudio" (audit L29).
        raise ScenarioValidationError(
            f"scenario file is schema_version {version}, but scenario versions start at 1 -- "
            f"this is not a file SpaceMissionStudio wrote; set schema_version to the version that wrote it."
        )
    while version < CURRENT_SCHEMA_VERSION:
        step = MIGRATIONS.get(version)
        if step is None:
            raise ScenarioValidationError(
                f"no migration registered from schema_version {version} to "
                f"{version + 1} -- this indicates a bug in SpaceMissionStudio, not a bad file."
            )
        before = copy.deepcopy(data) if changes is not None else None
        data = step(data)
        if changes is not None:
            found: list = []
            _diff(before, data, "", f"{version} -> {version + 1}", found)
            changes.extend(entry for entry in found if entry["path"] != "schema_version")
        new_version = data.get("schema_version")
        if new_version != version + 1:
            raise ScenarioValidationError(
                f"migration from schema_version {version} did not set schema_version to "
                f"{version + 1} (got {new_version!r}) -- this indicates a bug in the migration."
            )
        version = new_version
    before = copy.deepcopy(data) if changes is not None else None
    data = _drop_retired_fields(data)
    if changes is not None:
        _diff(before, data, "", RETIRED_STEP, changes)
    return data
