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
"""A starting thermal model from the 3D model (decision T-04): one node
per part with mass, external when the part is in the surface model and
internal otherwise; a contact conductor wherever two parts touch face to
face (``geometry.contacts``) and between each internal part and the part
it sits in, over its mounting face (``geometry.enclosures``, T-25), with
the bare-joint coefficient (T-26). Optics are not written: each face
takes its part's material until the user gives it a coating.

A flexible solar array (``SpacecraftConfig.solar_arrays``) gets a node
of its own, with its mass, and its two faces their usual coatings: the
cell side triple-junction cells, the back black paint (T-37). Nothing
joins it to the bus: its hinge's conductance is the user's to give. A
part drawn for an array (``counts_toward_mass`` off) is left out, so the
array is not counted twice.

With an element size (``element_size_m``, or ``"auto"`` for
``thermal.mesh.suggested_element_size_m``), every node is meshed (decision
TM-06): its parts are cut into elements of about that size, each with its
own temperature, joined by conduction through the part's shell, as a
Thermal Desktop model is. The Generate dialog, ``thermal --generate`` and
``api.thermal_model`` always mesh (TM-09); ``element_size_m`` None (this
function's default, for the template builders) makes the lumped model,
one temperature per part.

:class:`GenerateOptions` (the Generate dialog, TG-01) chooses per part
whether it is included, the node it goes to (parts given one node name
share that node), its element size, shell thickness and conductivity,
its node's material and a coating for all its faces; and for the model
the contact coefficient and whether touching and enclosed parts get
contact conductors. The choices land in the section's usual records, and
the element type (quadrilaterals or triangles, version 6, MW-02) in each
node's mesh. A detailed 3D model (more than :data:`DETAILED_PARTS` parts
with a mass, as the satellites of ``model3d.satellites``) starts with one
node per group for its inside parts, one temperature each
(:func:`default_nodes`, decision SM-6): a node for every bracket, duct and
unit would be a hundred nodes nobody asked for. :func:`recipe_of` and :func:`options_of` turn them into the
section's ``generation`` and back, so the dialog's next Generate starts
from them (decision MW-01).
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field

from ..schema.thermal import (ThermalConfig, ThermalFaceConfig, ThermalGenerationConfig, ThermalGenerationPartConfig,
                              ThermalMeshConfig, ThermalNodeConfig)
from . import conductors, geometry, library
from . import mesh as mesh_module

_BAD = re.compile(r"[.\]]")
#: The coatings a flexible array's faces start with (``config/materials.py``).
ARRAY_COATINGS = {"cells": "solar_cell_triple_junction", "back": "black_paint_z306"}


def node_name(part_name: str) -> str:
    """A node name for a part: its name, without '.' or ']' (which a
    parameter path cannot hold)."""
    return _BAD.sub("-", part_name).strip() or "node"


#: A model with more parts with a mass than this is a detailed one: its inside parts share their group's node.
DETAILED_PARTS = 40


def default_nodes(model) -> dict[str, str]:
    """The node each part goes to unless a choice names another: its own,
    or, in a detailed model (:data:`DETAILED_PARTS`), the group's for a part
    in a group that is not in the surface model."""
    detailed = sum(1 for part in model.parts if part.mass_kg > 0.0) > DETAILED_PARTS
    outside = {node_name(part.name) for part in model.parts if part.in_surface_model}
    nodes = {}
    for part in model.parts:
        shared = node_name(part.group) if detailed and part.group and not part.in_surface_model else ""
        nodes[part.name] = shared if shared and shared not in outside else node_name(part.name)
    return nodes


@dataclass
class PartChoice:
    """What the Generate dialog chose for one part (TG-01); every field
    left at its default keeps what the generator would do."""

    include: bool = True
    node: str = ""  # the node's name; parts given the same name share one node ("": default_nodes')
    element_size_m: float | None = None  # [m] None: the model's size
    element_type: str = ""  # "quad" or "triangle"; "": the model's (MW-02)
    thickness_m: float | None = None  # [m] the shell's; None: from the part's mass (TM-02)
    conductivity_w_m_k: float | None = None  # [W/(m*K)] the shell's; None: from the material
    material: str = ""  # the node's material, for its specific heat ("": the part's)
    coating: str = ""  # optics of every face of the part ("": its material's)


@dataclass
class GenerateOptions:
    """The Generate dialog's choices (TG-01): always meshed (TM-09)."""

    element_size_m: float | str = "auto"  # [m] or "auto" (thermal.mesh.suggested_element_size_m)
    element_type: str = "quad"  # "quad" or "triangle" (MW-02)
    contact_coefficient_w_m2_k: float = library.BARE_JOINT_W_M2_K  # [W/(m^2*K)]
    contacts: bool = True  # a contact conductor where two parts touch
    mounts: bool = True  # a contact conductor from each enclosed part to its holder
    parts: dict = field(default_factory=dict)  # part name -> PartChoice

    def choice(self, part: str) -> PartChoice:
        return self.parts.get(part) or PartChoice()


