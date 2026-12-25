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
"""A meshed thermal model (decisions TM-01 to TM-05): the geometry and the
network of a spacecraft whose thermal section has at least one node with
a ``mesh``.

- :func:`build_geometry`: every part cut by ``thermal.mesh`` (a meshed
  node's parts to its element size, every other part once per face); the
  thermal facets are the element skins that see the environment, each with
  the area other parts cover (element by element), so the environment,
  shading and exchange work per element as they do per face.
- :func:`build_network`: a meshed node becomes one network node per
  element (named ``"<node> #k"``), a lumped node stays one node. The
  named node keeps what the user gave it (TM-04):

  - its heat capacity, shared by its parts' mass and, within a part, by
    element area (thin shells);
  - conduction between neighbouring elements of the node, ``k t L / d``,
    with the thickness ``t`` given or the part's mass over its density
    and area, and the conductivity ``k`` given or aluminium 6061-T6's
    (TM-02); between two nodes that share a part (the panels of one box,
    by face entries) only the user's conductors, as in a lumped model;
  - a contact conductor on the element pairs that touch, by their shared
    area; any other conductor, heat pipe or radiative link on the
    elements of each end nearest the other end (within the larger element
    size), by area;
  - dissipations and heaters spread by area; a heater's thermostat reads
    the node's capacity-weighted mean temperature.

- :class:`Groups` maps each named node to its network nodes, for the
  results (``thermal.results.summarise_meshed``).

A lumped model never comes here: ``thermal.network.build`` solves it as
before, with the same numbers.
"""

from __future__ import annotations

import dataclasses
from dataclasses import dataclass, field

import numpy as np

from ..schema import thermal as thermal_schema
from . import conductors, library, mesh as mesh_module, network as network_module
from . import geometry as geometry_module
from .network import ZERO_C_K, FacetOptics, HeatPipe, Heater, Link, Network, ThermalModelError


def is_meshed(thermal) -> bool:
    """Whether a thermal section has a meshed node."""
    return thermal is not None and any(getattr(node, "mesh", None) is not None for node in thermal.nodes)


def sizes_of(thermal) -> dict:
    """``{part: element size [m]}`` of the meshed nodes' parts, and of the
    parts a face entry moves a face of to a meshed node (a panel node
    that owns a box's face; the smallest size where several meet)."""
    sizes = {}

    def cut(part, node):
        sizes[part] = mesh_module.combine(sizes.get(part), _cut_of(node, part))

    meshed = {node.name: node for node in thermal.nodes if node.mesh is not None}
    for node in meshed.values():
        for part in node.parts:
            cut(part, node)
    for entry in thermal.faces:
        if entry.node in meshed and entry.part:
            cut(entry.part, meshed[entry.node])
    return sizes


def _cut_of(node, part: str):
    """How ``node``'s mesh cuts ``part``: its element size (a number, as
    version 5), or a ``thermal.mesh.Cut`` with the element type and the
    sizes of the part's faces (version 6, MW-02/03)."""
    mesh = node.mesh
    size = float(mesh.element_size_m)
    faces = []
    for key, value in (mesh.face_sizes_m or {}).items():
        owner, face = thermal_schema.split_face_key(key, {part})
        if owner == part:
            faces.append((face, float(value)))
    kind = getattr(mesh, "element_type", "quad") or "quad"
    if kind == "quad" and not faces:
        return size
    return mesh_module.Cut(size, kind, tuple(sorted(faces)))


