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


// The nodal thermal network solved in time: the port of thermal/solver.py's integrate, of thermal/sparse.py and of
// what they ask of thermal/network.py. Those modules say what is solved and why; the methods and the tolerances here
// are the same. Temperatures are kelvin.

#pragma once

#include <cstddef>
#include <cstdint>
#include <limits>
#include <span>
#include <vector>

namespace sms::thermal {

using Vector = std::vector<double>;

/// A table read by linear interpolation, held beyond its ends.
struct Table
{
    Vector x;
    Vector y;

    double at(double value) const;
    /// The integral from 0 to `upper`.
    double integral(double upper) const;
};

/// What joins nodes `i` and `j`, one entry for each.
struct Links
{
    std::vector<std::size_t> i;
    std::vector<std::size_t> j;
    Vector value; // [W/K], or eA [m^2] of a radiative link
};

struct ConductorTable
{
    std::size_t conductor;
    double factor; // [m] section over length, times the pair's share
    Table conductivity; // [degC] to [W/(m*K)]
};

struct HeatPipe
{
    std::size_t i;
    std::size_t j;
    double on_w_k;
    double off_w_k;
    double low_k;
    double high_k;
};

struct CapacityTable
{
    std::size_t node;
    double mass_kg;
    std::size_t table; // in Network::specificHeats
};

/// Some nodes and the share of each.
struct Weighted
{
    std::vector<std::size_t> nodes;
    Vector weights;

    double of(std::span<const double> temperature_k) const;
};

struct Heater
{
    enum class Failure
    {
        None,
        StuckClosed,
        StuckOpen
    };
    Weighted targets;
    Weighted sensed;
    double power_w = 0.0;
    bool always = false; // its power does not follow the thermostat (sizing)
    bool backup = false; // a second thermostat in series
    double backup_on_k = 0.0;
    double backup_off_k = 0.0;
    Failure failure = Failure::None;
};

struct Network
{
    std::size_t nodes = 0;
    bool dense = false; // few nodes: the full matrix; else conjugate gradients over the links
    Vector capacitance_j_k;
    Vector dissipation_w;
    Vector emission_w_k4;
    Links conductors;
    std::vector<ConductorTable> conductorTables;
    std::vector<HeatPipe> pipes;
    Links radiative;
    std::vector<Table> specificHeats; // [K] to [J/(kg*K)]
    std::vector<CapacityTable> capacityTables;
    std::vector<Heater> heaters;
};

/// What an integration starts from and follows. `n` times, `m` nodes, `h` heaters.
struct Course
{
    std::span<const double> time_s;       // n
    std::span<const double> absorbed_w;   // n x m
    std::span<const double> set_points_k; // n x h x 2: on, off
    std::span<const double> start_k;      // m
    std::span<const std::uint8_t> on;     // h, or empty
    std::span<const double> before_k;     // m: one step before the start, or empty
    double before_s = 0.0;                // [s] that step
};

/// Where an integration writes, `p` heat pipes.
struct History
{
    std::span<double> temperature_k;    // n x m
    std::span<std::uint8_t> heater_on;  // n x h
    std::span<std::uint8_t> pipe_on;    // n x p
};

enum class Outcome
{
    Solved = 0,
    LooseNode = 1,         // no capacity, no emission and no link
    NotDefinite = 2,       // the network matrix is not positive definite
    NoLinearSolution = 3,  // the conjugate gradients did not converge
    Singular = 4,          // the full matrix is singular
    NewtonDidNotSettle = 5 // no convergence of Newton's method
};

struct Report
{
    Outcome outcome = Outcome::Solved;
    std::size_t step = 0; // where it stopped
};

/// BDF2 over the times (variable step, the first one backward Euler), with Newton's method in each step.
Report integrate(const Network& network, const Course& course, const History& history);

} // namespace sms::thermal
