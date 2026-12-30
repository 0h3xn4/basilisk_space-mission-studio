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

"""Changes the fields of a form as a user does and reads back what changed
in the scenario (``tests/gui/test_field_editability.py``, decision FA-25).

A :class:`Prober` takes a page (a :class:`Surface`: what to load, which
widgets to search, how to read the record back) and, widget by widget,
sets a new value through it: a spin box's value, a text, each item of a
choice, a tick, a radio button, a table cell through the editor its
delegate gives, Add (each entry of its menu) and Remove. After each change
it reads the record, as Save does, and keeps what changed (:func:`diff`);
then it sets the old value back, or loads the page again. A change that
shows new fields (a tick, another kind) probes them too, in that state.
:func:`evaluate` makes a :class:`Verdict` per field from all of it, with
the unit check of :func:`field_unit` and :func:`factor`."""

from __future__ import annotations

import dataclasses
import json
import math
import re
from datetime import datetime, timedelta

import shiboken6
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractButton,
    QAbstractItemView,
    QAbstractSpinBox,
    QCheckBox,
    QComboBox,
    QGroupBox,
    QLineEdit,
    QListView,
    QPlainTextEdit,
    QPushButton,
    QRadioButton,
    QSpinBox,
    QStackedWidget,
    QTableView,
    QTextEdit,
    QToolButton,
    QTreeView,
    QWidget,
)


# -- what changed --------------------------------------------------------------------------------

def diff(a, b, out=None, path=""):
    """(record, field, path, old, new) of each field that differs between records ``a`` and ``b``,
    down through records and lists of records of the same length."""
    out = [] if out is None else out
    for f in dataclasses.fields(a):
        if f.name == "configuration":
            continue
        va, vb = getattr(a, f.name, None), getattr(b, f.name, None)
        if _same(va, vb):
            continue
        p = f"{path}.{f.name}" if path else f.name
        if dataclasses.is_dataclass(va) and type(va) is type(vb):
            diff(va, vb, out, p)
            continue
        if (isinstance(va, list) and isinstance(vb, list) and len(va) == len(vb) and va
                and all(dataclasses.is_dataclass(x) and type(x) is type(y) for x, y in zip(va, vb))):
            for i, (x, y) in enumerate(zip(va, vb)):
                if not _same(x, y):
                    diff(x, y, out, f"{p}[{i}]")
            continue
        out.append((type(a).__name__, f.name, p, va, vb))
    return out


def _same(a, b) -> bool:
    try:
        return a == b
    except Exception:  # noqa: BLE001
        return repr(a) == repr(b)


# -- units ---------------------------------------------------------------------------------------

_PI = math.pi
# A unit's factor to its SI base, by its code or display spelling.
_FACTORS = {
    "": 1.0, "-": 1.0, "m": 1.0, "km": 1e3, "mm": 1e-3, "um": 1e-6, "µm": 1e-6, "cm": 1e-2,
    "deg": _PI / 180, "°": _PI / 180, "rad": 1.0, "arcsec": _PI / 180 / 3600, "″": _PI / 180 / 3600,
    "s": 1.0, "ms": 1e-3, "min": 60.0, "h": 3600.0, "hr": 3600.0, "day": 86400.0, "days": 86400.0,
    "year": 365.25 * 86400, "years": 365.25 * 86400, "y": 365.25 * 86400,
    "%": 0.01, "kg": 1.0, "g": 1e-3, "W": 1.0, "kW": 1e3, "mW": 1e-3, "Hz": 1.0, "kHz": 1e3, "MHz": 1e6,
    "GHz": 1e9, "bit/s": 1.0, "bps": 1.0, "kbit/s": 1e3, "Mbit/s": 1e6, "Gbit/s": 1e9, "bit": 1.0, "Gbit": 1e9,
    "Mbit": 1e6, "m/s": 1.0, "km/s": 1e3, "mm/s": 1e-3, "deg/s": _PI / 180, "°/s": _PI / 180, "rad/s": 1.0,
    "deg/s^2": _PI / 180, "°/s²": _PI / 180, "rad/s^2": 1.0, "rad/s²": 1.0, "m^2": 1.0, "m²": 1.0, "cm^2": 1e-4,
    "N": 1.0, "mN": 1e-3, "K": 1.0, "dB": 1.0, "dBi": 1.0, "dB/K": 1.0, "px": 1.0, "Wh": 3600.0, "W*hr": 3600.0, "W*h": 3600.0,
    "kg m^2": 1.0, "kg·m²": 1.0, "kg*m^2": 1.0, "N*m": 1.0, "N·m": 1.0, "N m": 1.0, "N*m*s": 1.0, "N·m·s": 1.0,
    "A*m^2": 1.0, "A·m²": 1.0, "W/m^2": 1.0, "W/m²": 1.0, "W/K": 1.0, "J/K": 1.0, "J/kg": 1.0,
    "J/(kg*K)": 1.0, "J/(kg·K)": 1.0, "W/(m*K)": 1.0, "W/(m·K)": 1.0, "W/(m^2*K)": 1.0, "W/(m²·K)": 1.0,
    "kg/m^3": 1.0, "kg/m³": 1.0, "cm^3/atom": 1.0, "cm³/atom": 1.0, "m^2/s^3": 1.0, "m²/s³": 1.0,
    "m/s^1.5": 1.0, "N/m": 1.0, "1/s": 1.0, "1/s^2": 1.0, "1/s²": 1.0, "m/s^2": 1.0, "m/s²": 1.0,
    "e-": 1.0, "e⁻": 1.0, "e-/s": 1.0, "e⁻/s": 1.0,
}
# degC is an offset unit: a value in °C is the same number in degC.
_SAME = {("degC", "°C"), ("deg C", "°C")}

