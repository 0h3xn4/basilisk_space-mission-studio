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
#include "formationControl.h"

#include "architecture/utilities/orbitalMotion.h"

#include <algorithm>
#include <cmath>
#include <limits>

using namespace sms::steps;

namespace {

constexpr double unknown = std::numeric_limits<double>::quiet_NaN();
constexpr double sampleInterval = 60.0; // [s] between two samples of the drag's estimate
enum RoeState { holding, planned, burnInPlane, burnAcross, drifting_, following };

/// The force that a law asks for, and its size; none where it is no number.
std::pair<Vector, double> asked(ReadFunctor<CmdForceInertialMsgPayload>& message)
{
    if (!message.isLinked()) {
        return { {}, 0.0 };
    }
    const Vector force = vector(message().forceRequestInertial);
    return { force, finite(force) ? norm(force) : 0.0 };
}

/// The mean elements of a state (a, e, i, node, periapsis, mean anomaly), or
/// nothing where it is no closed orbit: Basilisk's own map.
std::vector<double> meanElements(const Vector& r, const Vector& v, double mu, double req, double j2)
{
    if (!finite(r) || !finite(v) || !(norm(cross(r, v)) > 0.0)) {
        return {};
    }
    Vector position = r;
    Vector velocity = v;
    ClassicElements now{};
    rv2elem(mu, position.data(), velocity.data(), &now);
    if (!(now.e >= 0.0 && now.e < 1.0 && now.a > 0.0)) {
        return {};
    }
    ClassicElements mean{};
    clMeanOscMap(req, j2, &now, &mean, -1.0);
    const std::vector<double> found{ mean.a,     mean.e,     mean.i,
                                     mean.Omega, mean.omega, E2M(f2E(mean.f, mean.e), mean.e) };
    const bool numbers = std::all_of(found.begin(), found.end(), [](double value) { return std::isfinite(value); });
    return numbers ? found : std::vector<double>{};
}

/// `engine/roe.roe_from_mean_elements`.
std::vector<double> relative(const std::vector<double>& chief, const std::vector<double>& deputy)
{
    const double node = wrapped(deputy[3] - chief[3]);
    const double latitude = wrapped((deputy[4] + deputy[5]) - (chief[4] + chief[5]));
    return { (deputy[0] - chief[0]) / chief[0],
             wrapped(latitude + node * std::cos(chief[2])),
             deputy[1] * std::cos(deputy[4]) - chief[1] * std::cos(chief[4]),
             deputy[1] * std::sin(deputy[4]) - chief[1] * std::sin(chief[4]),
             deputy[2] - chief[2],
             node * std::sin(chief[2]) };
}

double dot2(double ax, double ay, double bx, double by)
{
    return std::fma(ay, by, 0.0 + ax * bx);
}

/// `engine/roe.min_radial_normal_separation` [m].
double separation(const std::vector<double>& roe, double semiMajorAxis)
{
    const double sumX = roe[2] + roe[4], sumY = roe[3] + roe[5];
    const double restX = roe[2] - roe[4], restY = roe[3] - roe[5];
    const double below = std::sqrt((dot2(roe[2], roe[3], roe[2], roe[3]) + dot2(roe[4], roe[5], roe[4], roe[5]))
                                   + std::sqrt(dot2(sumX, sumY, sumX, sumY)) * std::sqrt(dot2(restX, restY, restX, restY)));
    if (below == 0.0) {
        return 0.0;
    }
    return std::sqrt(2.0) * semiMajorAxis * std::abs(dot2(roe[2], roe[3], roe[4], roe[5])) / below;
}

} // namespace

void FormationBridge::retarget(double) {}

void FormationBridge::setSchedule(const std::vector<double>& targets, double interval)
{
    schedule_ = { targets, interval };
}

void FormationBridge::aim(double angle)
{
    if (angle != target_) {
        target_ = angle;
        retarget(angle);
    }
}

void FormationBridge::Reset(uint64_t CurrentSimNanos)
{
    state = 0;
    last_ = seconds(CurrentSimNanos);
    target_.reset();
    errors_.clear();
    relatives_.clear();
    aim(schedule_.at(*last_));
    pushFollower({}, CurrentSimNanos);
}

