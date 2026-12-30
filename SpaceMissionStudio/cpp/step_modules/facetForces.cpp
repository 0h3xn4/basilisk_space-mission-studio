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
#include "facetForces.h"

#include <algorithm>
#include <cmath>
#include <numeric>

using namespace sms::steps;

void BodyForce::addFacet(double area, const std::vector<double>& normal, const std::vector<double>& location,
                         const std::vector<double>& coefficients)
{
    facets_.push_back({ area, coefficients.at(0), coefficients.at(1), coefficients.at(2), fromPython(normal),
                        fromPython(location) });
}

void BodyForce::setTable(const std::vector<double>& directions, const std::vector<double>& lit, int nearest)
{
    directions_.clear();
    for (std::size_t i = 0; i + 2 < directions.size(); i += 3) {
        directions_.push_back(fromPython(directions, i));
    }
    table_ = lit;
    nearest_ = std::min(static_cast<std::size_t>(nearest), directions_.size());
}

std::vector<double> BodyForce::lit(const Vector& direction) const
{
    std::vector<double> out(facets_.size(), 1.0);
    const double size = norm(direction);
    if (size == 0.0) {
        return out;
    }
    const Vector d = over(direction, size);
    std::vector<double> along(directions_.size());
    std::transform(directions_.begin(), directions_.end(), along.begin(), [&](const Vector& one) { return dot(one, d); });
    std::vector<std::size_t> order(directions_.size());
    std::iota(order.begin(), order.end(), std::size_t{ 0 });
    std::partial_sort(order.begin(), order.begin() + static_cast<std::ptrdiff_t>(nearest_), order.end(),
                      [&](std::size_t a, std::size_t b) { return along[a] > along[b]; });
    order.resize(nearest_);
    std::vector<double> weights;
    double total = 0.0;
    for (const std::size_t one : order) {
        const double angle = std::acos(std::clamp(along[one], -1.0, 1.0));
        if (angle < 1.0e-9) { // the first is the nearest
            weights.assign(1, 1.0);
            total = 1.0;
            break;
        }
        weights.push_back(1.0 / angle);
        total += weights.back();
    }
    for (std::size_t facet = 0; facet < facets_.size(); ++facet) {
        double sum = 0.0;
        for (std::size_t k = 0; k < weights.size(); ++k) {
            sum = std::fma(table_[facet * directions_.size() + order[k]], weights[k] / total, sum);
        }
        out[facet] = sum;
    }
    return out;
}

BodyForce::Push BodyForce::radiation(const std::vector<double>& lit, const Vector& toward, double pressure) const
{
    Push out;
    for (std::size_t i = 0; i < facets_.size(); ++i) {
        const Facet& facet = facets_[i];
        const double cosine = dot(facet.normal, toward);
        const double projected = facet.area * lit[i] * cosine; // [m^2]
        if (projected > 0.0) {
            const double back = 2.0 * (facet.diffuse / 3.0 + facet.specular * cosine);
            const Vector force = times(plus(times(toward, 1.0 - facet.specular), times(facet.normal, back)),
                                       -pressure * projected);
            out.force = plus(out.force, force);
            out.torque = plus(out.torque, cross(facet.location, force));
        }
    }
    return out;
}

BodyForce::Push BodyForce::drag(const std::vector<double>& lit, const Vector& speed, double density) const
{
    Push out;
    const double size = norm(speed); // [m/s]
    if (size <= 1.0e-12) {
        return out;
    }
    const Vector flow = over(speed, size);
    for (std::size_t i = 0; i < facets_.size(); ++i) {
        const Facet& facet = facets_[i];
        const double projected = facet.area * lit[i] * dot(facet.normal, flow); // [m^2]
        if (projected > 0.0) {
            const Vector force = times(flow, -(0.5 * size * size * facet.drag * projected * density));
            out.force = plus(out.force, force);
            out.torque = plus(out.torque, cross(facet.location, force));
        }
    }
    return out;
}

double BodyForce::shaded(const std::vector<double>& lit, const Vector& direction) const
{
    const double size = norm(direction);
    if (size == 0.0) {
        return 0.0;
    }
    const Vector d = over(direction, size);
    std::vector<double> projected, hidden;
    for (std::size_t i = 0; i < facets_.size(); ++i) {
        projected.push_back(facets_[i].area * std::max(dot(facets_[i].normal, d), 0.0));
        hidden.push_back(projected.back() * (1.0 - lit[i]));
    }
    const double total = pairwiseSum(projected.data(), projected.size());
    return total <= 0.0 ? 0.0 : pairwiseSum(hidden.data(), hidden.size()) / total;
}

