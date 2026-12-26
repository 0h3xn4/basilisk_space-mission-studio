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
"""The thermal analysis's outputs with their provenance, like every
other analysis's (``engine.analysis_records``): a JSON record, its
tables as CSV (summary, heaters, radiators, orbit-average heat flows,
the worst case per node with the margins), and the temperature and
heat-flow series as CSV, each with a provenance sidecar.

The worst case (``thermal.margins``, R5) is its own table,
:func:`worst_case_table`, beside :func:`tables`: it is read from the
summary, so the tables every earlier version wrote stay as they were."""

from __future__ import annotations

import csv
from pathlib import Path

from .. import output_provenance
from ..analyses import records as analysis_tables
from ..engine.analysis_records import _plain, _provenance

THERMAL_KIND = "thermal_analysis"
_METHOD = ("lumped-parameter network on the 3D model's parts; per-facet sunlight, albedo (Basilisk's albedo "
           "module) and planetary infrared (plate-to-sphere view factor); BDF2 with Newton; orbit-periodic "
           "start (docs/models/thermal.md)")


def tables(analysis) -> dict[str, list[dict]]:
    """``{name: rows}``: per case the node summary, the heaters, the
    radiators, the orbit-average heat flows and the thermal sensors on
    nodes (R14)."""
    summary, heaters, radiators, flows, sensors = [], [], [], [], []
    for case in analysis.cases:
        sensors += [reading.row(case.name) for reading in getattr(case, "sensors", None) or []]
        for node in case.summary:
            summary.append({"case": case.name, "node": node.name, "min_c": node.min_c, "max_c": node.max_c,
                            "mean_c": node.mean_c,
                            "operating_low_c": None if node.operating_c is None else node.operating_c[0],
                            "operating_high_c": None if node.operating_c is None else node.operating_c[1],
                            "cold_margin_k": node.cold_margin_k, "hot_margin_k": node.hot_margin_k})
        for heater in case.heaters:
            heaters.append({"case": case.name, "heater": heater.name, "node": heater.node,
                            "power_w": heater.power_w, "duty": heater.duty, "energy_wh": heater.energy_wh,
                            "orbit_average_w": heater.orbit_average_w, "sized_w": heater.sized_w})
        for radiator in case.radiators:
            radiators.append({"case": case.name, "node": radiator.node, "area_m2": radiator.area_m2,
                              "emitted_w": radiator.emitted_w, "absorbed_w": radiator.absorbed_w,
                              "rejected_w": radiator.rejected_w})
        for node, values in case.orbit_average.items():
            flows.append({"case": case.name, "node": node} | {f"{k}_w": v for k, v in values.items()
                                                               if not k.startswith(("conductor ", "heat pipe ",
                                                                                    "link "))})
    out = {"thermal_summary": summary}
    if heaters:
        out["thermal_heaters"] = heaters
    if radiators:
        out["thermal_radiators"] = radiators
    out["thermal_heat_flows"] = flows
    if sensors:  # thermal sensors that read a node (R14): only then, so other records stay as they were
        out["thermal_sensors"] = sensors
    return out


def worst_case_table(analysis) -> list[dict]:
    """The worst case per node over every case, with the margins
    (``thermal.margins.rows``)."""
    from . import margins

    return margins.rows(analysis.worst_cases())


def record(scenario, analysis, result=None) -> dict:
    """The JSON record of a thermal analysis."""
    prepared = analysis.prepared
    env = prepared.environment
    record_ = {
        "kind": THERMAL_KIND,
        "spacecraft": analysis.spacecraft,
        "inputs": {"thermal": _plain(prepared.spacecraft.thermal)},
        "model": {"method": _METHOD, "central_body": env.central_body, "inclination_deg": env.inclination_deg,
                  "inclination_band": env.band, "period_s": env.period_s,
                  "beta_deg": {"min": float(env.beta_deg.min()), "max": float(env.beta_deg.max())},
                  "beta_year_deg": None if prepared.beta_year is None else
                  {"min": prepared.beta_year[0], "max": prepared.beta_year[1]},
                  "facets": len(prepared.geometry.facets)},
        "results": {
            "cases": [{"name": c.name, "notes": c.notes,
                       "capacitance": dict(zip(c.network.names, c.network.capacitance_how, strict=True)),
                       "start": c.solution.start,
                       "periodic": None if c.solution.periodic is None else _plain(c.solution.periodic),
                       "energy_residual_j": c.solution.energy_residual_j,
                       "energy_throughput_j": c.solution.energy_throughput_j,
                       "step_check_k": c.solution.step_check_k,
                       **({"elements": len(c.elements.names)} if c.elements is not None else {}),
                       "flight": dict(c.flight),
                       **({"radiation": dict(c.radiation)} if c.radiation else {}),
                       "events": [_plain(e) for e in c.events]} for c in analysis.cases],
            "tables": tables(analysis),
            "worst_case": worst_case_table(analysis)},
        "findings": [f.to_dict() if hasattr(f, "to_dict") else {"message": str(f)} for f in analysis.findings()],
        "provenance": _provenance(scenario, {}),
    }
    if result is not None and getattr(result, "provenance", None) is not None:
        record_["provenance"]["run"] = _plain(result.provenance_record())
    return record_