void FormationBridge::keep(double t, double error, double relative)
{
    if (!due(t)) {
        return;
    }
    record("tLog", t);
    record("errorDegLog", error);
    record("stateLog", fired_ ? 4.0 : 0.0);
    record("propellantLog", station_->propellant);
    record("deltaVLog", cumulativeDeltaV);
    record("relativeSmaLog", relative);
    record("commandedForceLog", peakCommand_);
    record("appliedForceLog", peakApplied_);
    fired_ = false;
    peakCommand_ = peakApplied_ = 0.0;
}

void FormationBridge::UpdateState(uint64_t CurrentSimNanos)
{
    const double t = seconds(CurrentSimNanos);
    const double step = stepTo(t);
    const SCStatesMsgPayload chief = scStateInMsgA();
    const SCStatesMsgPayload follower = scStateInMsgB();
    const Vector rA = vector(chief.r_BN_N), vA = vector(chief.v_BN_N);
    const Vector rB = vector(follower.r_BN_N), vB = vector(follower.v_BN_N);
    if (!(finite(rA) && finite(vA) && finite(rB) && finite(vB) && norm(cross(rA, vA)) > 0.0
          && norm(cross(rB, vB)) > 0.0)) {
        pushFollower({}, CurrentSimNanos);
        keep(t, unknown, unknown);
        return;
    }
    const double target = schedule_.at(t);
    aim(target); // counts from the law's next step
    const double latitude = argumentOfLatitude(rB, vB);
    errors_.add(t, wrapped((latitude - argumentOfLatitude(rA, vA)) - target), smoothingWindowS);
    relatives_.add(t, semiMajorAxis(rB, vB, mu) - semiMajorAxis(rA, vA, mu), smoothingWindowS);
    lastRelativeSmaM = relatives_.mean();
    const bool inSun = lit(t);
    const double whole = mass(); // [kg]
    if (vehicleOutMsg.isLinked()) {
        VehicleConfigMsgPayload vehicle = vehicleOutMsg.zeroMsgPayload;
        vehicle.massSC = whole;
        vehicleOutMsg.write(&vehicle, moduleID, CurrentSimNanos);
    }

    const auto [request, size] = asked(forceInMsg);
    peakCommand_ = std::max(peakCommand_, size);
    if (size > 0.0) {
        direction_ = over(request, size);
    }
    const bool held = heldByStation();
    double thrust = 0.0; // [N]
    if (!held && station_->propellant > 1e-9) {
        const double wanted = std::min(size, thrustN); // [N]
        thrust = station_->thruster
                     .fire({ this, wanted > 0.0, wanted * step / whole, 0.0, thrustN, whole, step, inSun, latitude,
                             norm(vB), std::sqrt(mu / std::pow(aNom, 3.0)) })
                     .thrust;
    }
    if (thrust > 0.0) {
        cumulativeDeltaV += thrust / whole * step;
        fired_ = true;
        peakApplied_ = std::max(peakApplied_, thrust);
    }
    state = thrust > 0.0 ? 4 : 0;
    burn(station_->propellant, thrust, step);
    if (!held) {
        pushFollower(times(direction_, thrust), CurrentSimNanos);
    }
    keep(t, degrees(errors_.circularMean()), lastRelativeSmaM);
}

void RoeFormation::plan(double, double, double, double) {}
void RoeFormation::retarget() {}

void RoeFormation::setTargets(const std::vector<double>& starts, const std::vector<double>& targets)
{
    starts_ = starts;
    targets_ = targets;
}

void RoeFormation::setBurns(const std::vector<double>& centres, const std::vector<double>& deltaVs,
                            const std::vector<int>& inPlane)
{
    waiting_.clear();
    for (std::size_t i = 0; i < centres.size(); ++i) {
        const Vector deltaV{ deltaVs[3 * i], deltaVs[3 * i + 1], deltaVs[3 * i + 2] };
        waiting_.push_back({ centres[i], deltaV, inPlane[i] != 0, norm(deltaV), 0 });
    }
}

void RoeFormation::Reset(uint64_t CurrentSimNanos)
{
    last_ = nextDecisionS = seconds(CurrentSimNanos);
    index_.reset();
    drifting = thrustBefore_ = false;
    waiting_.clear();
    firing_.reset();
    refreshed_.reset();
    dragTimes_.clear();
    dragValues_.clear();
    dragParts_.clear();
    firstSemiMajorAxis = dragRate = 0.0;
    dragEstimate = unknown;
    pushFollower({}, CurrentSimNanos);
}