# The unit a field's name ends in (a field without "[unit]" in its help).
_NAME_UNITS = (
    ("_km_s", "km/s"), ("_m_s2", "m/s^2"), ("_mps2_per_sqrt_hz", "m/s^1.5"), ("_mps", "m/s"), ("_m_s", "m/s"),
    ("_rad_s", "rad/s"), ("_deg_s2", "deg/s^2"), ("_deg_s", "deg/s"), ("_arcsec_s", "arcsec/s"), ("_db_k", "dB/K"), ("_kg_m2", "kg m^2"), ("_kg_m3", "kg/m^3"),
    ("_j_kg_k", "J/(kg*K)"), ("_j_kg", "J/kg"), ("_w_m2_k", "W/(m^2*K)"), ("_w_m_k", "W/(m*K)"), ("_w_m2", "W/m^2"),
    ("_w_k", "W/K"), ("_n_m", "N/m"), ("_j_k", "J/K"), ("_a_m2", "A*m^2"), ("_cm3_atom", "cm^3/atom"),
    ("_m2", "m^2"), ("_km", "km"), ("_m", "m"), ("_mm", "mm"), ("_um", "um"), ("_deg", "deg"), ("_rad", "rad"),
    ("_arcsec", "arcsec"), ("_kg", "kg"), ("_s", "s"), ("_days", "day"), ("_years", "year"),
    ("_hz", "Hz"), ("_bps", "bit/s"), ("_gbit", "Gbit"), ("_dbi", "dBi"), ("_db", "dB"), ("_wh", "Wh"),
    ("_w", "W"), ("_n", "N"), ("_k", "K"), ("_c", "degC"), ("_px", "px"), ("_percent", "%"),
)


def field_unit(record: str, field: str, help_text: str = "") -> str | None:
    """The field's unit: the "[unit]" its help starts with, else the unit its name ends in, else None."""
    match = re.match(r"\s*\[([^\[\],]+)\]", help_text or "")
    if match and (match.group(1).strip() in _FACTORS or match.group(1).strip() == "degC"):
        return match.group(1).strip()
    for suffix, unit in _NAME_UNITS:
        if field.endswith(suffix):
            return unit
    return None


def factor(shown: str | None, unit: str | None) -> float | None:
    """The factor from a value in ``shown`` to the field's ``unit``, or None when they cannot convert."""
    shown = (shown or "").strip()
    unit = (unit or "").strip()
    for note in (" per kg",):  # a note on what the number is per, not another unit
        shown = shown.removesuffix(note)
        unit = unit.removesuffix(note)
    shown = {"m²/s³": "m^2/s^3"}.get(shown, shown)
    if shown == unit or (unit, shown) in _SAME or (shown in ("°C",) and unit == "degC"):
        return 1.0
    if shown in _FACTORS and unit in _FACTORS:
        return _FACTORS[shown] / _FACTORS[unit]
    return None


# -- the widgets a user edits --------------------------------------------------------------------

def _excluded(widget: QWidget, root: QWidget, skip) -> bool:
    node = widget
    while node is not None and node is not root:
        if skip(node):
            return True
        node = node.parentWidget()
    return False


def _in_spin(widget) -> bool:
    parent = widget.parentWidget()
    return isinstance(parent, (QAbstractSpinBox, QComboBox))


def _usable(widget: QWidget) -> bool:
    return shiboken6.isValid(widget) and widget.isEnabled()


_ADD = re.compile(r"^\s*(\+|add\b|new\b|duplicate\b|insert\b|mount on\b)", re.I)
_REMOVE = re.compile(r"^\s*(−|-|remove\b|delete\b)", re.I)
_NOT_A_ROW = re.compile(r"\b(file|import|from|csv|template|generator|generate|reset|default)\b", re.I)


def _button_text(button) -> str:
    action = getattr(button, "defaultAction", lambda: None)()
    return (button.text() or (action.text() if action is not None else "")).replace("&", "")


def button_kind(button: QAbstractButton) -> str | None:
    """"add" or "remove" for a button that adds or removes a row, else None."""
    texts = [button.text().replace("&", ""), button.toolTip(), button.accessibleName()]
    action = getattr(button, "defaultAction", lambda: None)()
    if action is not None:
        texts += [action.text().replace("&", ""), action.toolTip()]
    for text in texts:
        if not text:
            continue
        first = text.strip().splitlines()[0]
        if _NOT_A_ROW.search(first):
            return None
        if _ADD.search(first):
            return "add"
        if _REMOVE.search(first):
            return "remove"
    return None


def _as_list(root) -> list:
    return [r for r in (root if isinstance(root, (list, tuple)) else [root]) if r is not None and shiboken6.isValid(r)]


def editable_widgets(root, skip=lambda w: False) -> list:
    """What a user can edit under ``root`` (a widget or a list of them): (kind, widget) in a fixed
    order."""
    found = []
    for widget in (w for r in _as_list(root) for w in [r, *r.findChildren(QWidget)]):
        if not _usable(widget) or any(_excluded(widget, r, skip) for r in _as_list(root) if r.isAncestorOf(widget)
                                      or r is widget):
            continue
        if isinstance(widget, QAbstractSpinBox) and not widget.isReadOnly():
            found.append(("spin", widget))
        elif isinstance(widget, QComboBox):
            found.append(("combo", widget))
        elif isinstance(widget, QLineEdit) and not widget.isReadOnly() and not _in_spin(widget):
            found.append(("line", widget))
        elif isinstance(widget, (QPlainTextEdit, QTextEdit)) and not widget.isReadOnly():
            found.append(("text", widget))
        elif isinstance(widget, QCheckBox):
            found.append(("check", widget))
        elif isinstance(widget, QRadioButton) and not widget.isChecked():
            found.append(("radio", widget))
        elif isinstance(widget, QGroupBox) and widget.isCheckable():
            found.append(("group", widget))
        elif isinstance(widget, (QTableView, QTreeView, QListView)) and widget.model() is not None:
            found.append(("table", widget))
        elif isinstance(widget, (QPushButton, QToolButton)) and button_kind(widget):
            found.append((button_kind(widget), widget))
    return found


