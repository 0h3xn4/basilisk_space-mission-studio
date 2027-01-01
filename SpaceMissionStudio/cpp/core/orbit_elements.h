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
//  The functions translated from Basilisk keep its notice:
//
//  ISC License
//
//  Copyright (c) 2016, Autonomous Vehicle Systems Lab, University of Colorado at Boulder
//
//  Permission to use, copy, modify, and/or distribute this software for any
//  purpose with or without fee is hereby granted, provided that the above
//  copyright notice and this permission notice appear in all copies.
//
//  THE SOFTWARE IS PROVIDED "AS IS" AND THE AUTHOR DISCLAIMS ALL WARRANTIES
//  WITH REGARD TO THIS SOFTWARE INCLUDING ALL IMPLIED WARRANTIES OF
//  MERCHANTABILITY AND FITNESS. IN NO EVENT SHALL THE AUTHOR BE LIABLE FOR
//  ANY SPECIAL, DIRECT, INDIRECT, OR CONSEQUENTIAL DAMAGES OR ANY DAMAGES
//  WHATSOEVER RESULTING FROM LOSS OF USE, DATA OR PROFITS, WHETHER IN AN
//  ACTION OF CONTRACT, NEGLIGENCE OR OTHER TORTIOUS ACTION, ARISING OUT OF
//  OR IN CONNECTION WITH THE USE OR PERFORMANCE OF THIS SOFTWARE.
//

// The orbital elements of a run's recorded states (decision FAST-2).
//
// Sources: `rv2elem` and `clMeanOscMap` of Basilisk's Python module `orbitalMotion` (Autonomous Vehicle Systems Lab,
// University of Colorado at Boulder, ISC licence; the mean elements are from H. Schaub and J. L. Junkins, Analytical
// Mechanics of Space Systems, appendix F), written in C++ term by term, so that they give the same numbers. The bands
// near the critical inclination and the equator are this app's own (spacemissionstudio/engine/mean_elements.py).

#pragma once

#include <array>
#include <optional>

namespace sms::orbit {

/// Classical orbital elements; the angles in rad.
struct Elements
{
    double a = 0.0; // [m] semi-major axis
    double e = 0.0; // [-] eccentricity
    double i = 0.0; // inclination
    double raan = 0.0;
    double argp = 0.0;
    double f = 0.0; // true anomaly
};

/// The elements of an ellipse or a hyperbola from the position [m] and the velocity [m/s] about a body of `mu`
/// [m^3/s^2], as `orbitalMotion.rv2elem` gives them. Nothing for a state that needs that function's special cases
/// (straight or parabolic motion, numbers that are not finite): the Python code takes those. `fused`: the scalar
/// products round once per step, as numpy's do on a processor with AVX-512, and not once per product and per sum.
std::optional<Elements>
fromState(double mu, const std::array<double, 3>& position, const std::array<double, 3>& velocity, bool fused);

/// The mean elements of osculating ones, as engine/service.py `_mean_elements` makes them: without the first-order
/// periodic terms of `j2` [-] about a body of the equatorial radius `req_m`. Nothing for elements that the map
/// refuses: the Python code takes those.
std::optional<Elements>
meanOf(double req_m, double j2, const Elements& osculating);

} // namespace sms::orbit
