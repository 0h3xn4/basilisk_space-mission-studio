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
#include "downlink.h"

#include <algorithm>
#include <cmath>
#include <limits>

using namespace sms::steps;

namespace {
constexpr double pi = 3.14159265358979323846;

double degrees(double angle)
{
    return angle * (180.0 / pi);
}

double radians(double angle)
{
    return angle * (pi / 180.0);
}
} // namespace

LinkGate::~LinkGate()
{
    for (Message<AccessMsgPayload>* message : accessOutMsgs) {
        delete message;
    }
}

void LinkGate::addStation(double marginAtOneMetre)
{
    stations_.push_back({ .marginAtOneMetre = marginAtOneMetre,
                          .turn = std::nullopt,
                          .closed = false,
                          .margins = {},
                          .angles = {},
                          .closings = {} });
    accessInMsgs.emplace_back();
    groundStateInMsgs.emplace_back();
    accessOutMsgs.push_back(new Message<AccessMsgPayload>);
}

void LinkGate::setLatitudes(int station, double geocentric, double geodetic)
{
    const double angle = geocentric - geodetic; // [rad]
    stations_.at(station).turn = { std::cos(angle), std::sin(angle) };
}

void LinkGate::setBoresight(const double boresight[3])
{
    boresight_ = vector(boresight);
}

void LinkGate::setCosinePattern(double peak, double exponent, double floor)
{
    pattern_ = Pattern::cosine;
    peak_ = peak;
    exponent_ = exponent;
    floor_ = floor;
}

void LinkGate::setTablePattern(const std::vector<double>& angles, const std::vector<double>& gains)
{
    pattern_ = Pattern::table;
    peak_ = gains.at(0);
    gainAngles_ = angles;
    gains_ = gains;
}

void LinkGate::setBeam(double width, double coefficient, double most)
{
    pattern_ = Pattern::beam;
    width_ = width;
    coefficient_ = coefficient;
    most_ = most;
}

void LinkGate::setGases(double zenith, double lowest)
{
    gases_ = { zenith, lowest };
}

void LinkGate::setPathTable(const std::vector<double>& elevations, const std::vector<double>& losses, double lowest)
{
    pathElevations_ = elevations;
    pathLosses_ = losses;
    pathLowest_ = lowest;
}

double LinkGate::pluginLoss(double)
{
    return 0.0;
}

void LinkGate::decided(double, int, bool, bool, double, double) {}

double LinkGate::offBoresight(const double position[3], const double attitude[3], const double stationPosition[3]) const
{
    if (!boresight_) {
        return 0.0;
    }
    const Vector line = product(mrpToMatrix(vector(attitude)), minus(vector(stationPosition), vector(position)));
    const double cosine = dot(*boresight_, line) / norm(line);
    return degrees(std::acos(std::clamp(cosine, -1.0, 1.0)));
}

/// `link_budget.pointing_loss_db`.
double LinkGate::pointingLoss(double angle) const
{
    switch (pattern_) {
        case Pattern::cosine: {
            const double theta = std::abs(angle);
            double gain = floor_;
            if (theta < 90.0) {
                gain = std::max(exponent_ > 0.0 ? peak_ + 10.0 * exponent_ * std::log10(std::cos(radians(theta))) : peak_,
                                floor_);
            }
            return peak_ - gain;
        }
        case Pattern::table:
            return peak_ - interpolated(std::abs(angle), gainAngles_, gains_);
        case Pattern::beam: {
            const double part = angle / width_;
            return angle != 0.0 ? std::min(most_, coefficient_ * (part * part)) : 0.0;
        }
        case Pattern::none:
            break;
    }
    return 0.0;
}

/// `link_budget.elevation_loss_function` at `link_budget.access_elevation_deg`.
double LinkGate::pathLoss(const Station& station, const AccessMsgPayload& access)
{
    double elevation = access.elevation; // [rad]
    if (station.turn) {
        const auto [cosine, sine] = *station.turn;
        const double* r = access.r_BL_L;
        const double south = cosine * r[0] - sine * r[2];
        const double zenith = sine * r[0] + cosine * r[2];
        const double range = std::sqrt(south * south + r[1] * r[1] + zenith * zenith);
        elevation = std::asin(range > 0.0 ? zenith / range : 0.0);
    }
    elevation = degrees(elevation);
    double loss = 0.0;
    if (gases_) {
        loss = gases_->first / std::sin(radians(std::max(elevation, gases_->second)));
    } else if (lossByPlugin) {
        loss = pluginLoss(elevation);
    }
    if (!pathElevations_.empty()) {
        const double first = pathElevations_.front();
        if (elevation < first) {
            const double used = std::min(first, std::max(elevation, pathLowest_));
            loss += pathLosses_.front() * std::sin(radians(first)) / std::sin(radians(used));
        } else {
            loss += interpolated(elevation, pathElevations_, pathLosses_);
        }
    }
    return loss;
}