# -- a widget's shown unit -----------------------------------------------------------------------

def shown_unit(widget: QWidget) -> str | None:
    """The unit the window shows beside ``widget``: its suffix, else its form row label's "[unit]"."""
    from spacemissionstudio.gui import units
    from spacemissionstudio.gui.workspace_panels import field_label

    if isinstance(widget, QAbstractSpinBox) and widget.suffix().strip():
        return widget.suffix().strip()
    label = field_label(widget)
    if label:
        _text, unit = units.split_label(label)
        if unit is not None:
            return unit
        match = re.search(r"\[([^\[\]]+)\]", label)
        if match:
            return match.group(1).strip()
        return ""
    return None


def header_unit(text: str) -> str | None:
    match = re.search(r"\[([^\[\]]+)\]", text or "")
    if match:
        return match.group(1).strip()
    match = re.search(r"\(([^()]+)\)\s*$", text or "")
    if match and match.group(1).strip() in _FACTORS:
        return match.group(1).strip()
    return ""


# -- new values ----------------------------------------------------------------------------------

def _columns(model) -> int:
    """A model's columns (a list's model has one, and hides its columnCount)."""
    try:
        return model.columnCount()
    except TypeError:
        return 1


def numbers_near(value: float, low: float = -math.inf, high: float = math.inf, decimals: int | None = None,
                 step: float = 1.0, integer: bool = False) -> list:
    """A few values a user could type in place of ``value``, inside [low, high]."""
    if integer:
        raw = [value + 1, value - 1, value + 2]
    else:
        delta = max(abs(value) * 0.1, step or 0.1)
        raw = [value + delta, value - delta]
        if math.isfinite(low) and math.isfinite(high):
            raw.append((low + high) / 2)
        raw.append(value + (step or 0.1) / 2)
    found = []
    for candidate in raw:
        if decimals is not None:
            candidate = round(candidate, decimals)
        if low <= candidate <= high and candidate != value and candidate not in found:
            found.append(int(candidate) if integer else candidate)
    return found


_ISO = re.compile(r"^\d{4}-\d{2}-\d{2}([T ]\d{2}:\d{2}(:\d{2}(\.\d+)?)?)?Z?$")


def ranges_near(text: str) -> list:
    """A range a user could pick in place of ``text`` ("lowest, highest"):
    one degree narrower at each end, or -10 to 40 for none."""
    try:
        low, high = (float(v) for v in text.split(","))
    except ValueError:
        return ["-10, 40"]
    return [f"{_fmt(low + 1)}, {_fmt(high - 1)}"] if high - low > 2 else [f"{_fmt(low - 1)}, {_fmt(high + 1)}"]


def texts_near(text: str) -> list:
    """A few texts a user could type in place of ``text``."""
    stripped = text.strip()
    if "\n" in stripped:  # one line per item: the first one changed
        first, rest = stripped.split("\n", 1)
        return [line + "\n" + rest for line in texts_near(first)[:1]]
    try:
        number = float(stripped)
    except ValueError:
        number = None
    if number is not None and math.isfinite(number):
        small = numbers_near(number, step=0.01)[:1]
        whole = [number + 1] if number.is_integer() else []
        return [_fmt(c) for c in small + whole] + [""]
    swapped = {"yes": "no", "no": "yes", "true": "false", "false": "true", "on": "off", "off": "on"}
    if stripped.lower() in swapped:
        return [swapped[stripped.lower()]]
    if stripped.startswith(("{", "[")):
        try:
            data = json.loads(stripped)
        except ValueError:
            data = None
        bumped = _bump_first_number(data)
        if bumped is not None:
            return [json.dumps(bumped)]
        if isinstance(data, dict):
            return [json.dumps({**data, "probe": 1.0})]
    if _ISO.match(stripped):
        try:
            moment = datetime.fromisoformat(stripped.rstrip("Z"))
            shifted = (moment + timedelta(hours=6)).isoformat()
            return [shifted + ("Z" if stripped.endswith("Z") else "")]
        except ValueError:
            pass
    parts = [p.strip() for p in stripped.split(",")]
    if len(parts) > 1 and all(_ISO.match(p) for p in parts):  # a window: each end a little later
        return [", ".join(texts_near(p)[0] for p in parts)]
    if len(parts) > 1:
        try:
            values = [float(p) for p in parts]
        except ValueError:
            values = None
        if values is not None:
            values[0] = numbers_near(values[0], step=0.01)[0]
            return [", ".join(_fmt(v) for v in values)]
        return [", ".join(parts[:-1])]  # a list of names: one fewer
    if not stripped:
        return ["1", "probe"]
    return [stripped + "x"]


def _bump_first_number(data):
    """``data`` (JSON) with its first number a little larger, or None when it holds none."""
    if isinstance(data, bool):
        return None
    if isinstance(data, (int, float)):
        return numbers_near(float(data), step=0.01)[0]
    items = list(data.items()) if isinstance(data, dict) else list(enumerate(data)) if isinstance(data, list) else []
    for key, value in items:
        bumped = _bump_first_number(value)
        if bumped is not None:
            copy_ = dict(data) if isinstance(data, dict) else list(data)
            copy_[key] = bumped
            return copy_
    return None


def _fmt(number: float) -> str:
    return repr(float(number)) if not float(number).is_integer() else str(int(number)) if abs(number) < 1e15 else repr(
        float(number))


