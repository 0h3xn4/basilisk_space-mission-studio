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
"""Units as a field shows them (UI overhaul M4a): the code's ASCII
spelling ("m^2", "kg*m^2", "deg") as the suffix a number field carries
("m²", "kg·m²", "°").

Only the display changes. Field names in files, messages naming a field
("Drag area [m^2]", ``gui.field_text``) and every exported unit keep
their spelling.
"""

from __future__ import annotations

import math
import re
from fractions import Fraction

# The units a form label may carry, and how a field shows each. A unit
# not listed here is left in its label: a bracket can hold other things
# (a JSON key, "lo, hi").
_DISPLAY = {
    "-": "",  # dimensionless: no suffix
    "deg": "°", "deg/s": "°/s", "deg/h": "°/h", "rad": "rad", "rad/s": "rad/s", "rad/s^2": "rad/s²",
    "m": "m", "km": "km", "m^2": "m²", "m^3": "m³", "km^2": "km²",
    "m/s": "m/s", "km/s": "km/s", "m/s^2": "m/s²", "km/s^2": "km/s²", "m/s^1.5": "m/s^1.5",
    "s": "s", "ms": "ms", "min": "min", "h": "h", "hr": "h", "day": "days", "days": "days", "y": "years",
    "kg": "kg", "g": "g", "kg m^2": "kg·m²", "kg*m^2": "kg·m²", "kg/s": "kg/s", "kg*m": "kg·m",
    "N": "N", "mN": "mN", "N*m": "N·m", "N m": "N·m", "N*m*s": "N·m·s", "N m s": "N·m·s",
    "N*m/rad": "N·m/rad", "N*m*s/rad": "N·m·s/rad", "N*m/(rad*s)": "N·m/(rad·s)", "deg*s": "°·s",
    "W": "W", "W/m^2": "W/m²", "W*hr": "Wh", "W*h": "Wh", "Wh": "Wh", "V": "V", "A": "A", "A*m^2": "A·m²", "A m^2": "A·m²",
    "T": "T", "nT": "nT", "K": "K", "degC": "°C", "deg C": "°C",
    "1/(N*m*s^2)": "1/(N·m·s²)",
    "Hz": "Hz", "GHz": "GHz", "MHz": "MHz", "1/s": "1/s", "1/s^2": "1/s²",
    "dB": "dB", "dBi": "dBi", "dBW": "dBW", "dB-Hz": "dB-Hz", "dBm": "dBm",
    "bit": "bit", "kbit/s": "kbit/s", "Mbit/s": "Mbit/s", "Gbit": "Gbit",
    "px": "px", "%": "%", "RPM": "RPM", "steps": "steps",
    "m^2/s^3 per kg": "m²/s³ per kg",
    "g/m^3": "g/m³", "m per (m^2/kg)": "m per (m²/kg)",
    "kW*h": "kWh", "g*cm^2": "g·cm²", "mN*m": "mN·m", "mN*m*s": "mN·m·s",
}

# "Name [unit]" or "Name [unit] (more)": the unit and the rest around it.
_LABEL_UNIT = re.compile(r"^(?P<name>.*?)\s*\[(?P<unit>[^\[\]]+)\]\s*(?P<rest>.*)$")


def display(unit: str) -> str | None:
    """How a field shows ``unit`` ("" for a dimensionless one), or None
    for a unit not known here."""
    return _DISPLAY.get(unit.strip())


def shown(unit: str) -> str:
    """``unit`` as the window shows it beside a value: its display form
    ("W*h" -> "Wh"), or the unit itself when it is not known here."""
    known = display(unit)
    return unit.strip() if known is None else known


def display_rows(rows) -> list[tuple[str, str, str]]:
    """The core's (label, value, unit) rows with each unit as shown, for a
    ``value_sheet.ValueSheet``."""
    return [(label, value, shown(unit)) for label, value, unit in rows]


def suffix(unit: str) -> str:
    """The suffix a number field carries for ``unit`` (by its display):
    "" for none, "°" right after the number, " km" after a space."""
    shown = display(unit)
    if shown is None:
        shown = unit.strip()
    if not shown:
        return ""
    return shown if shown in ("°", "°/s", "%") else f" {shown}"


def plot_unit(unit: str) -> str:
    """A plot's unit as its axis title and the readout show it: the display
    form ("deg" as "°", "N*m" as "N·m"), with "-" (dimensionless) kept, so
    an axis without a name still says "[-]"."""
    return unit if unit.strip() in ("", "-") else shown(unit)