void RoeFormation::keep(double t, double separation)
{
    if (!due(t)) {
        return;
    }
    record("tLog", t);
    for (int i = 0; i < 6; ++i) {
        record("roeLog", scaled_[i]);
        record("errorLog", error_[i]);
    }
    record("stateLog", logged_);
    record("deltaVLog", cumulativeDeltaV);
    record("propellantLog", station_->propellant);
    record("minSeparationLog", separation);
    record("targetIndexLog", static_cast<double>(index_.value_or(0)));
    record("commandedForceLog", peakCommand_);
    record("appliedForceLog", peakApplied_);
    const double perDay = (chief_.empty() ? unknown : chief_[0]) * 86400.0; // to [m/day]
    record("dragRateLog", dragEstimate * perDay);
    record("dragRateLog", dragRate != 0.0 ? dragRate * perDay : 0.0);
    logged_ = holding;
    peakCommand_ = peakApplied_ = 0.0;
}

void RoeFormation::note(int what)
{
    constexpr std::array<int, 6> ranks{ 0, 1, 3, 3, 2, 3 }; // a burn tells more than a drift, a drift more than a plan
    state = what;
    if (ranks[what] >= ranks[logged_]) {
        logged_ = what;
    }
}

void RoeFormation::sample(double t, double value, double semiMajorAxis, double meanMotion)
{
    if (firstSemiMajorAxis == 0.0) {
        firstSemiMajorAxis = semiMajorAxis;
        firstMeanMotion = meanMotion;
        dragJump_ = dragJumpM / semiMajorAxis;
    }
    if (!dragTimes_.empty() && !thrustBefore_ && t - dragTimes_.back() < sampleInterval) {
        return;
    }
    int part = 0;
    if (!dragTimes_.empty()) {
        const bool next = thrustBefore_ || std::abs(value - dragValues_.back()) > dragJump_;
        part = dragParts_.back() + (next ? 1 : 0);
    }
    dragTimes_.push_back(t);
    dragValues_.push_back(value);
    dragParts_.push_back(part);
    const double start = t - dragWindowS;
    std::ptrdiff_t old = 0;
    while (dragTimes_[static_cast<std::size_t>(old)] < start) {
        ++old;
    }
    if (old > 0) {
        dragTimes_.erase(dragTimes_.begin(), dragTimes_.begin() + old);
        dragValues_.erase(dragValues_.begin(), dragValues_.begin() + old);
        dragParts_.erase(dragParts_.begin(), dragParts_.begin() + old);
    }
}

double RoeFormation::fire(const Vector& direction, double wanted, double deltaV, double whole, double step, bool inSun,
                          double latitude, double speed, double meanMotion)
{
    if (heldByStation() || station_->propellant <= 1e-9) {
        return 0.0;
    }
    const double thrust = station_->thruster
                              .fire({ this, wanted > 0.0, deltaV, 0.0, wanted, whole, step, inSun, latitude, speed,
                                      meanMotion })
                              .thrust;
    if (thrust > 0.0) {
        direction_ = direction;
    }
    return thrust;
}

double RoeFormation::burns(double t, double step, const Vector& r, const Vector& v, double latitude, double meanMotion,
                           double whole, bool inSun)
{
    if (!firing_ && waiting_.empty() && t >= nextDecisionS) {
        plan(t, latitude, meanMotion, whole);
    }
    if (!firing_ && !waiting_.empty()) {
        const Burn next = waiting_.front();
        if (t >= next.centre - 0.5 * (next.left * whole / thrustN)) {
            firing_ = next;
            waiting_.erase(waiting_.begin());
        }
    }
    double thrust = 0.0; // [N]
    if (firing_) {
        Burn& now = *firing_;
        const Vector outward = over(r, norm(r));
        const Vector momentum = cross(r, v);
        const Vector normal = over(momentum, norm(momentum));
        const Vector along = cross(normal, outward);
        Vector direction = plus(plus(times(outward, now.deltaV[0]), times(along, now.deltaV[1])),
                                times(normal, now.deltaV[2]));
        direction = over(direction, norm(direction));
        if (!inSun) { // an orbit later, at the same place
            Burn later = now;
            firing_.reset();
            if (++later.tries >= eclipseRetries) {
                waiting_.clear();
                nextDecisionS = t;
            } else {
                later.centre += 2.0 * pi / meanMotion;
                waiting_.insert(waiting_.begin(), later);
                std::stable_sort(waiting_.begin(), waiting_.end(),
                                 [](const Burn& a, const Burn& b) { return a.centre < b.centre; });
            }
        } else {
            thrust = fire(direction, thrustN, now.left, whole, step, inSun, latitude, norm(v), meanMotion);
            now.left -= thrust / whole * step;
            const bool inPlane = now.inPlane;
            if (now.left <= 1e-9 || (thrust == 0.0 && !station_->thruster.ownedBy(this))) {
                firing_.reset();
                if (waiting_.empty()) {
                    nextDecisionS = t + 2.0 * pi / meanMotion * (drifting ? holdingCheckFraction : 1.0);
                }
            }
            if (thrust > 0.0) {
                note(inPlane ? burnInPlane : burnAcross);
            }
        }
    }
    if (thrust == 0.0) {
        note(drifting ? drifting_ : !waiting_.empty() || firing_ ? planned : holding);
    }
    return thrust;
}