def matches(new, expected, scale: float | None) -> bool:
    """Whether a field's ``new`` value holds the ``expected`` value set in the widget."""
    if expected is None:
        return True
    if isinstance(new, bool) and isinstance(expected, str) and expected.strip().lower() in ("yes", "no"):
        return new == (expected.strip().lower() == "yes")
    if isinstance(new, bool) or isinstance(expected, bool):
        return new == expected or (isinstance(new, list) and expected in new)
    if isinstance(expected, (int, float)):
        target = expected * (scale if scale is not None else 1.0)
        if isinstance(new, (int, float)):
            return math.isclose(new, target, rel_tol=1e-6, abs_tol=1e-9)
        if isinstance(new, (list, tuple)):
            return any(matches(item, expected, scale) for item in new)
        if isinstance(new, dict):
            return any(matches(item, expected, scale) for item in new.values())
        if dataclasses.is_dataclass(new):
            return any(matches(getattr(new, f.name), expected, scale) for f in dataclasses.fields(new))
        return False
    text = str(expected).strip()
    if isinstance(new, bool) and text.lower() in ("yes", "no"):
        return new == (text.lower() == "yes")
    if isinstance(new, (list, tuple)) and len(new) == 1 and new[0] == text:  # one name in a line of names
        return True
    if isinstance(new, (list, tuple)) and "," in text and not text.startswith(("[", "{")):
        try:
            numbers = [float(part) for part in text.split(",")]
        except ValueError:
            numbers = None
        if numbers is not None:
            return len(numbers) == len(new) and all(
                isinstance(v, (int, float)) and math.isclose(v, n * (scale or 1.0), rel_tol=1e-6, abs_tol=1e-9)
                for v, n in zip(new, numbers))
    if isinstance(new, str):
        return new.strip() == text or text in new
    try:
        number = float(text)
    except ValueError:
        number = None
    if number is not None:
        return matches(new, number, scale)
    if isinstance(new, (list, tuple, dict)):
        try:
            return json.loads(text) == new or text in json.dumps(new)
        except ValueError:
            return text in json.dumps(new, default=str)
    return text in str(new)


def settle(root) -> None:
    """As a user who waits a moment: every edit a form holds back for a short time is applied now
    (the single-shot timers of the forms, inner ones first)."""
    from PySide6.QtCore import QCoreApplication, QTimer

    if root is None:
        return
    for _round in range(6):
        fired = False
        timers = [t for t in root.findChildren(QTimer) if t.isActive() and t.isSingleShot() and t.interval() <= 1000]
        for timer in timers:
            if shiboken6.isValid(timer) and timer.isActive():
                timer.stop()
                timer.timeout.emit()
                fired = True
        QCoreApplication.processEvents()
        if not fired:
            return


# -- probing -------------------------------------------------------------------------------------

@dataclasses.dataclass
class Result:
    surface: str
    kind: str
    label: str
    expected: object
    shown: str | None
    changes: list
    error: str = ""


class Surface:
    """Where fields are edited: :meth:`load` the baseline, :meth:`root` the widget to search,
    :meth:`read` the record as edited (or raise with the form's problem)."""

    name = ""

    def load(self) -> None:
        raise NotImplementedError

    def root(self) -> QWidget:
        raise NotImplementedError

    def read(self):
        raise NotImplementedError

    def skip(self, widget: QWidget) -> bool:
        return False

    def keep(self, kind: str, widget: QWidget) -> bool:
        """Whether the probe changes ``widget`` (of kind ``kind``): all of them, unless the
        surface is one part of a page that is probed in parts (decision CI-16)."""
        return True

    def table_rows(self, view) -> range | None:
        """The rows of table ``view`` the probe changes: all it reaches (``None``), unless the
        surface is one part of a page that is probed in parts (decision CI-16)."""
        return None

    def settle_root(self) -> QWidget:
        """The widget whose forms' held-back edits :func:`settle` applies."""
        roots = _as_list(self.root())
        return roots[0].window() if roots else None

    def extra_probes(self) -> list:
        """(label, callable) of commands that add or remove a record outside the form's buttons."""
        return []


def _label(kind: str, widget: QWidget) -> str:
    from spacemissionstudio.gui.workspace_panels import field_label

    try:
        text = field_label(widget)
    except Exception:  # noqa: BLE001
        text = ""
    if not text and isinstance(widget, QAbstractButton):
        text = widget.text() or widget.toolTip()
    if not text and isinstance(widget, QGroupBox):
        text = widget.title()
    return f"{kind}:{type(widget).__name__}:{widget.objectName()}:{text}"[:160]


class _Liveness:
    """Which widgets are gone: a form rebuilt by a probe deletes its old widgets, which
    ``shiboken6.isValid`` does not always see in time."""

    def __init__(self) -> None:
        self.dead: set = set()
        self.kept: dict = {}  # id -> the widget: kept, so no other widget gets its id

    def track(self, found: list) -> list:
        for _kind, widget in found:
            key = id(widget)
            if key not in self.kept:
                self.kept[key] = widget
                widget.destroyed.connect(lambda *_args, key=key: self.dead.add(key))
        return found

    def ok(self, widget) -> bool:
        return widget is not None and id(widget) not in self.dead and shiboken6.isValid(widget)


# The rows of a table the probe changes at most (2 of a ``QTableWidget``).
TABLE_ROWS = 12