def axis_title(name: str, unit: str) -> str | None:
    """A plot's value axis title: "Semi-major axis [km]", "[-]" without a name, or
    None with neither."""
    if name:
        return f"{name} [{plot_unit(unit)}]"
    return f"[{plot_unit(unit)}]" if unit else None


_BRACKETED = re.compile(r"\s*\[(?P<unit>[^\[\]]+)\]")


def label(text: str) -> str:
    """A heading or label as the window shows it: each "[unit]" of a known
    unit in its display form ("Field of view [deg]" -> "Field of view [°]",
    "Off-nadir [deg]" in a table's header), a dimensionless "[-]" left out.
    A bracket that is not a unit ("[deg, dBi]") stays as it is. A unit on
    a heading's second line ("Conduction\n[W]") stays there (UI audit B11:
    it was joined back onto the first)."""
    def shown_unit(match: re.Match) -> str:
        known = display(match.group("unit"))
        if known is None:
            return match.group(0)
        before = "\n" if "\n" in match.group(0)[:match.group(0).index("[")] else " "
        return f"{before}[{known}]" if known else ""

    return _BRACKETED.sub(shown_unit, text)


def split_label(text: str) -> tuple[str, str | None]:
    """("Name (more)", "unit") for a label "Name [unit] (more)" with a known
    unit, else (text, None)."""
    match = _LABEL_UNIT.match(text)
    if match is None or display(match.group("unit")) is None:
        return text, None
    name, rest = match.group("name").strip(), match.group("rest").strip()
    return (f"{name} {rest}" if rest else name), match.group("unit").strip()


# -- the plots' units (transparency plan, Phase 8a) -----------------------------------------------

PLOT_UNITS_KEY = "appearance/plot_units"
# "Display units": altitudes, semi-major axes and distances in km, position in m and velocity and delta-V in
# m/s (the owner's rule, HISTORY "per-category unit policy"), angles in degrees, time in hours.
PLOT_UNITS = (("display", "Display units (altitudes in km, °, h)"), ("recorded", "As recorded (SI, as the CSV exports)"))


def _settings():
    from pathlib import Path

    from PySide6.QtCore import QSettings

    # The app's own settings file, as the appearance settings' (gui.theme.apply).
    return QSettings(str(Path.home() / ".spacemissionstudio" / "settings.ini"), QSettings.Format.IniFormat)


def plot_units() -> str:
    """"display" (the default) or "recorded": the units the plots show
    (``plot_categories.shown``)."""
    value = str(_settings().value(PLOT_UNITS_KEY, "display"))
    return value if value in dict(PLOT_UNITS) else "display"


def set_plot_units(value: str) -> None:
    if value not in dict(PLOT_UNITS):
        raise ValueError(f"plot units: one of {', '.join(dict(PLOT_UNITS))}, got {value!r}")
    settings = _settings()
    settings.setValue(PLOT_UNITS_KEY, value)
    settings.sync()


# A number and a unit in the code's spelling inside a sentence the core
# wrote ("S 1367 W/m^2", "at beta 17 deg"): the units whose spelling
# differs from their display, longest first, so "deg C" is not read as "deg".
_IN_TEXT = re.compile(r"(?<=\d) ?(?P<unit>" + "|".join(
    re.escape(unit) for unit in sorted((u for u, shown_as in _DISPLAY.items() if shown_as and shown_as != u
                                        and not u.isalpha()), key=len, reverse=True)) + r"|deg C|degC|deg)(?![\w^])")


def in_text(text: str) -> str:
    """A sentence from the core with each number's unit as the window shows
    it (UI audit B11, Run › Thermal's notes): "S 1367 W/m^2" -> "S 1367
    W/m²", "beta 17 deg" -> "beta 17°". Words, paths and units that read
    the same stay as they are."""
    return _IN_TEXT.sub(lambda match: suffix(match.group("unit")), text)


# -- typed units (model editor review 2026-12, ME-01) ---------------------------------------------
#
# A number field reads a unit typed after the number and converts it to the
# field's own unit: "12 mm" in a field in m is 0.012 m, "45 deg" in a field in
# rad is 0.785... rad. The field keeps showing its own unit (HF-14: one display
# unit per quantity). A unit the field cannot take is refused with a message;
# it is never dropped.