def build_geometry(spacecraft, thermal, base_dir=None, derived=None) -> geometry_module.Geometry:
    """The :class:`~thermal.geometry.Geometry` of a meshed model (module
    docstring): its facets are element skins, ``geometry.mesh`` the
    elements."""
    from ..model3d import model as model3d

    model = spacecraft.model
    arrays = list(getattr(spacecraft, "solar_arrays", None) or [])
    derived = derived if derived is not None else model3d.derive(model, base_dir=base_dir)
    lumped = geometry_module.build(model, base_dir, derived=derived, arrays=arrays)
    sizes = sizes_of(thermal)
    try:
        cut = mesh_module.build(model, sizes, arrays=arrays, derived=derived)
    except mesh_module.MeshError as exc:
        raise ThermalModelError(f"{spacecraft.name}: {exc}") from exc
    exposed = {(f.part, f.face) for f in lumped.facets}
    facets, of_skin = [], {}
    for element in cut.elements:
        for s, skin in enumerate(element.skins):
            if (element.part, skin.face) not in exposed or skin.area_m2 <= 0.0:
                continue
            of_skin[(element.index, s)] = len(facets)
            facets.append(geometry_module.ThermalFacet(element.part, skin.face, skin.group, float(skin.area_m2),
                                                       np.asarray(skin.normal_b, float),
                                                       np.asarray(skin.centroid_b, float), element.array,
                                                       element.index))
    geom = geometry_module.Geometry(derived, facets, {f.part for f in facets}, {a.name: a for a in arrays},
                                    mesh=cut, mesh_sizes=sizes)
    touches = mesh_module.contacts(cut)
    for touch in touches:
        for element, skin in ((touch.a, touch.skin_a), (touch.b, touch.skin_b)):
            index = of_skin.get((element, skin))
            if index is not None:
                geom._covered[index] = geom._covered.get(index, 0.0) + touch.area_m2
    geom._contacts = geometry_module.contacts(lumped)  # the part pairs that touch, for the generator's notes
    cut.touches = touches
    cut.lumped = lumped  # the whole faces, for the shading screen and the generator
    return geom


@dataclass
class Groups:
    """Each named node's network nodes and their weights (capacity shares)."""

    names: list[str]  # the named nodes, in the section's order
    members: list[np.ndarray]  # per named node: its network node indices
    weights: list[np.ndarray]  # per named node: capacity shares (sum 1)
    element_of: np.ndarray  # per network node: its element index in the mesh (-1 for a lumped node)
    group_of: np.ndarray  # per network node: its named node's index
    meshed: list[bool] = field(default_factory=list)
    node_of_element: np.ndarray | None = None  # per mesh element: its network node (-1: in no node)


def _material_density(part, node, materials) -> library.Sourced:
    for name in (part.material if hasattr(part, "material") else "", node.material):
        if name:
            found = library.density(name, materials)
            if found is not None:
                return found
    return library.default_density()


def _conductivity(node, part, materials) -> float:
    if node.mesh.conductivity_w_m_k is not None:
        return float(node.mesh.conductivity_w_m_k)
    for name in (getattr(part, "material", ""), node.material):
        if name:
            found = library.conductivity(name, materials)
            if found is not None:
                return found.value
    return library.DEFAULT_CONDUCTIVITY.value


