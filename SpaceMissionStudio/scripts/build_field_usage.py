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

"""Write ``spacemissionstudio/schema/field_usage.json``, the field-usage
map: for each scenario field, the module attributes that it sets in the
build of a template (slice TR-R2-19, decision TR-98).

The script builds each template with the build journal
(``engine/build_journal.py``), then initialises it (the seeds), and reads
each ``FIELD`` entry: each path of its detail (the text before the note,
decision TR-90) gets the entry's module, attribute and unit. A key is the
path with each list index as ``[]`` (``schema.fields.usage_path``), so one
key serves every spacecraft, device and station. The other kinds of entry
are left out: their detail is a parameter's name or a note, not a field
path.

Each entry of the map: ``module`` (the module's class; for a tag given as
text, the tag, a gravity body as ``gravBody.{body}``), ``attribute`` (list
indices as ``[]``), ``unit``, ``with`` (the other fields that set the
attribute with this one, in any template) and ``templates`` (the numbers
of the templates whose build sets it). Keys, entries and lists are sorted,
one entry per line: the file is the same for the same code, so
``tests/test_schema_fields.py`` compares its text with what this
script writes.

The builds use no file of the user's caches (space weather, Earth
orientation, ITU-R P.676, small bodies): each cache is an empty folder.
:data:`LEFT_OUT` lists the templates that cannot build so, with the
reason. The Inspector reads the map (``schema.fields.used_by``; slice
TR-R2-20). Needs Basilisk. Usage::

    python scripts/build_field_usage.py [--output PATH]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from spacemissionstudio.engine import build_journal, gravity_field  # noqa: E402
from spacemissionstudio.schema import fields, load_scenario  # noqa: E402

OUTPUT = fields.USAGE_FILE
TEMPLATES = ROOT / "spacemissionstudio" / "scenarios" / "templates"
#: The templates that are not built, by their file's stem, with the reason.
LEFT_OUT = {
    "31_eros_landmark_navigation": "it needs the Eros files, optional data that not every installation has "
                                   "(spacemissionstudio small-bodies --fetch)",
}
_BODY = gravity_field.body_tag("")


def _isolate_caches(home: Path) -> None:
    """Point each data cache of the engine at an empty folder in ``home``."""
    from spacemissionstudio.engine import earth_orientation, gaseous_attenuation, small_bodies, spaceweather

    spaceweather.DEFAULT_CACHE_DIR = home / "spaceweather"
    earth_orientation.DEFAULT_DIR, earth_orientation.SYSTEM_DIR = home / "eop", home / "eop-system"
    gaseous_attenuation.DEFAULT_DIR, gaseous_attenuation.SYSTEM_DIR = home / "p676", home / "p676-system"
    small_bodies.DEFAULT_DIR, small_bodies.SYSTEM_DIR = home / "sb", home / "sb-system"


def journals() -> dict[str, tuple]:
    """``{template stem: journal entries}`` of each template that is not in
    :data:`LEFT_OUT`, built and initialised with the journal."""
    from spacemissionstudio.engine.service import SimulationService

    found = {}
    with tempfile.TemporaryDirectory() as home:
        _isolate_caches(Path(home))
        for path in sorted(TEMPLATES.glob("*.json")):
            if path.stem in LEFT_OUT:
                continue
            service = SimulationService(load_scenario(path), journal=True)
            service.build(initialize=False)
            service.initialize()  # the seeds (decision TR-95)
            found[path.stem] = service.journal.entries
            del service
    return found


def _module(entry: build_journal.Entry) -> str:
    """The module of ``entry`` in the map: its class, else its tag; a
    gravity body's name is ``{body}``."""
    if entry.module_class:
        return entry.module_class
    return _BODY + "{body}" if entry.module.startswith(_BODY) else entry.module


def build(found: dict[str, tuple]) -> dict:
    """The map from the journals ``found`` (:func:`journals`)."""
    usage: dict[str, dict[tuple, dict]] = {}
    for stem, entries in found.items():
        number = stem.split("_")[0]
        for entry in entries:
            if entry.source != build_journal.FIELD:
                continue
            paths = list(dict.fromkeys(fields.usage_path(path) for path in entry.detail.split(" (")[0].split(", ")))
            key = (_module(entry), re.sub(r"\[\d+\]", "[]", entry.attribute), entry.unit)
            for path in paths:
                item = usage.setdefault(path, {}).setdefault(key, {"with": set(), "templates": set()})
                item["with"].update(other for other in paths if other != path)
                item["templates"].add(number)
    return {
        "about": "For each scenario field (list indices as []), the module attributes that it sets in the build "
                 "of a template, from the build journal's field entries. Written by scripts/build_field_usage.py; "
                 "decision TR-98.",
        "templates": sorted(found),
        "left_out": dict(sorted(LEFT_OUT.items())),
        "fields": {path: [{"module": module, "attribute": attribute, "unit": unit, "with": sorted(item["with"]),
                           "templates": sorted(item["templates"])}
                          for (module, attribute, unit), item in sorted(entries.items())]
                   for path, entries in sorted(usage.items())},
    }


def text(data: dict) -> str:
    """``data`` as the file's text: sorted keys, one map entry per line."""
    lines = ["{"]
    for name in ("about", "left_out", "templates"):
        lines.append(f" {json.dumps(name)}: {json.dumps(data[name], ensure_ascii=False, sort_keys=True)},")
    lines.append(' "fields": {')
    keys = list(data["fields"])
    for k, path in enumerate(keys):
        lines.append(f"  {json.dumps(path)}: [")
        items = data["fields"][path]
        lines += [f"   {json.dumps(item, ensure_ascii=False, sort_keys=True)}" + ("," if n < len(items) - 1 else "")
                  for n, item in enumerate(items)]
        lines.append("  ]" + ("," if k < len(keys) - 1 else ""))
    lines += [" }", "}"]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--output", type=Path, default=OUTPUT, help="where to write the map (default: %(default)s)")
    args = parser.parse_args(argv)
    args.output.write_text(text(build(journals())), encoding="utf-8", newline="\n")
    print(f"wrote {args.output}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