# The base quantities a unit is made of: length, mass, time, angle,
# temperature, current, information, and the units that convert to nothing
# else (each its own quantity: "dB", "px", "%").
_LENGTH, _MASS, _TIME, _ANGLE, _TEMPERATURE, _CURRENT, _BITS = range(7)

# atom: (factor to the base units: a decimal text, or (text, n) for text times pi to the power n; {base: power}).
# Factors are exact fractions, and pi is kept apart, so "180 deg" in rad is pi and "10 RPM" in °/s is 60.
_ATOMS = {
    "m": ("1", {_LENGTH: 1}), "mm": ("0.001", {_LENGTH: 1}), "cm": ("0.01", {_LENGTH: 1}),
    "km": ("1000", {_LENGTH: 1}), "um": ("0.000001", {_LENGTH: 1}), "µm": ("0.000001", {_LENGTH: 1}),
    "in": ("0.0254", {_LENGTH: 1}), "inch": ("0.0254", {_LENGTH: 1}), "ft": ("0.3048", {_LENGTH: 1}),
    "mi": ("1609.344", {_LENGTH: 1}), "nmi": ("1852", {_LENGTH: 1}), "au": ("149597870700", {_LENGTH: 1}),
    "kg": ("1", {_MASS: 1}), "g": ("0.001", {_MASS: 1}), "mg": ("0.000001", {_MASS: 1}),
    "t": ("1000", {_MASS: 1}), "lb": ("0.45359237", {_MASS: 1}),
    "s": ("1", {_TIME: 1}), "ms": ("0.001", {_TIME: 1}), "us": ("0.000001", {_TIME: 1}),
    "µs": ("0.000001", {_TIME: 1}), "min": ("60", {_TIME: 1}), "h": ("3600", {_TIME: 1}),
    "hr": ("3600", {_TIME: 1}), "day": ("86400", {_TIME: 1}), "days": ("86400", {_TIME: 1}),
    "y": ("31557600", {_TIME: 1}), "yr": ("31557600", {_TIME: 1}), "years": ("31557600", {_TIME: 1}),
    "rad": ("1", {_ANGLE: 1}), "mrad": ("0.001", {_ANGLE: 1}), "urad": ("0.000001", {_ANGLE: 1}),
    "µrad": ("0.000001", {_ANGLE: 1}), "deg": (("1/180", 1), {_ANGLE: 1}), "°": (("1/180", 1), {_ANGLE: 1}),
    "arcmin": (("1/10800", 1), {_ANGLE: 1}), "arcsec": (("1/648000", 1), {_ANGLE: 1}), "rev": (("2", 1), {_ANGLE: 1}),
    "RPM": (("1/30", 1), {_ANGLE: 1, _TIME: -1}), "rpm": (("1/30", 1), {_ANGLE: 1, _TIME: -1}),
    "N": ("1", {_MASS: 1, _LENGTH: 1, _TIME: -2}), "mN": ("0.001", {_MASS: 1, _LENGTH: 1, _TIME: -2}),
    "uN": ("0.000001", {_MASS: 1, _LENGTH: 1, _TIME: -2}), "µN": ("0.000001", {_MASS: 1, _LENGTH: 1, _TIME: -2}),
    "kN": ("1000", {_MASS: 1, _LENGTH: 1, _TIME: -2}), "lbf": ("4.4482216152605", {_MASS: 1, _LENGTH: 1, _TIME: -2}),
    "J": ("1", {_MASS: 1, _LENGTH: 2, _TIME: -2}), "kJ": ("1000", {_MASS: 1, _LENGTH: 2, _TIME: -2}),
    "Wh": ("3600", {_MASS: 1, _LENGTH: 2, _TIME: -2}), "kWh": ("3600000", {_MASS: 1, _LENGTH: 2, _TIME: -2}),
    "W": ("1", {_MASS: 1, _LENGTH: 2, _TIME: -3}), "mW": ("0.001", {_MASS: 1, _LENGTH: 2, _TIME: -3}),
    "kW": ("1000", {_MASS: 1, _LENGTH: 2, _TIME: -3}),
    "Hz": ("1", {_TIME: -1}), "kHz": ("1000", {_TIME: -1}), "MHz": ("1000000", {_TIME: -1}),
    "GHz": ("1000000000", {_TIME: -1}),
    "A": ("1", {_CURRENT: 1}), "mA": ("0.001", {_CURRENT: 1}),
    "V": ("1", {_MASS: 1, _LENGTH: 2, _TIME: -3, _CURRENT: -1}),
    "mV": ("0.001", {_MASS: 1, _LENGTH: 2, _TIME: -3, _CURRENT: -1}),
    "T": ("1", {_MASS: 1, _TIME: -2, _CURRENT: -1}), "mT": ("0.001", {_MASS: 1, _TIME: -2, _CURRENT: -1}),
    "uT": ("0.000001", {_MASS: 1, _TIME: -2, _CURRENT: -1}), "µT": ("0.000001", {_MASS: 1, _TIME: -2, _CURRENT: -1}),
    "nT": ("0.000000001", {_MASS: 1, _TIME: -2, _CURRENT: -1}), "G": ("0.0001", {_MASS: 1, _TIME: -2, _CURRENT: -1}),
    "K": ("1", {_TEMPERATURE: 1}),
    "bit": ("1", {_BITS: 1}), "kbit": ("1000", {_BITS: 1}), "Mbit": ("1000000", {_BITS: 1}),
    "Gbit": ("1000000000", {_BITS: 1}),
}
# Temperatures with a zero of their own: (factor, offset) to kelvin. Read only
# as a unit alone ("20 °C"), never inside a compound unit.
_TEMPERATURES = {"°C": ("1", "273.15"), "degC": ("1", "273.15"), "C": ("1", "273.15"),
                 "°F": ("5/9", "45967/180")}