def build_network(spacecraft, thermal, geometry) -> tuple[Network, Groups]:
    """The element network of a meshed model and its :class:`Groups`
    (module docstring). Raises :class:`ThermalModelError` as
    ``thermal.network.build`` does."""
    cut = geometry.mesh
    model = spacecraft.model
    materials = library.aged(list(model.materials) if model is not None else [], thermal.environment.age_years)
    parts = {p.name: p for p in model.parts} if model is not None else {}
    parts.update({p.name: p for p in geometry_module.array_parts(spacecraft)})
    named = [n.name for n in thermal.nodes]
    entries = {e.name: e for e in thermal.faces}

    element_node = _element_nodes(cut, thermal, entries)
    origin = _moved_from(cut, thermal, entries, element_node)
    names, element_of, group_of, index_of_element, members = _network_nodes(spacecraft, thermal, element_node)
    m = len(names)
    facets, unassigned = _facets(spacecraft, geometry, entries, parts, materials, index_of_element)
    capacitance, how, cp_tables, weights = _capacity(spacecraft, thermal, cut, parts, materials, members, element_of,
                                                     origin, index_of_element)

    links = _shell_links(thermal, cut, parts, materials, index_of_element, group_of)
    attach = _Attach(cut, names, members, element_of, thermal, index_of_element, getattr(cut, "touches", []),
                     parts)
    tables, table_weights = _typed_links(thermal, materials, named, attach, links)
    pipes = []
    for p in thermal.heat_pipes:
        for i, j, w in attach.pairs(named.index(p.a), named.index(p.b)):
            pipes.append(HeatPipe(p.name, i, j, float(p.conductance_w_k) * w, float(p.off_conductance_w_k) * w,
                                  p.operating_c[0] + ZERO_C_K, p.operating_c[1] + ZERO_C_K))
    radiative = []
    for r in thermal.radiative_links:
        for i, j, w in attach.spread(named.index(r.a), named.index(r.b)):
            radiative.append(Link(r.name, i, j, float(r.effective_area_m2) * w))

    dissipation, dissipations, profiles, scheduled = _dissipations(spacecraft, thermal, named, members, attach, m)
    heaters = _heaters(thermal, named, members, attach, weights)

    operating = [_limits_k(thermal.nodes[g].operating_c) for g in group_of]
    survival = [_limits_k(thermal.nodes[g].survival_c) for g in group_of]
    initial = np.array([np.nan if thermal.nodes[g].initial_c is None else thermal.nodes[g].initial_c + ZERO_C_K
                        for g in group_of])
    net = Network(names, capacitance, how, facets, links, pipes, radiative, dissipation, dissipations, heaters,
                  operating, survival, initial, list(dict.fromkeys(unassigned)), tables, cp_tables, sparse=True,
                  table_weights=table_weights, group_of=group_of, profiles=profiles,
                  scheduled=scheduled)
    node_of_element = np.full(len(cut.elements), -1, dtype=np.int64)
    for k, n in index_of_element.items():
        node_of_element[k] = n
    groups = Groups(named, [np.array(x, dtype=np.int64) for x in members], weights, element_of, group_of,
                    [n.mesh is not None for n in thermal.nodes], node_of_element)
    return net, groups


def _limits_k(value):
    """A node's limits [degC] in K, or None."""
    return None if value is None else (value[0] + ZERO_C_K, value[1] + ZERO_C_K)


def _element_nodes(cut, thermal, entries) -> dict[int, str]:
    """Each element's named node: a face entry naming a node moves it,
    else its part's node; then the element moves (version 11, EE-02)."""
    owner = {part: node.name for node in thermal.nodes for part in node.parts}
    element_node: dict[int, str] = {}
    for element in cut.elements:
        skin = element.skins[0]
        entry = network_module._face_entry(entries, element.part, skin.face, skin.group)
        node = entry.node if entry is not None and entry.node else owner.get(element.part)
        if node is not None:
            element_node[element.index] = node
    moves = getattr(thermal, "element_moves", None) or []
    if moves:
        as_cut = {name: node_elements(element_node, name) for name in {m.from_node for m in moves}}
        for move in moves:
            mine = as_cut[move.from_node]
            found = mesh_module.fingerprint([cut.elements[k] for k in mine])
            if found != move.cut:
                raise ThermalModelError(
                    f"element move {move.name!r}: {move.from_node!r} is cut otherwise than when its elements were "
                    f"picked ({len(mine)} elements now, fingerprint {found}, not {move.cut}), so the numbers name "
                    "other elements: pick them again on the mesh tab, or remove the move")
            beyond = [k for k in move.elements if k > len(mine)]
            if beyond:
                raise ThermalModelError(f"element move {move.name!r}: {move.from_node!r} has {len(mine)} elements, "
                                        f"no #{beyond[0]}")
            for k in move.elements:
                element_node[mine[k - 1]] = move.node
    return element_node