void LinkGate::UpdateState(uint64_t CurrentSimNanos)
{
    const double t = static_cast<double>(CurrentSimNanos) * 1.0e-9; // [s]
    const bool due = thinner_.due(t, logInterval);
    if (due) {
        times_.push_back(t);
    }
    std::optional<SCStatesMsgPayload> state;
    for (std::size_t i = 0; i < stations_.size(); ++i) {
        Station& station = stations_[i];
        const AccessMsgPayload access = accessInMsgs[i]();
        double angle = std::numeric_limits<double>::quiet_NaN();
        double margin = angle;
        bool closed = false;
        if (access.hasAccess != 0) {
            if (!state) {
                state = scStateInMsg();
            }
            angle = offBoresight(state->r_BN_N, state->sigma_BN, groundStateInMsgs[i]().r_LN_N);
            margin = station.marginAtOneMetre - 20.0 * std::log10(access.slantRange) - pointingLoss(angle);
            if (attenuates()) {
                margin -= pathLoss(station, access);
            }
            closed = margin >= requiredMargin; // a NaN: no link
        }
        if (tellsDecisions && closed != station.closed) {
            decided(t, static_cast<int>(i), closed, access.hasAccess != 0, margin, angle);
        }
        station.closed = closed;
        AccessMsgPayload out{};
        out.hasAccess = closed ? 1 : 0;
        out.slantRange = access.slantRange;
        out.elevation = access.elevation;
        out.azimuth = access.azimuth;
        accessOutMsgs[i]->write(&out, moduleID, CurrentSimNanos);
        if (due) {
            station.margins.push_back(margin);
            station.angles.push_back(angle);
            station.closings.push_back(closed ? 1.0 : 0.0);
        }
    }
}

void DataLedger::addInstrument(double rate)
{
    rates_.push_back(rate);
    switchedInMsgs.emplace_back();
}

void DataLedger::transmit(bool) {}

void DataLedger::filled(double, bool, double) {}

void DataLedger::transmitted(double, bool, double) {}

void DataLedger::Reset(uint64_t)
{
    if (drivesPower) {
        transmit(false);
        powered_ = false;
    }
}

void DataLedger::UpdateState(uint64_t CurrentSimNanos)
{
    const double t = static_cast<double>(CurrentSimNanos) * 1.0e-9; // [s]
    const double now = storageInMsg().storageLevel;                 // [bit]
    double rate = 0.0;                                              // [bit/s] of the downlink
    if (previous_ && t > *previous_) {
        const double dt = t - *previous_; // [s]
        double total = level;             // [bit]
        const double lostBefore = lost_;
        for (std::size_t i = 0; i < rates_.size(); ++i) {
            const double made = switchedInMsgs[i].isLinked() ? switchedInMsgs[i]().baudRate : rates_[i]; // [bit/s]
            const double delta = std::nearbyint(made * dt); // [bit] as Basilisk's DataStorageUnitBase
            generated_ += delta;
            if (total + delta <= capacity) {
                total += delta;
            } else {
                lost_ += delta;
            }
        }
        const bool losing = lost_ > lostBefore;
        if (tellsDecisions && losing != losing_) {
            filled(t, losing, now);
        }
        losing_ = losing;
        const double removed = std::max(0.0, total - now); // [bit]
        downlinked_ += removed;
        rate = removed / dt;
    }
    previous_ = t;
    level = now;
    if (drivesPower) {
        const bool on = transmitterInMsg().baudRate < 0.0;
        if (tellsDecisions && on != transmitting_) {
            transmitted(t, on, now);
        }
        transmitting_ = on;
        if (powered_ != on) {
            transmit(on);
            powered_ = on;
        }
    }
    if (thinner_.due(t, logInterval)) {
        times_.push_back(t);
        downlinkRates_.push_back(rate);
        downlinkedBits_.push_back(downlinked_);
        lostBits_.push_back(lost_);
        generatedBits_.push_back(generated_);
    }
}
