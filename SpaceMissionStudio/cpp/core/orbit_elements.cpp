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

#include "orbit_elements.h"

#include "../step_modules/numbers.hpp"
#include "../step_modules/products.hpp"

#include <algorithm>
#include <cmath>
#include <limits>

namespace sms::orbit {

namespace {

using steps::modulo;
using steps::pi;
using steps::Vector;

constexpr double kTwoPi = 2.0 * pi;
constexpr double kEpsilon = std::numeric_limits<double>::epsilon();
constexpr double kSingular = 1.0e-12; // [-] below it, the direction of the node or the perigee is noise

/// The C library's power, as Python's `**` calls it: a compiler may turn a power of 2 that it sees into a product,
/// which is rounded otherwise.
__attribute__((noinline)) double
power(double base, double exponent)
{
    const volatile double unseen = exponent;
    return std::pow(base, unseen);
}

Vector
cross(const Vector& a, const Vector& b)
{
    return {a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]};
}

Vector
divided(const Vector& a, double by)
{
    return {a[0] / by, a[1] / by, a[2] / by};
}

/// An angle of atan2 in [0, 2 pi), as `% (2 pi)` and the check after it give it.
double
turned(double angle)
{
    const double wrapped = modulo(angle, kTwoPi);
    return wrapped >= kTwoPi ? 0.0 : wrapped;
}

bool
finite(std::initializer_list<double> values)
{
    return std::all_of(values.begin(), values.end(), [](double value) { return std::isfinite(value); });
}

/// `E - sin(E)` without the cancellation at small angles (orbitalMotion._kepler_anomaly_difference).
double
anomalyDifference(double anomaly)
{
    if (anomaly > 0.5) {
        return anomaly - std::sin(anomaly);
    }
    const double multiplier = anomaly * anomaly * -1.0;
    double term = anomaly * anomaly * anomaly / 6.0;
    double difference = term;
    for (int index = 2; index < 9; ++index) {
        term *= multiplier / static_cast<double>((2 * index) * (2 * index + 1));
        difference += term;
    }
    return difference;
}

/// Kepler's equation by Newton's iteration between two bounds (orbitalMotion.M2E).
std::optional<double>
eccentricAnomaly(double meanAnomaly, double e)
{
    if (e == 0.0 || meanAnomaly == 0.0) {
        return meanAnomaly;
    }
    const double reduced =
        std::abs(meanAnomaly) <= pi ? meanAnomaly : std::atan2(std::sin(meanAnomaly), std::cos(meanAnomaly));
    const double mean = std::abs(reduced);
    double lower = mean;
    double upper = pi;
    double anomaly = mean;
    for (int iteration = 0; iteration < 200; ++iteration) {
        const double residual = (1.0 - e) * anomaly + e * anomalyDifference(anomaly) - mean;
        const double derivative = (1.0 - e) + 2.0 * e * power(std::sin(0.5 * anomaly), 2.0);
        const double correction = residual / derivative;
        if (std::abs(correction) <= 4.0 * kEpsilon * std::abs(anomaly)) {
            return meanAnomaly + std::copysign(anomaly - mean, reduced);
        }
        (residual > 0.0 ? upper : lower) = anomaly;
        double candidate = anomaly - correction;
        if (!(lower < candidate && candidate < upper)) {
            candidate = 0.5 * (lower + upper);
        }
        if (candidate == anomaly) {
            return meanAnomaly + std::copysign(anomaly - mean, reduced);
        }
        anomaly = candidate;
    }
    return std::nullopt;
}

/// orbitalMotion.clMeanOscMap from osculating to mean elements. The names and the order of the terms are those of
/// that function; (F.n) are the equations of the book's appendix F.
std::optional<Elements>
mapped(double req, double j2, const Elements& oe)
{
    if (!finite({req, j2, oe.a, oe.e, oe.i, oe.raan, oe.argp, oe.f}) || req <= 0.0 || j2 == 0.0 || oe.a <= 0.0 ||
        !(oe.e >= 0.0 && oe.e < 1.0) || !(oe.i >= 0.0 && oe.i <= pi)) {
        return std::nullopt;
    }
    const double a = oe.a;
    const double e = oe.e;
    const double omega = oe.argp;
    const bool retrograde = oe.i > pi / 2.0;
    const double i = retrograde ? pi - oe.i : oe.i;
    const double Omega = retrograde ? -oe.raan : oe.raan;
    const double ci = std::cos(i);
    const double si = std::sin(i);
    const double ci2 = power(ci, 2.0);
    const double ci4 = power(ci, 4.0);
    const double ci6 = power(ci, 6.0);
    const double si2 = power(si, 2.0);
    if (std::abs(1.0 - 5.0 * ci2) <= std::sqrt(kEpsilon)) {
        return std::nullopt;
    }
    const double f = std::atan2(std::sin(oe.f), std::cos(oe.f));
    const double E =
        2.0 * std::atan2(std::sqrt(1.0 - e) * std::sin(f / 2.0), std::sqrt(1.0 + e) * std::cos(f / 2.0));
    const double M = E - e * std::sin(E);
    const double gamma2 = -1.0 * j2 / 2.0 * power(req / a, 2.0);
    const double eta = std::sqrt(1.0 - e * e);
    const double eta2 = power(eta, 2.0);
    const double eta3 = power(eta, 3.0);
    const double eta6 = power(eta, 6.0);
    const double gamma2p = gamma2 / power(eta, 4.0);
    const double cf = std::cos(f);
    const double sf = std::sin(f);
    const double cf2 = power(cf, 2.0);
    const double cf3 = power(cf, 3.0);
    const double e2 = power(e, 2.0);
    const double a_r = (1.0 + e * cf) / eta2;
    const double a_r3 = power(a_r, 3.0);
    const double inclination_ratio = (1.0 - 15.0 * ci2) / (1.0 - 5.0 * ci2);
    const double inclination_factor = si2 * inclination_ratio;
    const double c2w = std::cos(2.0 * omega);
    const double s2w = std::sin(2.0 * omega);
    const double c2w1f = std::cos(2.0 * omega + f);
    const double s2w1f = std::sin(2.0 * omega + f);
    const double c2w2f = std::cos(2.0 * omega + 2.0 * f);
    const double s2w2f = std::sin(2.0 * omega + 2.0 * f);
    const double c2w3f = std::cos(2.0 * omega + 3.0 * f);
    const double s2w3f = std::sin(2.0 * omega + 3.0 * f);
    const double band = 1.0 - 5.0 * ci2;
    const double band2 = power(band, 2.0);

    const double ap =
        a + a * gamma2 * ((3.0 * ci2 - 1.0) * (a_r3 - 1.0 / eta3) + 3.0 * si2 * a_r3 * c2w2f); // (F.7)
    const double de1 = gamma2p / 8.0 * e * eta2 * inclination_factor * c2w;                    // (F.8)
    const double de = de1 + eta2 / 2.0 *
                                (gamma2 * ((3.0 * ci2 - 1.0) / eta6 *
                                               (e * eta + e / (1.0 + eta) + 3.0 * cf + 3.0 * e * cf2 + e2 * cf3) +
                                           3.0 * (1.0 - ci2) / eta6 * (e + 3.0 * cf + 3.0 * e * cf2 + e2 * cf3) *
                                               c2w2f) -
                                 gamma2p * (1.0 - ci2) * (3.0 * c2w1f + c2w3f)); // (F.9)
    const double di = gamma2p / 8.0 * si * ci *
                      (-e2 * inclination_ratio * c2w +
                       4.0 * (3.0 * c2w2f + 3.0 * e * c2w1f + e * c2w3f)); // (F.10)
    double MpopOp =
        M + omega + Omega + gamma2p / 8.0 * eta3 * inclination_factor * s2w -
        gamma2p / 16.0 *
            (2.0 + e2 - 11.0 * (2.0 + 3.0 * e2) * ci2 - 40.0 * (2.0 + 5.0 * e2) * ci4 / band -
             400.0 * e2 * ci6 / band2) *
            s2w +
        gamma2p / 4.0 *
            (-6.0 * band * (f - M + e * sf) + (3.0 - 5.0 * ci2) * (3.0 * s2w2f + 3.0 * e * s2w1f + e * s2w3f)) -
        gamma2p / 8.0 * e2 * ci * (11.0 + 80.0 * ci2 / band + 200.0 * ci4 / band2) * s2w -
        gamma2p / 2.0 * ci * (6.0 * (f - M + e * sf) - 3.0 * s2w2f - 3.0 * e * s2w1f - e * s2w3f); // (F.11)
    const double ar_eta2 = power(a_r * eta, 2.0);
    const double edM_lp = gamma2p / 8.0 * e * eta3 * inclination_factor * s2w;
    const double edM_sp = -gamma2p / 4.0 * eta3 *
                          (2.0 * (3.0 * ci2 - 1.0) * (ar_eta2 + a_r + 1.0) * sf +
                           3.0 * (1.0 - ci2) *
                               ((-ar_eta2 - a_r + 1.0) * s2w1f + (ar_eta2 + a_r + 1.0 / 3.0) * s2w3f)); // (F.12)
    const double edM = edM_lp + edM_sp;
    MpopOp -= e / (eta * (1.0 + eta)) * edM_sp;
    const double dOmega = -gamma2p / 8.0 * e2 * ci * (11.0 + 80.0 * ci2 / band + 200.0 * ci4 / band2) * s2w -
                          gamma2p / 2.0 * ci *
                              (6.0 * (f - M + e * sf) - 3.0 * s2w2f - 3.0 * e * s2w1f - e * s2w3f); // (F.13)

    const double d1 = (e + de) * std::sin(M) + edM * std::cos(M); // (F.14)
    const double d2 = (e + de) * std::cos(M) - edM * std::sin(M); // (F.15)
    const double Mp = std::atan2(d1, d2);                         // (F.16)
    const double ep = steps::hypot(d1, d2);                       // (F.17)
    const double sh = std::sin(i / 2.0);
    const double ch = std::cos(i / 2.0);
    const double d3 = (sh + ch * di / 2.0) * std::sin(Omega) + sh * dOmega * std::cos(Omega); // (F.18)
    const double d4 = (sh + ch * di / 2.0) * std::cos(Omega) - sh * dOmega * std::sin(Omega); // (F.19)
    const double Omegap = std::atan2(d3, d4);                                                 // (F.20)
    const double sin_half_ip = steps::hypot(d3, d4);
    if (!finite({ap, ep, sin_half_ip, MpopOp}) || ap <= 0.0 || ep >= 1.0 || sin_half_ip > 1.0) {
        return std::nullopt;
    }
    const double ip = 2.0 * std::asin(sin_half_ip); // (F.21)
    const double omegap = MpopOp - Mp - Omegap;     // (F.22)
    const auto Ep = eccentricAnomaly(Mp, ep);
    if (!Ep) {
        return std::nullopt;
    }
    const double fp =
        2.0 * std::atan2(std::sqrt(1.0 + ep) * std::sin(*Ep / 2.0), std::sqrt(1.0 - ep) * std::cos(*Ep / 2.0));
    if (!finite({fp, omegap})) {
        return std::nullopt;
    }
    return Elements{ap, ep, retrograde ? pi - ip : ip, retrograde ? -Omegap : Omegap, omegap, fp};
}

/// engine/mean_elements.py `_map_at`: the map at the inclination `used`, the difference carried across.
std::optional<Elements>
mappedAt(double req, double j2, const Elements& source, double used)
{
    Elements moved = source;
    moved.i = used;
    auto target = mapped(req, j2, moved);
    if (!target) {
        return std::nullopt;
    }
    target->i += source.i - used;
    if (!(target->i >= 0.0 && target->i <= pi)) {
        target->i = target->i < 0.0 ? -target->i : 2.0 * pi - target->i;
        target->raan = modulo(target->raan + pi, kTwoPi);
        target->argp = modulo(target->argp + pi, kTwoPi);
    }
    return target;
}

/// engine/mean_elements.py `_equinoctial`: a, h, k, p, q and the true longitude.
std::array<double, 6>
equinoctial(const Elements& elements, bool retrograde)
{
    const double factor = retrograde ? -1.0 : 1.0;
    const double perigee = elements.argp + factor * elements.raan;
    const double half = std::tan((retrograde ? pi - elements.i : elements.i) / 2.0);
    return {elements.a,
            elements.e * std::sin(perigee),
            elements.e * std::cos(perigee),
            half * std::sin(elements.raan),
            half * std::cos(elements.raan),
            perigee + elements.f};
}

/// engine/mean_elements.py `_set_equinoctial`.
Elements
classical(const std::array<double, 6>& values, bool retrograde)
{
    const double factor = retrograde ? -1.0 : 1.0;
    const auto [a, h, k, p, q, longitude] = values;
    Elements made;
    made.a = a;
    made.e = steps::hypot(h, k);
    made.raan = modulo(std::atan2(p, q), kTwoPi);
    const double tilt = 2.0 * std::atan(steps::hypot(p, q));
    made.i = retrograde ? pi - tilt : tilt;
    const double perigee = std::atan2(h, k);
    made.argp = modulo(perigee - factor * made.raan, kTwoPi);
    made.f = modulo(longitude - perigee, kTwoPi);
    return made;
}

/// engine/mean_elements.py `cl_mean_osc_map` from osculating to mean elements.
std::optional<Elements>
bandedMean(double req, double j2, const Elements& source)
{
    constexpr double degree = pi / 180.0; // math.radians(1.0)
    const double critical = std::acos(std::sqrt(0.2));
    for (const double middle : {critical, pi - critical}) {
        if (!(std::abs(source.i - middle) < degree)) {
            continue;
        }
        const double lower = middle - degree;
        const double upper = middle + degree;
        const bool retrograde = source.i > pi / 2.0;
        const auto atLower = mappedAt(req, j2, source, lower);
        const auto atUpper = mappedAt(req, j2, source, upper);
        if (!atLower || !atUpper) {
            return std::nullopt;
        }
        const double weight = (upper - source.i) / (upper - lower);
        const auto low = equinoctial(*atLower, retrograde);
        const auto high = equinoctial(*atUpper, retrograde);
        std::array<double, 6> blended;
        for (std::size_t k = 0; k < 5; ++k) {
            blended[k] = high[k] + weight * (low[k] - high[k]);
        }
        blended[5] = high[5] + weight * (modulo(low[5] - high[5] + pi, kTwoPi) - pi);
        return classical(blended, retrograde);
    }
    if (source.i < degree) {
        return mappedAt(req, j2, source, degree);
    }
    if (source.i > pi - degree) {
        return mappedAt(req, j2, source, pi - degree);
    }
    return mapped(req, j2, source);
}

} // namespace