def _moved_from(cut, thermal, entries, element_node) -> dict[int, str]:
    """``{element index: the node it was moved from}`` of the elements an
    element move moved (EE-04: they keep that node's heat capacity)."""
    if not getattr(thermal, "element_moves", None):
        return {}
    plain = _element_nodes(cut, dataclasses.replace(thermal, element_moves=[]), entries)
    return {k: plain[k] for k, node in element_node.items() if plain.get(k) != node}


def node_elements(element_node: dict[int, str], node: str) -> list[int]:
    """The element indices of ``node`` in order: ``"<node> #k"`` is the
    k-th (element moves number a node's elements so, EE-02)."""
    return [k for k in sorted(element_node) if element_node[k] == node]


def picked_cut(cut, thermal, node: str) -> tuple[list[int], str]:
    """``(element indices, fingerprint)`` of ``node``'s elements as cut,
    before any element move: what an element move made now records."""
    entries = {e.name: e for e in thermal.faces}
    plain = dataclasses.replace(thermal, element_moves=[])
    mine = node_elements(_element_nodes(cut, plain, entries), node)
    return mine, mesh_module.fingerprint([cut.elements[k] for k in mine])


def _network_nodes(spacecraft, thermal, element_node):
    """Network nodes: one per element of a meshed node, one per lumped
    node. Returns names, element_of, group_of, index_of_element, members."""
    names, element_of, group_of = [], [], []
    index_of_element: dict[int, int] = {}
    members: list[list[int]] = [[] for _ in thermal.nodes]
    for g, node in enumerate(thermal.nodes):
        mine = [k for k in sorted(element_node) if element_node[k] == node.name]
        if node.mesh is None:
            for k in mine:
                index_of_element[k] = len(names)
            members[g].append(len(names))
            names.append(node.name)
            element_of.append(-1)
            group_of.append(g)
            continue
        if not mine:
            raise ThermalModelError(f"{spacecraft.name}: meshed node {node.name!r} has no part with a shape to cut")
        for count, k in enumerate(mine, start=1):
            index_of_element[k] = len(names)
            members[g].append(len(names))
            names.append(f"{node.name} #{count}")
            element_of.append(k)
            group_of.append(g)
    return (names, np.array(element_of, dtype=np.int64), np.array(group_of, dtype=np.int64), index_of_element,
            members)


def _facets(spacecraft, geometry, entries, parts, materials, index_of_element):
    """The element skins that see the environment, and the keys of the
    facets on no node. Raises when a facet has no optical values."""
    model = spacecraft.model
    facets, unassigned, missing = [], [], []
    for index, facet in enumerate(geometry.facets):
        node = index_of_element.get(facet.element)
        if node is None:
            unassigned.append(facet.key)
            continue
        entry = network_module._face_entry(entries, facet.part, facet.face, facet.group)
        alpha, eps, source = network_module.facet_optics(entry, facet, parts, model, materials)
        if alpha is None or eps is None:
            missing.append(facet.key)
            continue
        area = facet.area_m2 - geometry.covered_m2(index)
        if area <= 1.0e-12:
            continue
        if entry is not None and entry.area_scale is not None:  # a radiator sized beyond the 3D model (R12)
            area *= float(entry.area_scale)
        facets.append(FacetOptics(index, node, area, float(alpha), float(eps),
                                  bool(entry.radiator) if entry is not None else False, source))
    if missing:
        unique = list(dict.fromkeys(missing))
        shown = ", ".join(unique[:8]) + (", ..." if len(unique) > 8 else "")
        raise ThermalModelError(f"{spacecraft.name}: faces without absorptance and emissivity: {shown} -- give them "
                                "a coating or values in the thermal model's faces, or a material in the 3D model")
    return facets, unassigned