_TEMPERATURES["degF"] = _TEMPERATURES["°F"]
# What each quantity is called in a message.
_QUANTITY_NAMES = {
    ((_LENGTH, 1),): "length", ((_MASS, 1),): "mass", ((_TIME, 1),): "time", ((_ANGLE, 1),): "angle",
    ((_TEMPERATURE, 1),): "temperature", ((_CURRENT, 1),): "current", ((_BITS, 1),): "data volume",
    ((_LENGTH, 2),): "area", ((_LENGTH, 3),): "volume", ((_LENGTH, 1), (_TIME, -1)): "speed",
    ((_LENGTH, 1), (_TIME, -2)): "acceleration", ((_ANGLE, 1), (_TIME, -1)): "angular rate",
    ((_ANGLE, 1), (_TIME, -2)): "angular acceleration", ((_TIME, -1),): "frequency",
    ((_LENGTH, 1), (_MASS, 1), (_TIME, -2)): "force", ((_LENGTH, 2), (_MASS, 1), (_TIME, -2)): "energy or torque",
    ((_LENGTH, 2), (_MASS, 1), (_TIME, -3)): "power", ((_LENGTH, 2), (_MASS, 1)): "moment of inertia",
    ((_LENGTH, 1), (_MASS, 1)): "static imbalance",
    ((_MASS, 1), (_TIME, -2), (_CURRENT, -1)): "magnetic field", ((_BITS, 1), (_TIME, -1)): "data rate",
    ((_MASS, 1), (_TIME, -3)): "flux (power per area)", ((_MASS, 1), (_TIME, -1)): "mass flow",
    ((_LENGTH, 2), (_MASS, 1), (_TIME, -1)): "angular momentum", ((_LENGTH, 2), (_CURRENT, 1)): "magnetic dipole",
}
# The units a message suggests for a quantity, in this order.
_SUGGESTED = ("m", "mm", "cm", "km", "in", "ft", "kg", "g", "lb", "s", "ms", "min", "h", "days", "deg", "rad",
              "arcmin", "arcsec", "N", "mN", "W", "mW", "kW", "Wh", "Hz", "kHz", "MHz", "GHz", "T", "nT", "K", "°C",
              "bit", "kbit", "Mbit")
_SUPERSCRIPTS = str.maketrans({"²": "^2", "³": "^3", "¹": "^1", "⁻": "^-", "·": " ", "⋅": " ", "*": " ", "μ": "µ"})
_POWER = re.compile(r"^(?P<atom>[^\s^]+?)(?:\^?(?P<power>-?\d+))?$")
_TYPED = re.compile(r"^(?P<number>[+-]?(?:\d+(?:[.,]\d*)?|[.,]\d+)(?:[eE][+-]?\d*)?)\s*(?P<unit>.*?)$")


class UnitProblem(ValueError):
    """A typed unit a field cannot take. ``still_typing`` is True while the
    text may still become a unit the field takes ("3 f" on the way to "3 ft")."""

    def __init__(self, message: str, still_typing: bool = False):
        super().__init__(message)
        self.still_typing = still_typing