def study_record(study: dict) -> dict:
    """A sweep or sensitivity study for the record (thermal review TH-09):
    its kind, case, parameter, columns and rows."""
    return {key: study[key] for key in ("kind", "case", "parameter", "title", "columns", "rows", "earlier")}


def write_study(study: dict, path, record_: dict) -> Path:
    """A study's table as CSV at ``path``, with its provenance sidecar."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(study["columns"])
        for row in study["rows"]:
            writer.writerow([f"{v:.6g}" if isinstance(v, float) else v for v in row])
    output_provenance.write_sidecar(path, dict(_plain(record_["provenance"]), kind=record_["kind"],
                                               study=study["kind"], case=study["case"],
                                               spacecraft=record_["spacecraft"]))
    return path


def write_tables(analysis, folder, record_: dict) -> list[Path]:
    """The tables (:func:`tables`) and every case's series as CSV in
    ``folder``, each with its provenance sidecar; returns the paths."""
    folder = Path(folder)
    written = analysis_tables.write_tables(tables(analysis) | {"thermal_worst_case": worst_case_table(analysis)},
                                           folder, record_)
    for case in analysis.cases:
        for series in case.series("thermal"):
            path = folder / (series.name.replace(".", "_").replace(" ", "_") + ".csv")
            with path.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.writer(handle)
                writer.writerow(["time_s", *[f"{c} [{series.units}]" for c in series.columns]])
                for t, row in zip(series.time_s, series.data, strict=True):
                    writer.writerow([f"{t:.3f}", *[f"{v:.6g}" for v in row]])
            output_provenance.write_sidecar(path, dict(_plain(record_["provenance"]), kind=record_["kind"],
                                                       series=series.name, spacecraft=record_["spacecraft"]))
            written.append(path)
        if case.elements is not None:
            written += write_elements(case, folder, record_)
    return written


def element_rows(case) -> list[dict]:
    """A meshed case's elements (TM-05): network node, named node, part,
    face, centroid, area and lowest, mean and highest temperature over the
    solve."""
    field = case.elements
    history = field.element_temperature_c()
    rows = []
    for k, element in enumerate(field.mesh.elements):
        node = int(field.node_of_element[k])
        if node < 0:
            continue
        values = history[:, k]
        rows.append({"element": k + 1, "network_node": field.names[node],
                     "node": case.network.names[int(field.group_of[node])], "part": element.part,
                     "face": element.face, "x_m": float(element.centroid_b[0]), "y_m": float(element.centroid_b[1]),
                     "z_m": float(element.centroid_b[2]), "area_m2": element.area_m2,
                     "min_c": float(values.min()), "mean_c": float(values.mean()), "max_c": float(values.max())})
    return rows


def write_elements(case, folder, record_: dict) -> list[Path]:
    """A meshed case's ``thermal_<case>_elements.csv`` (:func:`element_rows`)
    and ``thermal_<case>_element_temperature.csv`` (time, then a column
    per network node), each with its provenance sidecar."""
    folder = Path(folder)
    stem = f"thermal_{case.name}".replace(" ", "_").replace("/", "_")
    rows = element_rows(case)
    paths = []
    table = folder / f"{stem}_elements.csv"
    with table.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]) if rows else ["element"])
        writer.writeheader()
        for row in rows:
            writer.writerow({k: f"{v:.6g}" if isinstance(v, float) else v for k, v in row.items()})
    paths.append(table)
    history = folder / f"{stem}_element_temperature.csv"
    field = case.elements
    with history.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["time_s", *[f"{name} [degC]" for name in field.names]])
        for t, row in zip(field.time_s, field.temperature_c, strict=True):
            writer.writerow([f"{t:.3f}", *[f"{v:.6g}" for v in row]])
    paths.append(history)
    for path in paths:
        output_provenance.write_sidecar(path, dict(_plain(record_["provenance"]), kind=record_["kind"],
                                                   table=path.stem, spacecraft=record_["spacecraft"]))
    return paths


def write_plots(analysis, folder, record_: dict, png=None) -> list[Path]:
    """Every case's temperature plot and each node's heat-flow plot as SVG
    in ``folder`` (``thermal_<case>_temperature.svg``,
    ``thermal_<case>_<node>_heat_flow.svg``), each with its provenance
    sidecar; ``png(svg_text, path)``, when given, also writes each as PNG
    (the GUI renders them with Qt). Returns the paths."""
    from . import plots

    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    written = []
    for case in analysis.cases:
        pictures = [(f"thermal_{case.name}_temperature", plots.temperature_svg(case))]
        pictures += [(f"thermal_{case.name}_{node}_heat_flow", plots.heat_flow_svg(case, node))
                     for node in case.network.names]
        for stem, svg in pictures:
            stem = stem.replace(" ", "_").replace("/", "_")
            paths = [folder / f"{stem}.svg"]
            paths[0].write_text(svg, encoding="utf-8")
            if png is not None:
                paths.append(folder / f"{stem}.png")
                png(svg, paths[1])
            for path in paths:
                output_provenance.write_sidecar(path, dict(_plain(record_["provenance"]), kind=record_["kind"],
                                                           plot=stem, spacecraft=record_["spacecraft"]))
            written += paths
    return written
