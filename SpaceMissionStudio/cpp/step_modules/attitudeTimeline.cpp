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
#include "attitudeTimeline.h"

#include <algorithm>
#include <cmath>
#include <limits>

using namespace sms::steps;

namespace {

/// @brief `attitude_timeline.norm`: a plain sum, unlike `sms::steps::norm`.
double length(const Vector& v)
{
    return std::sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2]);
}

Vector unit(const Vector& v)
{
    return over(v, length(v));
}

/// @brief The frame that has `primaryB` along `primaryN` and `secondaryB` as near as it can be to `secondaryN`.
Matrix triad(const Vector& primaryB, const Vector& secondaryB, const Vector& primaryN, const Vector& secondaryN)
{
    const Vector t1 = unit(primaryB), t2 = unit(cross(primaryB, secondaryB));
    const Vector u1 = unit(primaryN), u2 = unit(cross(primaryN, secondaryN));
    return product(transposed({ t1, t2, cross(t1, t2) }), { u1, u2, cross(u1, u2) });
}

double angleDegrees(const Vector& a, const Vector& b)
{
    return degrees(std::acos(std::min(1.0, std::max(-1.0, dot(a, b)))));
}

Vector moved(const SpicePlanetStateMsgPayload& body, double dt)
{
    return plus(vector(body.PositionVector), times(vector(body.VelocityVector), dt));
}

} // namespace

void AttitudeTimeline::setInputs(int bodies, int spacecraft, int stations, int passes)
{
    bodyLinks.resize(static_cast<std::size_t>(bodies));
    spacecraftLinks.resize(static_cast<std::size_t>(spacecraft));
    stations_.resize(static_cast<std::size_t>(stations));
    accessLinks.resize(static_cast<std::size_t>(passes));
    visible_.resize(static_cast<std::size_t>(passes));
}

void AttitudeTimeline::setStation(int station, const std::vector<double>& position)
{
    stations_.at(static_cast<std::size_t>(station)) = fromPython(position);
}

void AttitudeTimeline::addEntry(const std::string& start, double time, int pass, const std::vector<double>& primary,
                                const std::vector<double>& secondary)
{
    entries_.push_back({ start, time, static_cast<std::size_t>(pass), fromPython(primary), fromPython(secondary), {}, false });
}

void AttitudeTimeline::addTarget(const std::string& kind, int index, const std::vector<double>& direction)
{
    entries_.back().targets.push_back({ kind, static_cast<std::size_t>(index), fromPython(direction) });
}

void AttitudeTimeline::Reset(uint64_t)
{
    active = -1;
    for (Entry& entry : entries_) {
        entry.started = false;
    }
    shaded_.reset();
    std::fill(visible_.begin(), visible_.end(), std::nullopt);
    radial_.reset();
    last_.reset();
}

AttitudeTimeline::State AttitudeTimeline::state()
{
    const NavTransMsgPayload trans = transInMsg();
    State now{ vector(trans.r_BN_N), vector(trans.v_BN_N), {}, {} };
    if (centralInMsg.isLinked()) {
        const SpicePlanetStateMsgPayload central = centralInMsg();
        now.central = vector(central.PositionVector);
        now.centralSpeed = vector(central.VelocityVector);
    }
    return now;
}

Vector AttitudeTimeline::position(const Target& target, double dt, const State& now)
{
    if (target.kind == "sun") {
        return moved(sunInMsg(), dt);
    }
    if (target.kind == "body") {
        return moved(bodyLinks[target.index](), dt);
    }
    if (target.kind == "spacecraft") {
        const SCStatesMsgPayload other = spacecraftLinks[target.index]();
        return plus(vector(other.r_BN_N), times(vector(other.v_BN_N), dt));
    }
    if (target.kind == "ground_station") {
        const Vector& station = stations_[target.index];
        if (!centralInMsg.isLinked()) {
            return station;
        }
        const SpicePlanetStateMsgPayload central = centralInMsg();
        Matrix turned = matrix(central.J20002Pfix);
        const Matrix rate = matrix(central.J20002Pfix_dot);
        for (int i = 0; i < 3; ++i) {
            turned[i] = plus(turned[i], times(rate[i], dt));
        }
        return plus(moved(central, dt), transposedProduct(turned, station));
    }
    return plus(now.central, times(now.centralSpeed, dt)); // nadir
}

Vector AttitudeTimeline::direction(const Target& target, double dt, const State& now)
{
    const Vector r = minus(now.r, now.central), v = minus(now.v, now.centralSpeed);
    const Vector acceleration = over(times(r, -mu), std::pow(length(r), 3.0)); // [m/s^2] over the short span only
    if (target.kind == "velocity") {
        return unit(plus(v, times(acceleration, dt)));
    }
    if (target.kind == "orbit_normal") {
        return unit(cross(plus(r, times(v, dt)), plus(v, times(acceleration, dt))));
    }
    if (target.kind == "inertial") {
        return unit(target.direction);
    }
    const Vector own = plus(plus(now.r, times(now.v, dt)), times(times(times(acceleration, 0.5), dt), dt));
    return unit(minus(position(target, dt, now), own));
}

