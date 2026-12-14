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
"""The package's import structure (audit CQ-04): no import cycle but the
known ones, and the bottom layer (``schema/``, ``config/``) imports no
layer above it but where listed.

The import graph is read from the source (``ast``), so it counts every
import, also those inside functions, and leaves out those under
``TYPE_CHECKING``. A cycle that is broken, or a listed upward import that
is gone, fails too, so the lists below only shrink: remove it from them."""

import ast
from pathlib import Path

PACKAGE = Path(__file__).resolve().parents[1] / "spacemissionstudio"
NAME = "spacemissionstudio"

#: The import cycles left, each as its set of modules (without the package
#: name), and why it is there.
KNOWN_CYCLES = {
    # schema.operations checks that an activity's equipment is mounted with a
    # boresight, which only model3d.equipment can place (it needs the model's
    # geometry); model3d reads the schema's records.
    frozenset({"model3d.equipment", "model3d.model", "model3d.shapes", "model3d.surfaces", "schema.operations",
               "schema.references", "schema.scenario"}),
    # The registry declares the plugins' parameters on first use; a plugin's record reads the registry.
    frozenset({"config.models", "config.parameters", "config.registry", "plugins"}),
    # The settings page restarts the app; the app opens the main window, which opens the page.
    frozenset({"gui.app", "gui.main_window", "gui.settings_page"}),
    # A long run is a chain of service runs, and the service hands a long run to it.
    frozenset({"engine.long_run", "engine.service"}),
    # An IDM-CIC import detects the devices; the detection uses the import's mounting helpers.
    frozenset({"idm_devices", "idm_import"}),
    frozenset({"engine.monte_carlo_results", "engine.monte_carlo_statistics"}),
    frozenset({"operations.analysis", "operations.robustness"}),
    frozenset({"gui.template_wizard", "gui.wizard_settings"}),
    frozenset({"gui.live_scene", "gui.mission_view_widget"}),
}

#: The bottom layer and the package's own leaf modules it may use.
BOTTOM = ("schema", "config", "hashing")

#: Imports from the bottom layer into a layer above it: (module, imported module).
KNOWN_UPWARD = {
    ("schema.operations", "model3d.equipment"),  # see KNOWN_CYCLES
    ("config.registry", "plugins"),  # the plugins' parameters
}


def _modules() -> dict[str, Path]:
    found = {}
    for path in PACKAGE.rglob("*.py"):
        parts = path.relative_to(PACKAGE).with_suffix("").parts
        name = ".".join(parts[:-1] if parts[-1] == "__init__" else parts)
        found[name] = path
    return found


def _imports(module: str, path: Path, modules) -> dict[str, list[int]]:
    """``{imported module: [line, ...]}`` of ``module``'s imports of the
    package (``from x import submodule`` imports the submodule)."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    skipped = {id(node) for branch in ast.walk(tree)
               if isinstance(branch, ast.If) and "TYPE_CHECKING" in ast.unparse(branch.test)
               for node in ast.walk(branch)}
    package = module.split(".") if path.name == "__init__.py" else module.split(".")[:-1]
    found: dict[str, list[int]] = {}
    for node in ast.walk(tree):
        if id(node) in skipped:
            continue
        if isinstance(node, ast.ImportFrom):
            if node.level:
                base = package[:len(package) - (node.level - 1)] if node.level > 1 else package
                target = ".".join([*base, *([node.module] if node.module else [])])
            elif (node.module or "").startswith(NAME):
                target = node.module.removeprefix(NAME).lstrip(".")
            else:
                continue
            names = [f"{target}.{alias.name}".lstrip(".") for alias in node.names]
            targets = [n for n in names if n in modules] or [target]
        elif isinstance(node, ast.Import):
            targets = [alias.name.removeprefix(NAME).lstrip(".") for alias in node.names
                       if alias.name.startswith(NAME + ".")]
        else:
            continue
        for target in targets:
            if target in modules and target != module:
                found.setdefault(target, []).append(node.lineno)
    return found


def _graph():
    modules = _modules()
    return {module: _imports(module, path, modules) for module, path in modules.items()}


def _cycles(graph) -> list[frozenset]:
    """The strongly connected components of more than one module (Tarjan)."""
    index, low, stack, on_stack, found = {}, {}, [], set(), []

    def visit(start):
        work = [(start, iter(graph[start]))]
        index[start] = low[start] = len(index)
        stack.append(start)
        on_stack.add(start)
        while work:
            node, children = work[-1]
            child = next(children, None)
            if child is not None:
                if child not in index:
                    index[child] = low[child] = len(index)
                    stack.append(child)
                    on_stack.add(child)
                    work.append((child, iter(graph[child])))
                elif child in on_stack:
                    low[node] = min(low[node], index[child])
                continue
            work.pop()
            if work:
                low[work[-1][0]] = min(low[work[-1][0]], low[node])
            if low[node] == index[node]:
                component = set()
                while True:
                    member = stack.pop()
                    on_stack.discard(member)
                    component.add(member)
                    if member == node:
                        break
                if len(component) > 1:
                    found.append(frozenset(component))

    for module in graph:
        if module not in index:
            visit(module)
    return found


def _edges(graph, cycle) -> list[str]:
    return [f"{a} -> {b} (line {', '.join(map(str, lines))})" for a in sorted(cycle)
            for b, lines in sorted(graph[a].items()) if b in cycle]


def test_there_are_no_import_cycles_but_the_known_ones():
    """Every import cycle is one of :data:`KNOWN_CYCLES`, and each of them
    is still there as listed."""
    graph = _graph()
    found = set(_cycles(graph))
    new = [f"{sorted(c)}:\n  " + "\n  ".join(_edges(graph, c)) for c in found - KNOWN_CYCLES]
    assert not new, "import cycles that are not known (move what both need to a lower module):\n" + "\n".join(new)
    gone = [sorted(c) for c in KNOWN_CYCLES - found]
    assert not gone, f"known import cycles that are gone or changed: update KNOWN_CYCLES in this file: {gone}"


def test_the_bottom_layer_imports_no_layer_above_it():
    """``schema/`` and ``config/`` import only themselves and the leaf
    modules in :data:`BOTTOM`, but for :data:`KNOWN_UPWARD`
    (docs/developer/architecture.md, Layers)."""
    graph = _graph()
    upward = {(module, target) for module, imports in graph.items() if module.split(".")[0] in ("schema", "config")
              for target in imports if target.split(".")[0] not in BOTTOM}
    assert not upward - KNOWN_UPWARD, f"the bottom layer imports a layer above it: {sorted(upward - KNOWN_UPWARD)}"
    assert not KNOWN_UPWARD - upward, f"gone: remove them from KNOWN_UPWARD: {sorted(KNOWN_UPWARD - upward)}"


def test_the_cycle_check_finds_a_cycle_through_a_local_import():
    """The graph counts an import inside a function, and a cycle of three."""
    graph = {"a": {"b": [1]}, "b": {"c": [2]}, "c": {"a": [3]}, "d": {"a": [4]}}
    assert _cycles(graph) == [frozenset({"a", "b", "c"})]
    tree_module = {"x": PACKAGE / "schema" / "operations.py"}
    imports = _imports("schema.operations", tree_module["x"], _modules())
    assert "model3d.equipment" in imports  # imported inside a method