def recipe_of(options: GenerateOptions) -> ThermalGenerationConfig:
    """``options`` as the section's ``generation`` (MW-01): "auto" as no
    size, the bare joint's coefficient as none, and each part's choices."""
    coefficient = float(options.contact_coefficient_w_m2_k)
    parts = [ThermalGenerationPartConfig(part=name, include=c.include, node=c.node, element_size_m=c.element_size_m,
                                         element_type=c.element_type, thickness_m=c.thickness_m,
                                         conductivity_w_m_k=c.conductivity_w_m_k, material=c.material,
                                         coating=c.coating)
             for name, c in options.parts.items()]
    return ThermalGenerationConfig(
        element_size_m=None if options.element_size_m == "auto" else float(options.element_size_m),
        element_type=options.element_type,
        contact_coefficient_w_m2_k=None if coefficient == library.BARE_JOINT_W_M2_K else coefficient,
        contacts=options.contacts, mounts=options.mounts, parts=parts)


def options_of(recipe: ThermalGenerationConfig) -> GenerateOptions:
    """The :class:`GenerateOptions` a kept ``generation`` gives (MW-01)."""
    coefficient = recipe.contact_coefficient_w_m2_k
    parts = {c.part: PartChoice(include=c.include, node=c.node, element_size_m=c.element_size_m,
                                element_type=c.element_type, thickness_m=c.thickness_m,
                                conductivity_w_m_k=c.conductivity_w_m_k, material=c.material, coating=c.coating)
             for c in recipe.parts}
    return GenerateOptions(element_size_m="auto" if recipe.element_size_m is None else float(recipe.element_size_m),
                           element_type=recipe.element_type,
                           contact_coefficient_w_m2_k=library.BARE_JOINT_W_M2_K if coefficient is None
                           else float(coefficient), contacts=recipe.contacts, mounts=recipe.mounts, parts=parts)


@dataclass
class Generated:
    """The generated model and what was decided for it, line by line;
    ``mesh`` the cut it was meshed with (``thermal.mesh.MeshModel``, None
    when lumped) and ``owner`` each part's node."""

    thermal: ThermalConfig
    notes: list[str] = field(default_factory=list)
    mesh: object = None
    owner: dict = field(default_factory=dict)