class Prober:
    def __init__(self, surface: Surface, process=lambda: None) -> None:
        self.surface = surface
        self.results: list[Result] = []
        self.process = process
        self.base = None
        self.trace = False
        self.live = _Liveness()
        self.depth = 0
        self.max_depth = 1
        import time as _t
        self.t0 = _t.time()

    def _read(self):
        try:
            self.process()
            settle(self.surface.settle_root())
            return self.surface.read(), ""
        except Exception as exc:  # noqa: BLE001 -- the form refused the value: say why
            return None, f"{type(exc).__name__}: {exc}"[:300]

    def _reload(self):
        from PySide6.QtWidgets import QTabWidget

        self.surface.load()
        self.process()
        for tabs in (t for r in _as_list(self.surface.root()) for t in r.findChildren(QTabWidget)):  # built when shown
            if not self.live.ok(tabs):
                continue
            current = tabs.currentIndex()
            for i in range(tabs.count()):
                tabs.setCurrentIndex(i)
            tabs.setCurrentIndex(current)
        self.process()
        for view in (v for r in _as_list(self.surface.root()) for v in r.findChildren(QAbstractItemView)):
            # a list's row shows its form when picked
            if not self.live.ok(view) or self.surface.skip(view):
                continue
            model = view.model()
            if model is not None and model.rowCount() and not view.currentIndex().isValid() \
                    and not isinstance(view, QTableView):
                view.setCurrentIndex(model.index(0, 0))
        self.process()
        self.base, error = self._read()
        assert error == "", f"{self.surface.name}: the baseline does not read: {error}"
        return self._widgets()

    def _widgets(self) -> list:
        keep = getattr(self.surface, "keep", lambda _kind, _widget: True)  # a part of a page (decision CI-16)
        found = editable_widgets(self.surface.root(), self.surface.skip)
        return self.live.track([(kind, widget) for kind, widget in found if keep(kind, widget)])

    def _record(self, kind, widget, expected, shown, label):
        record, error = self._read()
        changes = diff(self.base, record) if record is not None else []
        self.results.append(Result(self.surface.name, kind, label, expected, shown, changes, error))
        return record

    def _back(self, record) -> bool:
        """Whether the form is back at the baseline."""
        current, error = self._read()
        return not error and current is not None and not diff(self.base, current)

    def run(self) -> list[Result]:
        for label, command in self.surface.extra_probes():
            self._reload()
            command()
            self._record("command", None, None, None, label)
        widgets = self._reload()
        index = start = 0
        self._resume = None
        while index < len(widgets):
            kind, widget = widgets[index]
            if not self.live.ok(widget) or not widget.isEnabled() or (start and kind not in ("table", "combo")):
                index += 1
                start = 0
                continue
            label = _label(kind, widget)
            if self.trace:
                import time as _t
                print(index, len(widgets), label, round(_t.time() - self.t0, 2), flush=True)
            try:
                clean = getattr(self, "_" + kind)(widget, label, *([start] if kind in ("table", "combo") else []))
            except Exception as exc:  # noqa: BLE001
                self.results.append(Result(self.surface.name, kind, label, None, None, [], f"probe failed: {exc!r}"))
                clean = False
                self._resume = None
            start = 0
            # The rest of the table, or of the combo's choices, after a reload.
            if not clean and kind in ("table", "combo") and self._resume is not None:
                start = self._resume
                widgets = self._reload()
                continue
            if not clean:
                widgets = self._reload()
            elif getattr(self.surface, "volatile", False):  # a form that builds its widgets again on an edit
                widgets = self._widgets()
            index += 1
        return self.results

    # each returns whether the form is back at the baseline
    def _spin(self, box, label) -> bool:
        old = box.value()
        integer = isinstance(box, QSpinBox)
        decimals = None if integer else box.decimals()
        values = numbers_near(old, box.minimum(), box.maximum(), decimals, box.singleStep(), integer)
        unit = shown_unit(box)
        for value in values[:3]:
            box.setValue(value)
            box.editingFinished.emit()
            record = self._record("spin", box, box.value(), unit, label)
            if not self.live.ok(box):
                return False
            box.setValue(old)
            box.editingFinished.emit()
            if record is not None and diff(self.base, record):
                break
        return self._back(None)

    def _combo(self, combo, label, start: int = 0) -> bool:
        """Each choice of ``combo`` from ``start`` on, and what each makes usable. A choice whose nested
        probes leave the form changed ends the pass; at the top level :attr:`_resume` then says which
        choice is next after the reload, so the later choices are still probed."""
        if self.depth == 0:
            self._resume = None
        old = combo.currentIndex()
        old_text = combo.currentText()
        unit = shown_unit(combo)
        nested = True
        for i in range(start, min(combo.count(), 40)):
            if i == old:
                continue
            before = self._usable_now() if combo.count() <= 12 and nested else None
            combo.setCurrentIndex(i)
            combo.activated.emit(i)
            data = combo.itemData(i)
            self._record("combo", combo, data if isinstance(data, str) else combo.itemText(i), unit, label)
            if before is not None and self.live.ok(combo):
                nested = self._nested(before, f"{label}={combo.itemText(i)}")
            if not nested or not self.live.ok(combo):
                if self.depth == 0:  # (a nested table's own resume step is not this combo's)
                    self._resume = i + 1 if i + 1 < min(combo.count(), 40) else None
                return False
        if old >= 0:
            combo.setCurrentIndex(old)
            combo.activated.emit(old)
        elif combo.isEditable():
            combo.setEditText(old_text)
        if combo.isEditable() and combo.count() <= 1:
            for text in texts_near(old_text)[:1]:
                combo.setEditText(text)
                self._record("combo", combo, text, unit, label)
                combo.setEditText(old_text)
        return self._back(None)

    def _line(self, edit, label) -> bool:
        old = edit.text()
        unit = shown_unit(edit)
        changed = False
        for text in texts_near(old):
            if changed and text:
                continue
            edit.setText(text)
            edit.textEdited.emit(text)
            edit.editingFinished.emit()
            record = self._record("line", edit, text, unit, label)
            changed = changed or (record is not None and bool(diff(self.base, record)))
            if not self.live.ok(edit):
                return False
            edit.setText(old)
            edit.textEdited.emit(old)
            edit.editingFinished.emit()
        return self._back(None)

    def _text(self, edit, label) -> bool:
        old = edit.toPlainText()
        text = texts_near(old)[0]
        edit.setPlainText(text)
        self._record("text", edit, text, None, label)
        if not self.live.ok(edit):
            return False
        edit.setPlainText(old)
        return self._back(None)

    def _check(self, box, label) -> bool:
        volatile = getattr(self.surface, "volatile", False)
        place = self._place(box) if volatile else None
        before = self._usable_now()
        box.click()
        self._record("check", box, box.isChecked(), None, label)
        nested = self._nested(before, label)
        if volatile:  # the form may be a new one now: its box at the same place
            self.process()
            box = self._find_again(place)
        if box is None or not self.live.ok(box):
            return False
        box.click()
        return nested and self._back(None)

    def _radio(self, button, label) -> bool:
        """A choice of several buttons: pick this one, then the one picked before."""
        group = [b for b in button.parentWidget().findChildren(QRadioButton) if b.isChecked()]
        before = self._usable_now()
        button.click()
        self._record("radio", button, button.text(), None, label)
        nested = self._nested(before, label)
        if group and self.live.ok(group[0]):
            group[0].click()
        return nested and self._back(None)

    def _group(self, group, label) -> bool:
        before = self._usable_now()
        group.setChecked(not group.isChecked())
        self._record("group", group, group.isChecked(), None, label)
        nested = self._nested(before, label)
        if not self.live.ok(group):
            return False
        group.setChecked(not group.isChecked())
        return nested and self._back(None)

    def _table(self, view, label, start: int = 0) -> bool:
        """Each editable cell of the first rows, through the editor its delegate gives a user. A cell
        whose edit does not undo cleanly leaves the form changed: :attr:`_resume` says where to go on
        after the reload (``start``)."""
        from PySide6.QtWidgets import QStyleOptionViewItem, QTableWidget

        self._resume = None
        step = 0
        model = view.model()
        rows = min(model.rowCount(), 2 if isinstance(view, QTableWidget) else TABLE_ROWS)
        wanted = getattr(self.surface, "table_rows", lambda _view: None)(view)  # a part of a page (decision CI-16)
        for row in (r for r in range(rows) if wanted is None or r in wanted):
            for column in range(_columns(model)):
                if not self.live.ok(view) or not self.live.ok(model) or row >= model.rowCount():
                    return False
                index = model.index(row, column)
                if not index.isValid():
                    continue
                flags = model.flags(index)
                header = str(model.headerData(column, Qt.Orientation.Horizontal) or "")
                cell = f"{label}|row {row} col {column} {header!r}"
                unit = header_unit(header)
                if flags & Qt.ItemFlag.ItemIsUserCheckable and (step := step + 1) > start:
                    old = model.data(index, Qt.ItemDataRole.CheckStateRole)
                    checked = old in (Qt.CheckState.Checked, Qt.CheckState.Checked.value)
                    new = (Qt.CheckState.Unchecked if checked else Qt.CheckState.Checked).value
                    if model.setData(index, new, Qt.ItemDataRole.CheckStateRole):
                        self._record("cell", view, None, None, cell)
                        model.setData(model.index(row, column), old, Qt.ItemDataRole.CheckStateRole)
                        if not self._back(None):
                            self._resume = step
                            return False
                if not flags & Qt.ItemFlag.ItemIsEditable \
                        or view.editTriggers() == QAbstractItemView.EditTrigger.NoEditTriggers:
                    continue
                delegate = view.itemDelegateForIndex(index) or view.itemDelegate()
                option = QStyleOptionViewItem()

                def editor_for(index=index, delegate=delegate, option=option):
                    editor = delegate.createEditor(view.viewport(), option, index)
                    if editor is not None:
                        delegate.setEditorData(editor, index)
                    return editor

                probe = editor_for()
                if probe is None:
                    continue
                if isinstance(probe, QComboBox):
                    choices = [i for i in range(min(probe.count(), 40)) if i != probe.currentIndex()]
                    values = [("combo", i) for i in choices]
                elif isinstance(probe, QAbstractSpinBox) and hasattr(probe, "value"):
                    integer = isinstance(probe, QSpinBox)
                    values = [("spin", v) for v in numbers_near(probe.value(), probe.minimum(), probe.maximum(),
                                                                 None if integer else probe.decimals(),
                                                                 probe.singleStep(), integer)[:1]]
                elif isinstance(probe, QLineEdit):
                    values = [("line", t) for t in texts_near(probe.text())]
                elif isinstance(probe, QCheckBox):
                    values = [("check", not probe.isChecked())]
                elif callable(getattr(probe, "set_text", None)) and callable(getattr(probe, "text", None)):
                    values = [("text", t) for t in ranges_near(probe.text())]  # a composite editor (a range)
                else:
                    values = []
                    self.results.append(Result(self.surface.name, "cell", cell, None, unit, [],
                                               f"cell editor {type(probe).__name__} not probed"))
                probe.deleteLater()
                old = model.data(index, Qt.ItemDataRole.EditRole)
                changed = False
                for how, value in values:
                    if not self.live.ok(view):
                        return False
                    step += 1
                    if step <= start or (changed and how == "line" and value):
                        continue
                    editor = editor_for()
                    if how == "combo":
                        editor.setCurrentIndex(value)
                        data = editor.itemData(value)
                        expected = data if isinstance(data, str) else editor.itemText(value)
                    elif how == "spin":
                        editor.setValue(value)
                        expected = editor.value()
                    elif how == "line":
                        editor.setText(value)
                        expected = value
                    elif how == "text":
                        editor.set_text(value)
                        expected = editor.text()
                    else:
                        editor.setChecked(value)
                        expected = value
                    delegate.setModelData(editor, model, model.index(row, column))
                    editor.deleteLater()
                    record = self._record("cell", view, expected, unit, cell)
                    changed = changed or (record is not None and bool(diff(self.base, record)))
                    model.setData(model.index(row, column), old, Qt.ItemDataRole.EditRole)
                    if not self._back(None):
                        self._resume = step
                        return False
        return True

    def _select_rows(self, button, last: bool = False) -> None:
        """Pick a row in the lists and tables beside ``button``: the first where none is picked, or the
        last (the one just added)."""
        holder = button.parentWidget()
        for _ in range(3):
            if holder is not None and holder.parentWidget() is not None:
                holder = holder.parentWidget()
        if holder is None:
            return
        for view in holder.findChildren(QAbstractItemView):
            model = view.model()
            if model is None or not model.rowCount():
                continue
            if last and isinstance(view, QTreeView) and view.currentIndex().isValid():
                current = view.currentIndex()  # a step added inside the one picked: its last child
                if model.rowCount(current):
                    view.setCurrentIndex(model.index(model.rowCount(current) - 1, 0, current))
                continue
            if last:
                view.setCurrentIndex(model.index(model.rowCount() - 1, 0))
                if isinstance(view, QTableView):
                    view.selectRow(model.rowCount() - 1)
            elif not view.currentIndex().isValid():
                view.setCurrentIndex(model.index(0, 0))

    def _add(self, button, label) -> bool:
        self._select_rows(button)
        menu = button.menu() if hasattr(button, "menu") else None
        actions = [a for a in menu.actions() if not a.isSeparator() and a.isEnabled()] if menu is not None else []
        if actions and self.depth:
            actions = actions[:1]
        place = self._place(button)
        if actions:
            for number, action in enumerate(actions):
                if number:
                    self._reload_in_place()
                    button = self._find_again(place)
                    if button is None:
                        return False
                before = self._usable_now()
                action.trigger() if number == 0 else [a for a in button.menu().actions()
                                                     if not a.isSeparator() and a.isEnabled()][number].trigger()
                added = self._record("add", button, None, None, f"{label}>{action.text()}")
                if self.depth:  # inside a step just added: the step added inside it goes again
                    self._remove_after(button, added, f"{label}>{action.text()}")
                    return False
                self._nested(before, f"{label}>{action.text()}")
            return False
        button.click()
        added = self._record("add", button, None, None, label)
        self._remove_after(button, added, label)
        if self.depth:
            return False
        self._reload_in_place()
        button = self._find_again(place)
        if button is None:
            return False
        before = self._usable_now()
        button.click()
        self._nested(before, label)
        return False

    def _remove_after(self, button, added, label) -> None:
        """Remove beside ``button`` takes away what it just added."""
        noun = " ".join(_button_text(button).split()[1:]).lower()
        removes = sorted(self._removes_near(button),  # "Remove Power Mode" for "Add Power Mode" first
                         key=lambda w: " ".join(_button_text(w).split()[1:]).lower() != noun)
        for remove in removes:  # what was added can be removed again
            if not self.live.ok(remove):
                continue
            self._select_rows(remove, last=True)
            if remove.isEnabled():
                remove.click()
                saved, self.base = self.base, added if added is not None else self.base  # against what was added
                try:
                    self._record("remove", remove, None, None, f"{label} then {_label('remove', remove)}")
                finally:
                    self.base = saved
                break

    def _removes_near(self, button) -> list:
        """The remove buttons beside ``button``: probed again after an add (they may have had nothing to
        remove before)."""
        holder = button.parentWidget()
        for _ in range(2):
            if holder is not None and holder.parentWidget() is not None:
                holder = holder.parentWidget()
        if holder is None or not self.live.ok(holder):
            return []
        return [w for w in holder.findChildren(QAbstractButton) if button_kind(w) == "remove"]

    def _reload_in_place(self) -> None:
        self._current = self._reload()

    def _place(self, widget) -> tuple:
        """Where ``widget`` is: its label and its number among the widgets of that label."""
        found = self._widgets()
        own = next((_label(k, w) for k, w in found if w is widget), None)
        matching = [w for k, w in found if _label(k, w) == own]
        return own, next((i for i, w in enumerate(matching) if w is widget), 0)

    def _find_again(self, place):
        own, number = place
        matching = [w for k, w in self._widgets() if _label(k, w) == own]
        return matching[number] if number < len(matching) else None

    def _usable_now(self) -> set:
        """The widgets a user can edit now: enabled and shown on their page (a field shown only for
        another kind of record is hidden)."""
        roots = _as_list(self.surface.root())

        def shown(widget) -> bool:  # hidden by its form, not by a tab or a page not shown now
            node = widget
            while node is not None and node not in roots:
                parent = node.parentWidget()
                if node.isHidden() and not isinstance(parent, QStackedWidget):
                    return False
                node = parent
            return True

        return {id(w) for _k, w in self._widgets() if shown(w)}

    _ORDER = {"spin": 0, "combo": 0, "line": 0, "text": 0, "table": 0, "check": 1, "group": 1, "radio": 1, "remove": 2,
              "add": 3}

    def _nested(self, before: set, label: str) -> bool:
        """Probe the widgets the last change made usable, in the state it made; whether the form is
        still in that state afterwards."""
        if self.depth >= self.max_depth:
            return True
        record, error = self._read()
        if error or record is None:  # a state that needs another field set too (a file for "local file")
            record = self.base
        now = self._usable_now()
        new = [(k, w) for k, w in self._widgets() if id(w) in now and id(w) not in before]
        if not new or len(new) > 250:
            return True
        new.sort(key=lambda kw: self._ORDER.get(kw[0], 1))
        saved, self.base = self.base, record
        self.depth += 1
        try:
            for kind, widget in new:
                if not self.live.ok(widget) or not widget.isEnabled():
                    continue
                inner = f"{label} >> {_label(kind, widget)}"
                try:
                    clean = getattr(self, "_" + kind)(widget, inner)
                except Exception as exc:  # noqa: BLE001
                    self.results.append(Result(self.surface.name, kind, inner, None, None, [],
                                               f"probe failed: {exc!r}"))
                    clean = False
                if not clean:
                    return False
            return True
        finally:
            self.base = saved
            self.depth -= 1

    def _remove(self, button, label) -> bool:
        self._select_rows(button)
        if not button.isEnabled():
            return True
        button.click()
        self._record("remove", button, None, None, label)
        return False