def _capacity(spacecraft, thermal, cut, parts, materials, members, element_of, origin=None, index_of_element=None):
    """Capacity: the named node's, shared by part mass, then by element
    area within a part. An element moved to another node (``origin``,
    EE-04) keeps its share of the node it was cut in: a split moves the
    mass with the elements. Returns capacitance, how, cp tables, weights."""
    origin = origin or {}
    capacitance = np.zeros(sum(len(x) for x in members))
    how = [""] * len(capacitance)
    cp_tables = {}
    weights: list[np.ndarray] = []
    moved_out: dict[str, list[int]] = {}  # node -> the network indices of its elements moved away
    for k, node_name in origin.items():
        moved_out.setdefault(node_name, []).append(index_of_element[k])
    moved_in = {index_of_element[k] for k in origin}
    for g, node in enumerate(thermal.nodes):
        idx = members[g]
        if node.mesh is None:
            total, where, table = network_module.node_capacitance(node, parts, materials, spacecraft.name)
            capacitance[idx[0]] = total
            how[idx[0]] = where
            if table is not None:
                cp_tables[idx[0]] = table
            weights.append(np.ones(1))
            continue
        own = [k for k in idx if k not in moved_in] + sorted(moved_out.get(node.name, []))
        if own:  # a node made of moved elements only has no capacity of its own
            total, where, table = network_module.node_capacitance(node, parts, materials, spacecraft.name)
            share = _shares(node, own, element_of, cut, parts)
            capacitance[own] = total * share
            for k, s in zip(own, share, strict=True):
                how[k] = f"{s:.4g} of node {node.name!r}: {where}"
                if table is not None:
                    cp_tables[k] = (table[0] * float(s), table[1])
        if not origin:
            weights.append(share)
        else:  # the capacity-weighted mean over the node's elements now
            mine = capacitance[idx]
            weights.append(mine / mine.sum() if mine.sum() > 0 else np.full(len(idx), 1.0 / len(idx)))
    for k in moved_in:
        how[k] += " (moved)"
    return capacitance, how, cp_tables, weights


def _shell_links(thermal, cut, parts, materials, index_of_element, group_of) -> list[Link]:
    """Conduction through the shells: between elements of one meshed node."""
    links: list[Link] = []
    for edge in mesh_module.edges(cut):
        a, b = index_of_element.get(edge.a), index_of_element.get(edge.b)
        if a is None or b is None or a == b:
            continue
        ga, gb = int(group_of[a]), int(group_of[b])
        node = thermal.nodes[ga]
        if ga != gb or node.mesh is None:
            continue  # two nodes sharing a part (panels of one box): as in a lumped model, the user's conductors
        part = parts[cut.elements[edge.a].part]
        thickness = _thickness(node, part, cut, materials)
        k = _conductivity(node, part, materials)
        links.append(Link(f"mesh {part.name}", a, b, k * thickness * edge.length_m / edge.distance_m,
                          f"{k:.4g} W/(m*K) x {thickness * 1e3:.3g} mm x {edge.length_m:.4g} m / "
                          f"{edge.distance_m:.4g} m"))
    return links


def _typed_links(thermal, materials, named, attach, links: list[Link]):
    """Append the typed conductors to ``links``; returns the conductivity
    tables and their weights by link index."""
    tables, table_weights = {}, {}
    for item in thermal.conductors:
        value = conductors.conductance(item, materials)
        pairs = attach.pairs(named.index(item.a), named.index(item.b), contact=item.kind == "contact")
        for i, j, w in pairs:
            links.append(Link(item.name, i, j, value.value_w_k * w, value.how))
            if item.kind == "material" and item.conductivity_table:
                tables[len(links) - 1] = (item, materials)
                table_weights[len(links) - 1] = w
    return tables, table_weights


