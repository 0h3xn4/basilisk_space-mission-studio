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
"""The standard test cases of each device interface (design section 8.7):
``reaction_wheel`` gives RW-01 to RW-11 and the fault cases RW-13 to
RW-16 for the wheel bench, ``magnetorquer`` MTB-01 to MTB-12 for the rods'
bench (slice FIL-30), ``thruster_valve`` THR-01 to THR-11 for the thrusters'
bench (slice FIL-31), and each sensor interface its cases on the sensor
bench (slice FIL-32)."""


def standard_cases(interface, wheel) -> list:
    """The standard cases of ``interface`` (a ``fil.interfaces.Interface``)
    for a device with the limits ``wheel`` (``fil.bench.WheelLimits``; the
    magnetorquer's and the thrusters' cases scale with their actuators at
    the run, so they need none)."""
    if interface.kind == "reaction_wheel" and interface.version == 1:
        from .reaction_wheel import standard_cases as wheel_cases

        return wheel_cases(wheel)
    if interface.kind == "magnetorquer" and interface.version == 1:
        from .magnetorquer import standard_cases as rod_cases

        return rod_cases()
    if interface.kind == "thruster_valve" and interface.version == 1:
        from .thruster_valve import standard_cases as thruster_cases

        return thruster_cases()
    if interface.kind == "sun_sensor" and interface.version == 1:
        from .sun_sensor import standard_cases as sun_cases

        return sun_cases()
    if interface.kind == "magnetometer" and interface.version == 1:
        from .magnetometer import standard_cases as magnetometer_cases

        return magnetometer_cases()
    if interface.kind == "imu" and interface.version == 1:
        from .imu import standard_cases as imu_cases

        return imu_cases()
    if interface.kind == "star_tracker" and interface.version == 1:
        from .star_tracker import standard_cases as star_tracker_cases

        return star_tracker_cases()
    if interface.kind == "power" and interface.version == 1:
        from .power import standard_cases as power_cases

        return power_cases()
    if interface.kind == "heater" and interface.version == 1:
        from .heater import standard_cases as heater_cases

        return heater_cases()
    if interface.kind == "data_handling" and interface.version == 1:
        from .data_handling import standard_cases as data_cases

        return data_cases()
    raise ValueError(f"no standard cases for {interface.kind} version {interface.version}")