# -- the verdict per field -----------------------------------------------------------------------

def _record_class(name: str):
    from spacemissionstudio.schema import fields as schema_fields

    return schema_fields.record(name)


def field_shape(record: str, field: str) -> str:
    """"list" (a list of records), "optional" (a record or None), "record" (always a record) or
    "value"."""
    import typing
    from types import NoneType, UnionType

    from spacemissionstudio.schema import fields as schema_fields

    if (record, field) in schema_fields.LIST_ITEMS:
        return "list"
    cls = _record_class(record)
    hint = typing.get_type_hints(cls).get(field)
    held = schema_fields.field_record(cls, field)
    if held is None:
        return "value"
    if held.__name__ == "SourcedValue":  # a value with its source: edited through its own two fields
        return "record"
    optional = (isinstance(hint, UnionType) or typing.get_origin(hint) is typing.Union) and NoneType in typing.get_args(
        hint)
    return "optional" if optional else "record"


@dataclasses.dataclass
class Verdict:
    record: str
    field: str
    shape: str
    edited: bool = False
    added: bool = False
    removed: bool = False
    values: set = dataclasses.field(default_factory=set)
    by: set = dataclasses.field(default_factory=set)
    problems: list = dataclasses.field(default_factory=list)
    seen: bool = False  # a scenario held the record
    errors: list = dataclasses.field(default_factory=list)