def generate(spacecraft, base_dir=None, geom: geometry.Geometry | None = None,
             element_size_m: float | str | None = None, options: GenerateOptions | None = None) -> Generated:
    """The starting thermal model of ``spacecraft`` (module docstring),
    lumped, or meshed at ``element_size_m`` [m] (``"auto"``: suggested from
    the model's size); with ``options``, as they choose (always meshed).
    Raises ValueError when it has no 3D model."""
    model = spacecraft.model
    if model is None or not model.parts:
        raise ValueError(f"{spacecraft.name} has no 3D model to build a thermal model from")
    if options is not None:
        element_size_m = options.element_size_m
    arrays = list(getattr(spacecraft, "solar_arrays", None) or [])
    geom = geom if geom is not None else geometry.build(model, base_dir, arrays=arrays)
    notes: list[str] = []
    nodes, owner, faces = _part_nodes(model, geom, arrays, options, notes)
    unique = _contact_links(model, geom, owner, notes, options)
    cut = None
    if element_size_m is not None:
        cut = _mesh(model, nodes, element_size_m, arrays, geom, notes, options)
    return Generated(ThermalConfig(nodes=nodes, faces=faces, conductors=unique), notes, cut, owner)


def _part_nodes(model, geom, arrays, options: GenerateOptions | None, notes: list[str]):
    """A node per included part (parts given one node name share it) and
    per flexible array; returns the nodes, each part's node and the face
    entries (arrays' coatings, chosen coatings)."""
    nodes: dict[str, ThermalNodeConfig] = {}
    owner: dict[str, str] = {}
    faces: list[ThermalFaceConfig] = []
    chosen = {c.node for c in (options.parts.values() if options else ()) if c.node}
    default = default_nodes(model)
    shared = {name for name, count in Counter(default.values()).items() if count > 1}
    taken: set[str] = set(chosen) | shared
    for part in model.parts:
        choice = options.choice(part.name) if options else PartChoice()
        if not choice.include:
            notes.append(f"{part.name}: left out (not included)")
            continue
        if arrays and not part.counts_toward_mass:
            notes.append(f"{part.name}: does not count toward the mass (drawn for a flexible array?), left out: "
                         "the arrays have nodes of their own")
            continue
        if part.mass_kg <= 0.0 and part.name not in geom.surface_parts:
            notes.append(f"{part.name}: no mass and no outer faces, left out")
            continue
        name = choice.node or (default[part.name] if default[part.name] in shared
                               else _unique(default[part.name], taken))
        if name in nodes:
            nodes[name].parts.append(part.name)
            notes.append(f"{part.name}: joins node {name!r}")
        else:
            nodes[name] = ThermalNodeConfig(name=name, parts=[part.name], material=choice.material)
            kind = "external" if part.name in geom.surface_parts else "internal"
            notes.append(f"{part.name}: {kind} node {name!r}"
                         + ("" if part.mass_kg > 0.0 else ", no mass: give it a capacitance"))
        owner[part.name] = name
        if choice.coating:
            faces.append(ThermalFaceConfig(part=part.name, coating=choice.coating))
    for array in arrays:
        part = geometry.array_part(array.name)
        if options is not None and not options.choice(part).include:
            notes.append(f"flexible array {array.name}: left out (not included)")
            continue
        name = _unique(node_name(part), taken)
        nodes[name] = ThermalNodeConfig(name=name, parts=[part])
        owner[part] = name
        for face, coating in ARRAY_COATINGS.items():
            faces.append(ThermalFaceConfig(part=part, face=face, coating=coating))
        notes.append(f"flexible array {array.name}: node {name!r}, {array.mass_kg:g} kg, cells on its cell side "
                     "and black paint on its back; join it to the bus with its hinge's conductance (Conductors)")
    return list(nodes.values()), owner, faces


def _unique(name: str, taken: set[str]) -> str:
    """``name``, made unique among ``taken`` by "-1" suffixes, and taken."""
    while name in taken:
        name += "-1"
    taken.add(name)
    return name