def split_typed(text: str) -> tuple[str, str] | None:
    """("12", "mm") for a typed "12 mm" or "12mm", ("12", "") for "12", or
    None for a text that does not start with a number."""
    match = _TYPED.match(text.strip())
    return None if match is None else (match.group("number"), match.group("unit").strip())


# A comma between one to three digits (not a lone 0) and exactly three
# more: "6,928" is 6928 with an English thousands separator and 6.928 with
# a German decimal comma, a factor of 1000 apart (audit 2026-12, HF-04).
AMBIGUOUS_COMMA = re.compile(r"[+-]?[1-9][0-9]{0,2},[0-9]{3}")


def ambiguous_comma_problem(number: str) -> str:
    """Why ``number`` is not taken when its comma can mean two things, else ''."""
    if not AMBIGUOUS_COMMA.fullmatch(number):
        return ""
    whole, _, part = number.partition(",")
    return (f"{number} can be read as {whole}{part} or {whole}.{part}: type it without the comma, "
            "or with a point as the decimal sign")


def typed_number(text: str) -> float:
    """The number typed in a table cell or a text field, with a point or a
    comma as the decimal sign, as the number fields read it (E2E-27).
    Raises ValueError with the reason."""
    text = text.strip()
    problem = ambiguous_comma_problem(text)
    if problem:
        raise ValueError(problem)
    try:
        return float(text.replace(",", ".") if text.count(",") == 1 else text)
    except ValueError:
        raise ValueError(f"{text!r} is not a number") from None


def _atom(name: str):
    """The (factor, powers) of one unit name, also in another letter case
    when that case names only one unit and the name has two letters or more
    ("MM" is mm, "KG" is kg; "k" is not K)."""
    if name in _ATOMS or len(name) < 2:
        return _ATOMS.get(name)
    same = [atom for atom in _ATOMS if atom.lower() == name.lower()]
    return _ATOMS[same[0]] if len(same) == 1 else None


def _factor(factor) -> tuple[Fraction, int]:
    """(exact factor, power of pi) of an atom's factor."""
    return (Fraction(factor), 0) if isinstance(factor, str) else (Fraction(factor[0]), factor[1])


def _multiply(total, factor, power: int):
    return total[0] * factor[0] ** power, total[1] + factor[1] * power


def _value(total) -> float:
    """A factor (exact part, power of pi) as a float."""
    return float(total[0]) * math.pi ** total[1] if total[1] else float(total[0])


def _parse_term(term: str, sign: int, powers: dict, total):
    for token in term.split():
        match = _POWER.match(token)
        atom = _atom(match.group("atom")) if match else None
        if atom is None:
            return None, token
        power = sign * int(match.group("power") or 1)
        for base, exponent in atom[1].items():
            powers[base] = powers.get(base, 0) + exponent * power
        total = _multiply(total, _factor(atom[0]), power)
    return total, None


def parse_unit(unit: str):
    """(factor to the base units, powers of the base units) for a unit as the
    code spells it or a field shows it ("kg*m^2", "kg·m²", "km/s", "°/s"),
    or raises :class:`UnitProblem` naming the part that is not a unit."""
    text = unit.strip().translate(_SUPERSCRIPTS).replace("(", " ").replace(")", " ")
    numerator, *denominators = text.split("/")
    powers: dict[int, int] = {}
    total = (Fraction(1), 0)
    for sign, term in [(1, numerator if numerator.strip() != "1" else "")] + [(-1, d) for d in denominators]:
        total, bad = _parse_term(term, sign, powers, total)
        if bad is not None or (sign < 0 and not term.strip()):
            raise UnitProblem(f"{(bad or unit).strip()!s} is not a unit")
    return total, tuple(sorted((base, power) for base, power in powers.items() if power))


def _quantity(powers) -> str:
    return _QUANTITY_NAMES.get(powers, "another quantity")


def _suggestions(powers, field_unit: str) -> list[str]:
    return [unit for unit in _SUGGESTED if unit != field_unit and _same_quantity(unit, powers)][:6]


def _same_quantity(unit: str, powers) -> bool:
    if unit in _TEMPERATURES:
        return powers == ((_TEMPERATURE, 1),)
    try:
        return parse_unit(unit)[1] == powers
    except UnitProblem:
        return False


def _still_typing(unit: str) -> bool:
    """True while ``unit`` can still grow into a unit name ("f", "de", "kg·m", "m^")."""
    last = unit.translate(_SUPERSCRIPTS).replace("/", " ").split()
    if not last or unit.rstrip() != unit or unit[-1] in "^/·*⋅-":
        return True
    word = last[-1].split("^")[0]
    return any(name.lower().startswith(word.lower()) and name != word for name in (*_ATOMS, *_TEMPERATURES))