def _dissipations(spacecraft, thermal, named, members, attach, m: int):
    """Each dissipation spread over its node's elements by area."""
    dissipation = np.zeros(m)
    dissipations, profiles, scheduled = [], [], []
    for item in thermal.dissipations:
        power = float(item.power_w) if item.power_w is not None else network_module._load_power(spacecraft, item.source)
        g = named.index(item.node)
        area = attach.area_shares(g)
        share = np.zeros(m)
        share[members[g]] += area
        if item.profile is not None:  # the power over time (R7), spread as the constant part
            scheduled.append((item.name, power * share, item.profile))
        else:
            dissipation[members[g]] += power * area
        dissipations.append((item.name, members[g][0], power, network_module.dissipation_how(item)))
        if item.source.startswith(thermal_schema.WHEEL_SOURCE):  # heat that follows the run (R14), spread as the constant part
            profiles.append((item.source, share))
    return dissipation, dissipations, profiles, scheduled


def _heaters(thermal, named, members, attach, weights) -> list[Heater]:
    """The enabled heaters; on a meshed node, spread by area and judged by
    the node's capacity-weighted mean."""
    heaters = []
    for h in thermal.heaters:
        if not h.enabled:
            continue
        g = named.index(h.node)
        idx = members[g]
        control = network_module.heater_control(h)
        sensor = control.pop("sensor_node")
        s = named.index(sensor) if sensor else g  # the thermostat's node (R7), else the heater's
        sensed = {} if len(members[s]) == 1 and s == g else {
            "sensed": tuple(members[s]), "sensed_weights": tuple(float(x) for x in weights[s])}
        spread = {} if len(idx) == 1 else {"targets": tuple(idx),
                                            "shares": tuple(float(x) for x in attach.area_shares(g))}
        heaters.append(Heater(h.name, idx[0], on_k=h.on_c + ZERO_C_K, off_k=h.off_c + ZERO_C_K, **control, **spread,
                              **sensed))
    return heaters


def _shares(node, idx: list, element_of: np.ndarray, cut, parts) -> np.ndarray:
    """Capacity shares of a meshed node's elements: by part mass (by area
    when its parts carry no mass), then by element area."""
    elements = [cut.elements[element_of[k]] for k in idx]
    part_area: dict[str, float] = {}
    for e in elements:
        part_area[e.part] = part_area.get(e.part, 0.0) + e.area_m2
    masses = {p: float(parts[p].mass_kg) if p in parts else 0.0 for p in part_area}
    total_mass = sum(masses.values())
    total_area = sum(part_area.values())
    share = []
    for e in elements:
        if total_mass > 0.0:
            part_share = masses[e.part] / total_mass
        else:
            part_share = part_area[e.part] / total_area
        share.append(part_share * e.area_m2 / part_area[e.part] if part_area[e.part] > 0 else 0.0)
    share = np.array(share, dtype=float)
    return share / share.sum() if share.sum() > 0 else np.full(len(idx), 1.0 / len(idx))


def _thickness(node, part, cut, materials) -> float:
    """A meshed part's shell thickness [m] (TM-02)."""
    if node.mesh.thickness_m is not None:
        return float(node.mesh.thickness_m)
    area = sum(e.area_m2 for e in cut.of_part(part.name))
    density = _material_density(part, node, materials).value
    value = mesh_module.thickness_m(part, area, density)
    return value if value > 0.0 else 1.0e-3  # [m] a massless part conducts as a 1 mm aluminium sheet


