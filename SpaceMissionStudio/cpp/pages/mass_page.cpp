//
//  SpaceMissionStudio
//
//  Licensor: 0h3xn4 (https://github.com/0h3xn4)
//
//  Licensed under the EUPL
//
//  SPDX-License-Identifier: EUPL-1.2
//
//  The European Union Public Licence v. 1.2 is in the files LICENSE
//  (English) and LICENSE.de (German) of the SpaceMissionStudio folder and
//  of every package. Third-party components, each under its own licence,
//  are listed in THIRD_PARTY_NOTICES.
//
// The spacecraft page Mass and drag.

#include "pages.h"
#include "spacecraft_tables.h"

#include "form.h"

namespace sms {

void
massPage(Form& form, const PageContext&)
{
    form.plain();
    form.number("dry_mass_kg",
                "Dry mass [kg]",
                { 0.001, 1000000, 3, 10, 150 },
                "Spacecraft mass WITHOUT propellant (the thrusters' propellant, in Orbit control and propulsion, is "
                "tracked separately). Affects acceleration from any force (thrust, drag, SRP) – a heavier spacecraft "
                "responds less to the same force.");

    form.group(
        "Center of mass and moments of inertia [kg*m^2] (about the center of mass)",
        "How the spacecraft's mass is distributed around its own body axes – resistance to being rotated about each "
        "axis, the rotational analog of mass. A larger value on an axis means a slower response (and a larger "
        "commanded torque needed) for a given attitude maneuver about that axis. Assumed diagonal (a 'principal axis' "
        "body frame, no cross-coupling terms) – the common simplifying assumption for a simple-shaped bus.");
    form.numbers("center_of_mass_b_m",
                 "Center of mass [m] (x, y, z from B)",
                 { -100, 100, 4, 0.01, 0 },
                 { 0, 0, 0 },
                 "Where the center of mass is, from body point B [m]. Facets, thrusters and sensors are placed from B, "
                 "so an offset gives drag, solar pressure and thrust a torque. An orbit-only run does not use it.");
    form.number("inertia_kg_m2[0]", "Ixx [kg*m^2]", { 0.001, 100000000, 3, 1, 20.5 });
    form.number("inertia_kg_m2[4]", "Iyy [kg*m^2]", { 0.001, 100000000, 3, 1, 20.5 });
    form.number("inertia_kg_m2[8]", "Izz [kg*m^2]", { 0.001, 100000000, 3, 1, 16 });
    form.slot("products_of_inertia"); // the products of inertia, which the form does not edit
    form.check("enable_gravity_gradient",
               "Enable gravity gradient torque",
               "Real torque from the central body's gravity acting across this spacecraft's own inertia (Basilisk's "
               "GravityGradientEffector). Usually negligible next to an active attitude controller's own torques, but "
               "real for a coasting (fsw_mode = None) or high-inertia spacecraft.");

    form.group("Atmospheric drag / solar radiation pressure", {}, "drag group");
    form.check("enable_drag",
               "Enable atmospheric drag",
               "Adds real air-drag deceleration (Basilisk's exponential or NRLMSISE-00 atmosphere model, set in "
               "Propagation setup) – the dominant force shrinking a LEO orbit over time. Negligible above ~800-1000 "
               "km; matters a lot below ~500 km. Turning this on with no station-keeping configured means the orbit "
               "will genuinely decay over the run.");
    form.number("drag_coeff",
                "Drag coefficient [-]",
                { 0.1, 10, 3, 0.1, 2.2 },
                "Dimensionless drag coefficient (Cd) – how efficiently the spacecraft's shape converts the local "
                "atmosphere into drag force. ~2.0-2.2 is a common default for a generic convex bus; a real value needs "
                "a shape-specific aerodynamic analysis.");
    form.number("drag_area_m2",
                "Drag cross-section area [m^2]",
                { 0.0001, 1000000, 4, 0.1, 0.8 },
                "Cross-sectional area facing the oncoming atmosphere – a flat-plate approximation, not the "
                "spacecraft's full surface area. Bigger = more drag force = faster orbit decay.");
    form.check("enable_srp",
               "Enable solar radiation pressure",
               "Adds the real, small push from sunlight photons reflecting/absorbing off the spacecraft (Basilisk's "
               "radiationPressure model) – automatically zero while the spacecraft is in Earth's shadow. Usually a "
               "minor effect next to drag in LEO, but the dominant long-term perturbation at GEO and beyond, where "
               "drag is negligible.");
    form.number("srp_coeff",
                "SRP reflectivity coefficient [-]",
                { 0, 3, 3, 0.1, 1.3 },
                "Reflectivity coefficient (Cr): 1.0 = a perfectly absorbing (black) surface, 2.0 = a perfectly "
                "reflecting (mirror) surface – a reflecting surface feels roughly twice the force for the same "
                "cross-section, since the photon's momentum reverses instead of just stopping.");
    form.number("srp_area_m2",
                "SRP cross-section area [m^2]",
                { 0.0001, 1000000, 4, 0.1, 1.5 },
                "Cross-sectional area facing the Sun – a flat-plate approximation, same idea as the drag area above "
                "but for sunlight pressure instead of atmosphere.");
    form.check("earth_radiation_pressure",
               "Add the Earth's albedo and infrared pressure",
               "Adds the push of the sunlight that the Earth reflects and of the infrared it emits, on the same area "
               "and coefficient (or facets) as the solar pressure (Basilisk's Earth radiation model). About a third of "
               "the solar pressure in a low orbit. Needs solar radiation pressure and the Earth as the central body.");

    form.group(
        "Surface facets (attitude-dependent drag / SRP)",
        "When facets are listed, enabled drag and SRP use them instead of the areas above. Needs full-attitude mode.",
        "facets group");
    form.note("Optional: drag and SRP then use these plates, follow the attitude and add torque.");
    auto* facets = new TableEditor(facetTable());
    addBoxGenerator(facets);
    form.edit("facets", {}, facets);
    form.check("facet_shadowing",
               "Shadow the facets with the 3D model",
               "Each facet pushes only with the part of it that the model's other parts leave open to the Sun or to "
               "the flow. Needs a 3D model and facets taken from it.");

    form.group("Arms and booms",
               "Segments that turn or slide during the run: their mass moves and acts on the body. Needs full-attitude "
               "mode and an rkf45/rkf78 integrator.",
               "arms group");
    form.note("Optional: each move of a segment turns and shifts the body. See the model page Arms and booms.");
    form.note("Hinged segments");
    form.edit("hinged_segments", {}, new TableEditor(hingedSegmentTable()));
    form.note("Sliding segments");
    form.edit("sliding_segments", {}, new TableEditor(slidingSegmentTable()));
    form.finish();
}

} // namespace sms