def _to_kelvin(value: Fraction, unit: str) -> Fraction | None:
    if unit in _TEMPERATURES:
        factor, offset = _TEMPERATURES[unit]
        return value * Fraction(factor) + Fraction(offset)
    return None


def _from_kelvin(kelvin: Fraction, unit: str) -> Fraction | None:
    if unit in _TEMPERATURES:
        factor, offset = _TEMPERATURES[unit]
        return (kelvin - Fraction(offset)) / Fraction(factor)
    return None


def _convert_temperature(number: Fraction, text: str, typed: str, field: str) -> float:
    """A temperature typed in °C, °F or K converted to a field in one of
    those (one of them has its own zero)."""
    temperatures = ("K", *_TEMPERATURES)
    if typed not in temperatures:
        raise UnitProblem(f"{typed} is not a unit of temperature: type {text} in {field}, or in "
                          f"{', '.join(unit for unit in ('K', '°C', '°F') if unit != field)}",
                          still_typing=_still_typing(typed))
    if field not in temperatures:
        _, powers = _field_powers(field)[1] or (None, None)
        raise UnitProblem(f"{typed} is a unit of temperature, not of {_quantity(powers)}: type {text} in {field}")
    kelvin = _to_kelvin(number, typed)
    kelvin = number if kelvin is None else kelvin
    shown = _from_kelvin(kelvin, field)
    return float(kelvin if shown is None else shown)


def _field_powers(field_unit: str):
    """The field's unit read as a unit, or None when it is a word of its own
    ("px", "dB"); a field "h LTAN" reads as its first word, "h"."""
    for text in (field_unit, field_unit.split()[0] if field_unit.split() else ""):
        try:
            return text, parse_unit(text)
        except UnitProblem:
            continue
    return field_unit, None


def convert_typed(number: str, typed_unit: str, field_unit: str) -> float:
    """The value a field in ``field_unit`` (as it shows it: "m", "°", "kg·m²",
    "" for none) reads for ``number`` typed with ``typed_unit`` ("12", "mm").
    Raises :class:`UnitProblem` with the message for the field when the unit
    is not one the field can take."""
    value = Fraction(number.replace(",", "."))
    typed_unit, field_unit = typed_unit.strip(), field_unit.strip()
    if not typed_unit or typed_unit == field_unit:
        return float(value)
    if not field_unit or field_unit == "-":
        raise UnitProblem(f"this field takes a number without a unit: type {number} without {typed_unit}",
                          still_typing=False)
    typed_name, field_name = _temperature_name(typed_unit), _temperature_name(field_unit)
    if typed_name in _TEMPERATURES or field_name in _TEMPERATURES:
        return _convert_temperature(value, number, typed_name, field_name)
    return _convert_by_factor(value, number, typed_unit, field_unit)


def _temperature_name(unit: str) -> str:
    return unit.replace(" ", "").replace("deg", "°") if unit.replace(" ", "") in ("°C", "°F", "degC", "degF") else unit


def _convert_by_factor(value: Fraction, number: str, typed_unit: str, field_unit: str) -> float:
    shown_field, field = _field_powers(field_unit)
    if typed_unit == shown_field:
        return float(value)
    try:
        typed_factor, typed_powers = parse_unit(typed_unit)
    except UnitProblem:
        hint = "" if field is None else _hint(field[1], field_unit)
        raise UnitProblem(f"{typed_unit} is not a unit this field knows: type {number} in {field_unit}{hint}",
                          still_typing=_still_typing(typed_unit)) from None
    if field is None:
        raise UnitProblem(f"this field takes {field_unit} only: type {number} without {typed_unit}")
    if typed_powers != field[1]:
        raise UnitProblem(f"{typed_unit} is a unit of {_quantity(typed_powers)}, not of {_quantity(field[1])}: "
                          f"type {number} in {field_unit}{_hint(field[1], field_unit)}",
                          still_typing=_still_typing(typed_unit))
    return _value(_multiply((value, 0), _multiply(typed_factor, field[0], -1), 1))


def _hint(powers, field_unit: str) -> str:
    others = _suggestions(powers, field_unit)
    if not others:
        return ""
    return f", or in {others[0]}" if len(others) == 1 else f", or in {', '.join(others[:-1])} or {others[-1]}"