void BodyForce::apply(const Push& push, uint64_t now)
{
    force_ = push.force;
    torque_ = push.torque;
    CmdForceBodyMsgPayload force{};
    CmdTorqueBodyMsgPayload torque{};
    std::copy(force_.begin(), force_.end(), force.forceRequestBody);
    std::copy(torque_.begin(), torque_.end(), torque.torqueRequestBody);
    send(forceOutMsg, force, now);
    send(torqueOutMsg, torque, now);
}

void ShadowedFacets::Reset(uint64_t CurrentSimNanos)
{
    apply({}, CurrentSimNanos);
}

void ShadowedFacets::UpdateState(uint64_t CurrentSimNanos)
{
    const SCStatesMsgPayload state = scStateInMsg();
    const Matrix body = mrpToMatrix(vector(state.sigma_BN));
    Push push;
    double hidden = 0.0; // [-]
    if (solar) {
        const Vector sun = product(body, minus(vector(sunInMsg().PositionVector), vector(state.r_BN_N))); // [m]
        const double light = sunEclipseInMsg.isLinked() && sunEclipseInMsg.isWritten()
                                 ? sunEclipseInMsg().illuminationFactor
                                 : 1.0;
        const std::vector<double> part = lit(sun);
        const double distance = norm(sun);
        const double pressure = solarFlux / speedOfLight * std::pow(astronomicalUnit / distance, 2.0); // [N/m^2]
        push = radiation(part, over(sun, distance), pressure);
        push = { times(push.force, light), times(push.torque, light) };
        hidden = light > 0.0 ? shaded(part, sun) : 0.0;
    } else {
        Vector speed = vector(state.v_BN_N); // [m/s]
        if (windVelInMsg.isLinked() && windVelInMsg.isWritten()) {
            speed = minus(speed, vector(windVelInMsg().v_air_N));
        }
        speed = product(body, speed);
        const std::vector<double> part = lit(speed);
        push = drag(part, speed, atmoDensInMsg().neutralDensity);
        hidden = shaded(part, speed);
    }
    apply(push, CurrentSimNanos);
    // With the time of the state that it read: it runs before the spacecraft (SIM-06).
    if (const double t = seconds(scStateInMsg.timeWritten()); due(t)) {
        record("tLog", t);
        record("shadedLog", hidden);
    }
}

void EarthRadiationPush::starting() {}

void EarthRadiationPush::Reset(uint64_t CurrentSimNanos)
{
    starting();
    apply({}, CurrentSimNanos);
}

BodyForce::Push EarthRadiationPush::push(double flux, const Vector& direction) const
{
    if (!faceted()) {
        return { times(direction, coefficientReflection * area * flux / speedOfLight), {} };
    }
    const Vector toward = times(direction, -1.0);
    return radiation(shading ? lit(toward) : allLit(), toward, flux / speedOfLight);
}

void EarthRadiationPush::UpdateState(uint64_t CurrentSimNanos)
{
    const SCStatesMsgPayload state = scStateInMsg();
    const EarthRadiationMsgPayload light = earthRadiationInMsg();
    const Vector r = minus(vector(state.r_BN_N), vector(planetInMsg().PositionVector)); // [m]
    const double distance = norm(r);
    const double sine = distance > 0.0 ? std::min(1.0, radiusM / distance) : 1.0;
    const double net = 0.5 * (1.0 + std::sqrt(1.0 - sine * sine)); // [-]
    const Matrix body = mrpToMatrix(vector(state.sigma_BN));
    Push total;
    for (const auto& [flux, direction] : { std::pair{ light.albedoFlux, vector(light.albedoDir_N) },
                                           std::pair{ light.irFlux, vector(light.irDir_N) } }) {
        if (flux > 0.0) {
            const Push one = push(net * flux, product(body, direction));
            total = { plus(total.force, one.force), plus(total.torque, one.torque) };
        }
    }
    apply(total, CurrentSimNanos);
    if (const double t = seconds(scStateInMsg.timeWritten()); due(t)) { // as for the facets
        record("tLog", t);
        recordAll("fluxLog", std::array{ light.albedoFlux, light.irFlux });
        recordAll("forceLog", transposedProduct(body, total.force));
    }
}