double RoeFormation::follow(double t, double step, double speed, double latitude, double meanMotion, double whole,
                            bool inSun, bool changed)
{
    if (forceInMsg.isLinked() && (changed || !refreshed_ || t - *refreshed_ >= targetRefreshS)) {
        retarget();
        refreshed_ = t;
    }
    const auto [request, size] = asked(forceInMsg);
    peakCommand_ = std::max(peakCommand_, size);
    double thrust = 0.0; // [N]
    if (size > 0.0) {
        const double wanted = std::min(size, thrustN); // [N]
        thrust = fire(over(request, size), wanted, wanted * step / whole, whole, step, inSun, latitude, speed, meanMotion);
    }
    peakApplied_ = std::max(peakApplied_, thrust);
    note(thrust > 0.0 ? following : holding);
    return thrust;
}

void RoeFormation::UpdateState(uint64_t CurrentSimNanos)
{
    const double t = seconds(CurrentSimNanos);
    const double step = stepTo(t);
    const SCStatesMsgPayload chiefState = scStateInMsgA();
    const SCStatesMsgPayload follower = scStateInMsgB();
    const Vector r = vector(follower.r_BN_N), v = vector(follower.v_BN_N);
    const auto chief = meanElements(vector(chiefState.r_BN_N), vector(chiefState.v_BN_N), mu, req, j2);
    const auto deputy = meanElements(r, v, mu, req, j2);
    if (chief.empty() || deputy.empty() || std::abs(std::sin(chief[2])) < 1e-9) {
        pushFollower({}, CurrentSimNanos);
        scaled_.assign(6, unknown);
        error_.assign(6, unknown);
        keep(t, unknown);
        return;
    }
    chief_ = chief;
    const double a = chief[0];                             // [m]
    const double meanMotion = std::sqrt(mu / std::pow(a, 3.0)); // [rad/s]
    now_ = relative(chief, deputy);
    std::size_t index = 0;
    for (std::size_t k = 0; k < starts_.size(); ++k) {
        if (t >= starts_[k]) {
            index = k;
        }
    }
    const bool changed = index != index_;
    if (changed) {
        index_ = index;
        if (!firing_) { // a firing goes on to its end
            waiting_.clear();
        }
        drifting = false;
        nextDecisionS = t;
    }
    target_.resize(6);
    scaled_.resize(6);
    error_.resize(6);
    for (std::size_t i = 0; i < 6; ++i) {
        target_[i] = targets_[6 * index + i] / a;
        const double error = now_[i] - target_[i];
        scaled_[i] = now_[i] * a;
        error_[i] = (i == 1 ? wrapped(error) : error) * a;
    }
    if (estimateDrag) {
        sample(t, now_[0], a, meanMotion);
    }

    const double latitude = argumentOfLatitude(r, v);
    const bool inSun = lit(t);
    if (eclipseInMsg.isLinked()) {
        const auto bins = static_cast<double>(sunlit_.size());
        const auto bin = static_cast<std::size_t>(modulo(latitude, 2.0 * pi) / (2.0 * pi) * bins);
        sunlit_[bin % sunlit_.size()] = inSun ? 1 : 0;
    }
    const double whole = mass(); // [kg]
    const double thrust = impulsive ? burns(t, step, r, v, latitude, meanMotion, whole, inSun)
                                    : follow(t, step, norm(v), latitude, meanMotion, whole, inSun, changed);
    if (thrust > 0.0) {
        cumulativeDeltaV += thrust / whole * step;
    }
    burn(station_->propellant, thrust, step);
    const bool held = heldByStation();
    thrustBefore_ = thrust > 0.0 || held;
    if (!held) {
        pushFollower(times(direction_, thrust), CurrentSimNanos);
    }
    keep(t, separation(now_, a));
}
