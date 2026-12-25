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
RW-16 for the wheel bench."""


def standard_cases(interface, wheel) -> list:
    """The standard cases of ``interface`` (a ``fil.interfaces.Interface``)
    for a device with the limits ``wheel`` (``fil.bench.WheelLimits``)."""
    if interface.kind == "reaction_wheel" and interface.version == 1:
        from .reaction_wheel import standard_cases as wheel_cases

        return wheel_cases(wheel)
    raise ValueError(f"no standard cases for {interface.kind} version {interface.version}")