def _help(record: str, field: str) -> str:
    from spacemissionstudio.schema import fields as schema_fields

    info = schema_fields.field(_record_class(record), field) if _record_class(record) else None
    return info.help if info is not None else ""


def evaluate(results: list, keys: list, seen_records: set) -> dict:
    """A :class:`Verdict` per (record, field) of ``keys`` from the probes' ``results``."""
    verdicts = {key: Verdict(key[0], key[1], field_shape(*key)) for key in keys}
    for verdict in verdicts.values():
        verdict.seen = verdict.record in seen_records
    # A choice the form offers counts toward a choice field even when the scenario then does not validate
    # (a thruster on a spacecraft with wheels): the field is the one the same widget changes otherwise.
    bound: dict = {}
    from spacemissionstudio.schema import fields as schema_fields

    for result in results:
        if result.kind in ("combo", "cell") and not result.error and result.changes:
            changed = [c[:2] for c in result.changes]
            choice = [key for key in changed if key in schema_fields.CHOICES]
            for record, field in (changed if len(changed) == 1 else choice[:1]):
                bound.setdefault(result.label.split("|")[0] + "|" + result.label.split("|")[-1], set()).add(
                    (record, field))
    for result in results:
        if result.kind in ("combo", "cell") and isinstance(result.expected, str):
            key = result.label.split("|")[0] + "|" + result.label.split("|")[-1]
            for record, field in bound.get(key, ()):
                if (record, field) in verdicts:
                    verdicts[(record, field)].values.add(repr(result.expected))
    for result in results:
        if result.error:
            continue
        many = len(result.changes) > 2
        for record, field, _path, old, new in result.changes:
            verdict = verdicts.get((record, field))
            if verdict is None:
                continue
            verdict.values.add(repr(new))
            verdict.values.add(repr(old))
            if verdict.shape == "list":
                if isinstance(old, list) and isinstance(new, list):
                    if len(new) > len(old):
                        verdict.added = True
                        verdict.by.add(result.label)
                        if result.kind in ("check", "group"):  # its tick, given back, took it away again
                            verdict.removed = True
                        for item in new[len(old):]:  # a choice made as it is added (a part's shape)
                            if dataclasses.is_dataclass(item):
                                for f in dataclasses.fields(item):
                                    inner = verdicts.get((type(item).__name__, f.name))
                                    if inner is not None:
                                        inner.values.add(repr(getattr(item, f.name)))
                    elif len(new) < len(old):
                        verdict.removed = True
                        verdict.by.add(result.label)
                continue
            if verdict.shape == "optional":
                if (old is None) != (new is None):
                    verdict.added |= old is None
                    verdict.removed |= new is None
                    verdict.by.add(result.label)
                continue
            if result.kind in ("spin", "line", "cell") and isinstance(result.expected, (int, float, str)) \
                    and not isinstance(result.expected, bool):
                unit = field_unit(record, field, _help(record, field))
                scale = factor(result.shown, unit) if result.shown is not None and unit is not None else None
                if matches(new, result.expected, scale):
                    verdict.edited = True
                    verdict.by.add(result.label)
                    if result.shown is not None and unit is not None and scale is None and unit not in ("-",) \
                            and isinstance(result.expected, (int, float)):
                        verdict.problems.append(f"unit: field in {unit}, the form shows {result.shown!r}")
                elif matches(new, result.expected, 1.0) and scale not in (None, 1.0):
                    verdict.problems.append(f"unit: field in {unit}, the form shows {result.shown!r} but writes the "
                                            "number unchanged")
                elif not many:
                    verdict.problems.append(f"value: set {result.expected!r} in {result.label!r}, field became "
                                            f"{new!r}"[:300])
                continue
            if not many or result.kind in ("combo", "check", "group", "text", "radio"):
                verdict.edited = True
                verdict.by.add(result.label)
    return verdicts


def enum_gaps(verdicts: dict, baseline_values: dict) -> dict:
    """(record, field) -> the choices no form widget reached."""
    from spacemissionstudio.schema import fields as schema_fields

    gaps = {}
    for (record, field), constant in schema_fields.CHOICES.items():
        verdict = verdicts.get((record, field))
        if verdict is None:
            continue
        reached = set(verdict.values) | baseline_values.get((record, field), set())
        missing = [c for c in schema_fields.constant(constant) if repr(c) not in reached]
        if missing:
            gaps[(record, field)] = missing
    return gaps