Matrix AttitudeTimeline::frame(const Entry& entry, double dt, const State& now, bool& degenerate)
{
    const Vector primary = direction(entry.targets.at(0), dt, now);
    Vector secondary = direction(entry.targets.at(1), dt, now);
    if (length(cross(primary, secondary)) < parallelLimit) {
        degenerate = true;
        if (last_ && length(cross(primary, *last_)) >= parallelLimit) {
            secondary = *last_;
        } else {
            Vector helper{};
            std::size_t least = 0;
            for (std::size_t i = 1; i < 3; ++i) {
                least = std::abs(primary[i]) < std::abs(primary[least]) ? i : least;
            }
            helper[least] = 1.0;
            secondary = unit(cross(primary, helper));
        }
    } else if (dt == 0.0) {
        last_ = secondary;
    }
    return triad(entry.primary, entry.secondary, primary, secondary);
}

AttitudeTimeline::Events AttitudeTimeline::events(const State& now)
{
    Events found;
    if (eclipseInMsg.isLinked()) {
        const bool shaded = eclipseInMsg().illuminationFactor < eclipseBelow;
        found.shadeBegins = shaded_ && shaded && !*shaded_;
        found.shadeEnds = shaded_ && !shaded && *shaded_;
        shaded_ = shaded;
    }
    found.passBegins.resize(accessLinks.size());
    found.passEnds.resize(accessLinks.size());
    for (std::size_t pass = 0; pass < accessLinks.size(); ++pass) {
        if (accessLinks[pass].isWritten()) {
            const bool visible = accessLinks[pass]().hasAccess != 0;
            const std::optional<bool> before = visible_[pass];
            found.passBegins[pass] = before && visible && !*before;
            found.passEnds[pass] = before && !visible && *before;
            visible_[pass] = visible;
        }
    }
    const double radial = dot(minus(now.r, now.central), minus(now.v, now.centralSpeed)); // [m^2/s]
    found.periapsis = radial_ && *radial_ < 0.0 && radial >= 0.0;
    found.apoapsis = radial_ && *radial_ > 0.0 && radial <= 0.0;
    radial_ = radial;
    return found;
}

bool AttitudeTimeline::begins(Entry& entry, const Events& events, double t)
{
    if (entry.start == "time") {
        if (entry.started || t < entry.time - 1.0e-9) {
            return false;
        }
        entry.started = true;
        return true;
    }
    return (entry.start == "pass_start" && events.passBegins[entry.pass])
           || (entry.start == "pass_end" && events.passEnds[entry.pass])
           || (entry.start == "eclipse_entry" && events.shadeBegins)
           || (entry.start == "eclipse_exit" && events.shadeEnds) || (entry.start == "periapsis" && events.periapsis)
           || (entry.start == "apoapsis" && events.apoapsis);
}

void AttitudeTimeline::keep(double t, const std::optional<Matrix>& reference, bool degenerate)
{
    double primary = std::numeric_limits<double>::quiet_NaN(), secondary = primary; // [deg]
    if (reference && attInMsg.isLinked() && attInMsg.isWritten()) {
        const Entry& entry = entries_[static_cast<std::size_t>(active)];
        const Matrix body = mrpToMatrix(vector(attInMsg().sigma_BN));
        const auto error = [&](const Vector& axis) {
            return angleDegrees(transposedProduct(body, unit(axis)), transposedProduct(*reference, unit(axis)));
        };
        primary = error(entry.primary);
        secondary = degenerate ? secondary : error(entry.secondary);
    }
    record("tLog", t);
    record("entryLog", active);
    record("primaryErrorDegLog", primary);
    record("secondaryErrorDegLog", secondary);
    record("degenerateLog", degenerate ? 1.0 : 0.0);
}

void AttitudeTimeline::UpdateState(uint64_t CurrentSimNanos)
{
    const double t = seconds(CurrentSimNanos);
    const State now = state();
    const Events found = events(now);
    for (std::size_t i = 0; i < entries_.size(); ++i) {
        if (begins(entries_[i], found, t)) {
            active = static_cast<int>(i);
        }
    }
    AttRefMsgPayload out{};
    bool degenerate = false;
    std::optional<Matrix> reference;
    if (active >= 0) {
        const Entry& entry = entries_[static_cast<std::size_t>(active)];
        bool ignored = false;
        reference = frame(entry, 0.0, now, degenerate);
        const Matrix before = frame(entry, -rateStep, now, ignored);
        const Matrix after = frame(entry, rateStep, now, ignored);
        const Vector turn = matrixToRotation(product(after, transposed(before)));
        const Vector rate = over(transposedProduct(before, turn), 2.0 * rateStep); // [rad/s]
        const Vector sigma = matrixToMrp(*reference);
        std::copy(sigma.begin(), sigma.end(), out.sigma_RN);
        std::copy(rate.begin(), rate.end(), out.omega_RN_N);
    }
    send(attRefOutMsg, out, CurrentSimNanos);
    if (due(t)) {
        keep(t, reference, degenerate);
    }
}