def _contact_links(model, geom, owner: dict, notes: list[str], options: GenerateOptions | None = None) -> list:
    """Contact conductors between touching parts and from each enclosed
    part to its holder: one per pair of nodes, over the parts' summed
    touching areas (a pair of parts counted once); none inside a node."""
    coefficient = options.contact_coefficient_w_m2_k if options else None
    pairs: list[tuple[str, str, str, str, float]] = []  # part a, part b, node a, node b, area
    if options is None or options.contacts:
        for contact in geometry.contacts(geom):
            if contact.a in owner and contact.b in owner:
                pairs.append((contact.a, contact.b, owner[contact.a], owner[contact.b], contact.area_m2))
                notes.append(f"{contact.a} touches {contact.b} over {contact.area_m2:.4f} m^2: contact conductor")
    if options is None or options.mounts:
        for inner, holder in geometry.enclosures(model, geom).items():
            if inner in owner and holder in owner:
                area = geometry.mounting_area_m2(geom, inner)
                pairs.append((holder, inner, owner[holder], owner[inner], area))
                notes.append(f"{inner} sits in {holder}: mounted over its largest face, {area:.4f} m^2")
    areas: dict[tuple[str, str], float] = {}
    seen_parts: set[tuple[str, str]] = set()
    for part_a, part_b, a, b, area in pairs:
        key = (part_a, part_b)
        if key in seen_parts:
            continue
        seen_parts.add(key)
        if a == b:
            notes.append(f"{part_a} and {part_b} are both in node {a!r}: no conductor between them")
            continue
        pair = (a, b) if (b, a) not in areas else (b, a)
        areas[pair] = areas.get(pair, 0.0) + area
    return [conductors.contact(f"{a}--{b}", a, b, area, coefficient) for (a, b), area in areas.items()]


def _mesh(model, nodes, element_size_m, arrays, geom, notes: list[str], options: GenerateOptions | None = None):
    """Give every node a mesh of ``element_size_m`` [m] (``"auto"``:
    suggested), or of its parts' chosen size (the smallest of them), shell
    thickness and conductivity; check that the model cuts, note the
    element count and return the cut."""
    from .meshed import sizes_of

    size = (mesh_module.suggested_element_size_m(model) if element_size_m == "auto"
            else float(element_size_m))
    model_type = options.element_type if options else "quad"
    chosen = False
    outside = {part.name for part in model.parts if part.in_surface_model}
    for node in nodes:
        picks = [options.choice(part) for part in node.parts] if options else []
        own = [p.element_size_m for p in picks if p.element_size_m]
        if len(node.parts) > 1 and not own and not outside.intersection(node.parts):
            continue  # the units of a group: one temperature
        node_size = min(own) if own else size
        thickness = next((p.thickness_m for p in picks if p.thickness_m), None)
        conductivity = next((p.conductivity_w_m_k for p in picks if p.conductivity_w_m_k), None)
        kind = next((p.element_type for p in picks if p.element_type), model_type)
        node.mesh = ThermalMeshConfig(element_size_m=node_size, thickness_m=thickness,
                                      conductivity_w_m_k=conductivity, element_type=kind)
        chosen = chosen or node_size != size
    sizes = sizes_of(ThermalConfig(nodes=nodes))
    try:
        cut = mesh_module.build(model, sizes, arrays=arrays, derived=geom.derived)
    except mesh_module.MeshError as exc:
        raise ValueError(str(exc)) from exc
    counted = sum(len(cut.by_part.get(part, [])) for part in sizes)
    meshed = [node for node in nodes if node.mesh is not None]
    where = "the nodes" if chosen else "every node" if len(meshed) == len(nodes) else "every node with an outer face"
    notes.insert(0, f"meshed: {where} cut into elements of about {size:g} m"
                    + (" or their chosen size" if chosen else "") + f", {counted} elements in all "
                    "(each its own temperature; Element [m] blank on a node makes it lumped)")
    triangles = [node.name for node in meshed if node.mesh.element_type == "triangle"]
    if triangles:
        notes.insert(1, "triangles: " + ("every node" if len(triangles) == len(meshed) else ", ".join(triangles))
                     + " (each element cut in two; a sphere's and an imported mesh's triangles cut to size)")
    notes.extend(cut.notes)
    return cut