class _Attach:
    """Where a link between two named nodes lands on their network nodes
    (module docstring)."""

    def __init__(self, cut, names, members, element_of, thermal, index_of_element, touches, parts):
        self.cut = cut
        self.members = members
        self.element_of = element_of
        self.thermal = thermal
        self.index_of_element = index_of_element
        self.touches = touches
        centroids, areas = [], []
        for k in range(len(names)):
            e = element_of[k]
            if e >= 0:
                centroids.append(cut.elements[e].centroid_b)
                areas.append(cut.elements[e].area_m2)
            else:
                mine = [x for x, n in index_of_element.items() if n == k]
                if mine:
                    a = np.array([cut.elements[x].area_m2 for x in mine])
                    c = np.array([cut.elements[x].centroid_b for x in mine])
                    centroids.append((a[:, None] * c).sum(axis=0) / max(a.sum(), 1.0e-12))
                    areas.append(float(a.sum()))
                else:
                    centroids.append(np.zeros(3))
                    areas.append(0.0)
        self.centroids = np.array(centroids).reshape(-1, 3)
        self.areas = np.array(areas)

    def size(self, g: int) -> float:
        mesh = self.thermal.nodes[g].mesh
        return 0.0 if mesh is None else float(mesh.element_size_m)

    def area_shares(self, g: int) -> np.ndarray:
        idx = self.members[g]
        a = self.areas[idx]
        return a / a.sum() if a.sum() > 0 else np.full(len(idx), 1.0 / len(idx))

    def pairs(self, ga: int, gb: int, contact: bool = False) -> list:
        """``[(i, j, weight)]``: the touching element pairs (a contact
        conductor), else the nearest elements of each end."""
        a_idx, b_idx = self.members[ga], self.members[gb]
        if len(a_idx) == 1 and len(b_idx) == 1:
            return [(int(a_idx[0]), int(b_idx[0]), 1.0)]
        if contact:
            found: dict = {}
            a_set, b_set = set(a_idx), set(b_idx)
            for touch in self.touches:
                i, j = self.index_of_element.get(touch.a), self.index_of_element.get(touch.b)
                if i in a_set and j in b_set:
                    found[(i, j)] = found.get((i, j), 0.0) + touch.area_m2
                elif j in a_set and i in b_set:
                    found[(j, i)] = found.get((j, i), 0.0) + touch.area_m2
            total = sum(found.values())
            if total > 0.0:
                return [(i, j, w / total) for (i, j), w in found.items()]
        return self._nearest(ga, gb)

    def _nearest(self, ga: int, gb: int) -> list:
        a_idx, b_idx = np.asarray(self.members[ga]), np.asarray(self.members[gb])
        flip = len(a_idx) == 1
        if flip:
            a_idx, b_idx = b_idx, a_idx
        d = np.linalg.norm(self.centroids[a_idx][:, None, :] - self.centroids[b_idx][None, :, :], axis=2)
        nearest = d.min(axis=1)
        tolerance = max(self.size(ga), self.size(gb), 1.0e-3)
        chosen = np.nonzero(nearest <= nearest.min() + tolerance)[0]
        areas = self.areas[a_idx[chosen]]
        weights = areas / areas.sum() if areas.sum() > 0 else np.full(len(chosen), 1.0 / len(chosen))
        out = []
        for row, w in zip(chosen, weights, strict=True):
            i, j = int(a_idx[row]), int(b_idx[int(np.argmin(d[row]))])
            out.append((j, i, float(w)) if flip else (i, j, float(w)))
        return _merged(out)

    def spread(self, ga: int, gb: int) -> list:
        """A radiative link: every element of the meshed end (by area) to
        the nearest element of the other end."""
        a_idx, b_idx = np.asarray(self.members[ga]), np.asarray(self.members[gb])
        flip = len(a_idx) == 1 and len(b_idx) > 1
        if flip:
            a_idx, b_idx, ga, gb = b_idx, a_idx, gb, ga
        d = np.linalg.norm(self.centroids[a_idx][:, None, :] - self.centroids[b_idx][None, :, :], axis=2)
        weights = self.area_shares(ga)
        out = []
        for row, w in enumerate(weights):
            i, j = int(a_idx[row]), int(b_idx[int(np.argmin(d[row]))])
            out.append((j, i, float(w)) if flip else (i, j, float(w)))
        return _merged(out)


def _merged(pairs: list) -> list:
    found: dict = {}
    for i, j, w in pairs:
        found[(i, j)] = found.get((i, j), 0.0) + w
    return [(i, j, w) for (i, j), w in found.items()]
