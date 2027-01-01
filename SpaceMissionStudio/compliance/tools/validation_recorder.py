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
"""A pytest plugin that notes which settings of a scenario each validation
test uses (``compliance/tools/build_validation_report.py``).

    SMS_VALIDATION_RESULTS=results.jsonl python -m pytest -p validation_recorder ...

For each test that passes, a line of the results file gives the settings
(class and field of the scenario's schema) whose value was not the default
in any object that the test made, beside the lines of ``agrees``."""

from __future__ import annotations

import dataclasses
import functools
import importlib
import json
import os
import pkgutil

import pytest

_made: list = []
_original: dict = {}


def _classes() -> list[type]:
    import spacemissionstudio.schema as schema

    found = {}
    for module in pkgutil.iter_modules(schema.__path__):
        for value in vars(importlib.import_module(f"{schema.__name__}.{module.name}")).values():
            if isinstance(value, type) and dataclasses.is_dataclass(value):
                found[value] = None
    return list(found)


def pytest_configure(config) -> None:
    if not os.environ.get("SMS_VALIDATION_RESULTS"):
        return
    for kind in _classes():
        original = _original[kind] = kind.__init__

        @functools.wraps(original)
        def made(self, *args, _original=original, **kwargs):
            _made.append(self)
            _original(self, *args, **kwargs)

        kind.__init__ = made


def _default(field: dataclasses.Field):
    if field.default is not dataclasses.MISSING:
        return field.default
    return field.default_factory() if field.default_factory is not dataclasses.MISSING else dataclasses.MISSING


def _settings() -> dict[str, list[str]]:
    used: dict[str, set] = {}
    for item in _made:
        names = used.setdefault(type(item).__name__, set())
        for field in dataclasses.fields(item):
            value = getattr(item, field.name, dataclasses.MISSING)
            try:
                changed = bool(value != _default(field))
            except (TypeError, ValueError):  # an array
                changed = True
            if changed:
                names.add(field.name)
    return {name: sorted(fields) for name, fields in sorted(used.items())}


@pytest.hookimpl(wrapper=True)
def pytest_runtest_call(item):
    _made.clear()
    result = yield
    path = os.environ.get("SMS_VALIDATION_RESULTS")
    if path and _made:
        with open(path, "a", encoding="utf-8") as out:
            out.write(json.dumps({"test": item.nodeid, "settings": _settings()}) + "\n")
    _made.clear()
    return result
