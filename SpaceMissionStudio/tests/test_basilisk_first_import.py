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
"""The first import of Basilisk, made by two threads at once (K44-18).

``import Basilisk`` holds the package's import lock and imports the parts,
``Basilisk.utilities`` among them. ``from Basilisk.utilities import x`` as
the process's first import takes the locks the other way round: the part's,
then the package's. With one of each in two threads Python ends one of them
with ``_DeadlockError`` (CI on Linux, 2026-12-28: a run's first import and
one in the background). ``import Basilisk`` in both threads takes them in
one order, and the second thread waits."""

import ast
import subprocess
import sys
from pathlib import Path

import pytest

PACKAGE = Path(__file__).resolve().parents[1] / "spacemissionstudio"

#: The modules whose functions only run in a simulation or a bench that is
#: being built or runs: that has imported Basilisk already, so their imports
#: are not the first. A module here has no Basilisk import at its top.
IN_A_RUN = {
    "engine": {"array_drive", "attitude_modes", "blinded_navigation", "cmg", "deep_trace", "detumble",
               "disturbance_recorder", "earth_radiation_pressure", "facet_shadowing", "jacchia_roberts", "live_view",
               "mission_engine", "overrides", "pipeline", "power_modes", "run_control", "script_calls",
               "sensor_models", "shadows", "slosh", "solar_arrays", "solar_degradation", "watch_probe"},
    "fil": {"bench", "cases", "closed_loop", "mtb_bench", "plants.data_store", "plants.power_bus", "sensor_bench",
            "sensors.imu", "sensors.magnetometer", "sensors.star_tracker", "sensors.sun", "thr_bench"},
    "fsw_export": {"capture"},
    "sil": {"bridge"},
}

_RACE = '''
import importlib.machinery, sys, threading, time

from spacemissionstudio.engine import orbit_conversion

inside, asked, errors = threading.Event(), threading.Event(), []


class Pause:
    """Holds the first thread inside ``import Basilisk``, before its parts, until the second one asks for a part."""

    def find_spec(self, name, path=None, target=None):
        if name != "Basilisk._buildInfo":
            return None
        spec = importlib.machinery.PathFinder.find_spec(name, path, target)
        load = spec.loader.exec_module

        def wait_then_load(module):
            inside.set()
            asked.wait(30.0)
            time.sleep(0.5)  # [s] the second thread reaches the import locks
            load(module)

        spec.loader.exec_module = wait_then_load
        return spec


def run():
    try:
        import Basilisk
    except BaseException as exc:
        errors.append(repr(exc))


def background():
    inside.wait(30.0)
    asked.set()
    try:
        orbit_conversion.central_body_mu("earth")
    except BaseException as exc:
        errors.append(repr(exc))


assert "Basilisk" not in sys.modules
sys.meta_path.insert(0, Pause())
threads = [threading.Thread(target=background), threading.Thread(target=run)]
for thread in threads:
    thread.start()
for thread in threads:
    thread.join()
assert inside.is_set()
print("errors:", errors)
'''


@pytest.mark.requires_basilisk
def test_two_threads_can_make_the_first_import_at_once():
    """A run's ``import Basilisk`` is half done when a background thread asks
    for the Earth's gravity (what the start-up warm-up does): both finish."""
    done = subprocess.run([sys.executable, "-c", _RACE], capture_output=True, text=True, timeout=240,
                          cwd=PACKAGE.parent)
    assert done.returncode == 0, done.stderr
    assert done.stdout.strip().endswith("errors: []"), done.stdout


def _basilisk_imports(scope: ast.AST) -> list[tuple[int, str]]:
    """``(line, module)`` of the scope's own Basilisk imports, in order; a
    function's imports are not its module's."""
    found = []
    waiting = list(ast.iter_child_nodes(scope))
    while waiting:
        node = waiting.pop()
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
            continue
        if isinstance(node, ast.Import):
            found += [(node.lineno, alias.name) for alias in node.names if alias.name.split(".")[0] == "Basilisk"]
        elif isinstance(node, ast.ImportFrom) and not node.level and node.module.split(".")[0] == "Basilisk":
            found.append((node.lineno, node.module))
        waiting += ast.iter_child_nodes(node)
    return sorted(found)


def _parts_first(tree: ast.Module) -> list[tuple[str, int]]:
    """The scopes of a module that import a part of Basilisk before the package."""
    at_top = _basilisk_imports(tree)
    if at_top:  # the functions run after it
        return [("the module", at_top[0][0])] if at_top[0][1] != "Basilisk" else []
    functions = [node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)]
    return [(function.name, imports[0][0]) for function in functions
            if (imports := _basilisk_imports(function)) and imports[0][1] != "Basilisk"]


def test_the_package_is_imported_before_its_parts():
    """Every place that can make the process's first import of Basilisk has
    ``import Basilisk`` before ``from Basilisk.… import …``."""
    in_a_run = {f"{folder}.{name}" for folder, names in IN_A_RUN.items() for name in names}
    wrong, not_needed = [], set(in_a_run)
    for path in sorted(PACKAGE.rglob("*.py")):
        name = ".".join(path.relative_to(PACKAGE).with_suffix("").parts)
        scopes = _parts_first(ast.parse(path.read_text(encoding="utf-8")))
        if name in in_a_run:
            if scopes and scopes[0][0] != "the module":
                not_needed.discard(name)
            continue
        wrong += [f"{name}:{line} ({scope})" for scope, line in scopes]
    assert not wrong, f"put `import Basilisk` before these imports of its parts: {wrong}"
    assert not not_needed, f"take these out of IN_A_RUN: {sorted(not_needed)}"