std::optional<Elements>
fromState(double mu, const std::array<double, 3>& position, const std::array<double, 3>& velocity, bool fused)
{
    if (!finite({mu, position[0], position[1], position[2], velocity[0], velocity[1], velocity[2]}) || mu <= 0.0) {
        return std::nullopt;
    }
    const auto dot = [fused](const Vector& a, const Vector& b) {
        return fused ? steps::dot(a, b) : a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
    };
    const double radius = steps::hypot(position);
    const double speedScale = std::sqrt(mu / radius);
    if (!(radius > 0.0) || !finite({radius, speedScale}) || speedScale == 0.0) {
        return std::nullopt;
    }
    const Vector rHat = divided(position, radius);
    const Vector v = divided(velocity, speedScale);
    const double speedSquared = dot(v, v);
    const double energy = 2.0 - speedSquared;
    constexpr double roundoff = 8.0 * kEpsilon;
    const Vector h = cross(rHat, v);
    const double momentum = steps::hypot(h);
    if (!std::isfinite(speedSquared) || std::abs(energy) <= roundoff * std::max(2.0, speedSquared) ||
        momentum <= roundoff * std::sqrt(speedSquared)) {
        return std::nullopt;
    }
    Elements made;
    made.a = radius / energy;
    const Vector hHat = divided(h, momentum);
    Vector eVector = cross(v, h);
    for (std::size_t k = 0; k < 3; ++k) {
        eVector[k] -= rHat[k];
    }
    made.e = steps::hypot(eVector);
    if (energy > 0.0 ? made.e >= 1.0 : made.e <= 1.0) {
        return std::nullopt;
    }
    Vector nHat{1.0, 0.0, 0.0};
    const double node = steps::hypot(-hHat[1], hHat[0]);
    if (node <= kSingular) {
        made.i = hHat[2] >= 0.0 ? 0.0 : pi;
    } else {
        nHat = divided({-hHat[1], hHat[0], 0.0}, node);
        made.i = std::atan2(node, hHat[2]);
    }
    const Vector eHat = made.e > kSingular ? divided(eVector, made.e) : nHat;
    made.raan = turned(std::atan2(nHat[1], nHat[0]));
    made.argp = turned(std::atan2(dot(hHat, cross(nHat, eHat)), dot(nHat, eHat)));
    made.f = turned(std::atan2(dot(hHat, cross(eHat, rHat)), dot(eHat, rHat)));
    if (made.e > 1.0 && made.f > pi) {
        made.f -= kTwoPi;
    }
    if (!finite({made.a, made.e, made.i, made.raan, made.argp, made.f, made.a * (1.0 + made.e)})) {
        return std::nullopt;
    }
    return made;
}

std::optional<Elements>
meanOf(double req_m, double j2, const Elements& osculating)
{
    constexpr double least = 1.0e-9; // [rad] the map divides by tan(i)
    if (!(osculating.e >= 0.0 && osculating.e < 1.0 && osculating.a > 0.0)) {
        return std::nullopt;
    }
    Elements source = osculating;
    source.i = std::min(std::max(source.i, least), pi - least);
    auto mean = bandedMean(req_m, j2, source);
    if (mean) {
        mean->raan = turned(mean->raan);
        mean->argp = turned(mean->argp);
        mean->f = turned(mean->f);
    }
    return mean;
}

} // namespace sms::orbit
