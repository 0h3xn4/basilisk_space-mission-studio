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

#include <Python.h>

#include "cfsTrial.h"

#include "architecture/utilities/bskLogging.h"

#include "cfs_link.hpp"

#include <algorithm>
#include <cmath>
#include <cstring>

using namespace sms::cfs;

namespace {

constexpr std::uint16_t kToLab = 0x1880, kTime = 0x1805, kTimeSendHk = 0x180D, kTimeHk = 0x0805, kStored = 0x18A9, kLimits = 0x18A4,
                        kLimitSample = 0x18A6, kMonitor = 0x0A01, kAdapter = 0x1A00;
constexpr std::int64_t kNoAnswerNs = 7'000'000'000;  // the housekeeping of cFS comes about each 5 s

/// A wait during which other Python threads (the window) go on.
template <class Wait>
auto without_python(Wait wait)
{
    if (PyGILState_Check() == 0) {
        return wait();
    }
    PyThreadState* const state = PyEval_SaveThread();
    auto result = wait();
    PyEval_RestoreThread(state);
    return result;
}

double ms(std::int64_t ns) { return static_cast<double>(ns) / 1e6; }

bool sleep_until(std::int64_t ns)
{
    std::this_thread::sleep_until(std::chrono::steady_clock::time_point(std::chrono::nanoseconds(ns)));
    return true;
}

}  // namespace

CfsTelemetry::CfsTelemetry() = default;
CfsTelemetry::~CfsTelemetry() = default;

void CfsTelemetry::open(int commandPort, int telemetryPort, int copyPort)
{
    try {
        link_ = std::make_unique<Link>(commandPort, telemetryPort, copyPort);
    } catch (const std::runtime_error& error) {
        throw BasiliskError(error.what());  // the only kind that Basilisk's wrapper gives to Python
    }
}

void CfsTelemetry::close() { link_.reset(); }

void CfsTelemetry::subscribe(int id)
{
    std::uint8_t data[8] = {};  // message ID, quality of service, depth, padding
    const auto value = static_cast<std::uint32_t>(id);
    std::memcpy(data, &value, 4);
    data[6] = 16;
    link_->send(command(kToLab, 0, 2, data, sizeof data));
}

bool CfsTelemetry::setUpCfs(std::uint32_t seconds, double limitS)
{
    startSeconds_ = seconds;
    char address[16] = "127.0.0.1";
    link_->send(command(kToLab, 0, 6, address, sizeof address));
    subscribe(kAdapter);
    if (answerId_ != 0) {
        subscribe(answerId_);
    }
    const std::uint32_t time[2] = {seconds, 0};
    const std::int64_t at = monotonic_ns();
    link_->send(command(kTime, 0, 7, time, sizeof time));
    return without_python([&] {
        // cFS time minus the time that was sent, from the answers that came back quickest (cfs_probe.cpp).
        double late_s = 1e18;
        const std::int64_t until = at + static_cast<std::int64_t>(limitS * 1e9);
        sleep_until(at + 50'000'000);
        for (int i = 0; i < 8 && monotonic_ns() < until; ++i) {
            link_->take();
            link_->send(command(kTimeSendHk, 0, 0));
            if (const auto answer = link_->wait_for(kTimeHk, until)) {
                late_s = std::min(late_s, static_cast<double>(answer->at_ns - at) / 1e9 -
                                              (time_of(answer->message).value() - seconds));
            }
        }
        if (late_s > 1e17) {
            return false;
        }
        // The first step comes 0.5 s from now: the time of cFS goes back so that it is `seconds` then.
        origin_ = monotonic_ns() + 500'000'000;
        const double back_s = static_cast<double>(origin_ - at) / 1e9 - late_s;
        const auto back_us = static_cast<std::uint64_t>(std::llround(std::fabs(back_s) * 1e6));
        const std::uint32_t adjust[2] = {static_cast<std::uint32_t>(back_us / 1'000'000), static_cast<std::uint32_t>(back_us % 1'000'000)};
        link_->send(command(kTime, 0, back_s > 0 ? 12 : 11, adjust, sizeof adjust));
        const std::uint16_t one[2] = {1, 0};
        link_->send(command(kStored, 0, 7, one, sizeof one));
        link_->send(command(kLimits, 0, 2, one, sizeof one));
        return true;
    });
}

void CfsTelemetry::addPort(int id, std::uint64_t payload, std::uint32_t size, std::uint64_t isWritten)
{
    ports_.push_back({static_cast<std::uint16_t>(id), reinterpret_cast<const std::uint8_t*>(payload), size,
                      reinterpret_cast<const std::int64_t*>(isWritten)});
}

void CfsTelemetry::waitForAnswer(int id, double limitS)
{
    answerId_ = static_cast<std::uint16_t>(id);
    answerLimitS_ = limitS;
}

std::uint64_t CfsTelemetry::wrongLayout() const { return link_ ? link_->wrong_layout() : 0; }

std::string CfsTelemetry::lastProblem() const { return link_ ? link_->last_problem() : std::string(); }

std::string CfsTelemetry::linkState() const
{
    if (!link_ || link_->last_arrival_ns() == 0) {
        return "not connected";
    }
    return monotonic_ns() - link_->last_arrival_ns() > kNoAnswerNs ? "no answer" : "connected";
}

void CfsTelemetry::Reset(std::uint64_t)
{
    if (sampleLimits && !guidInMsg.isLinked()) {
        throw BasiliskError("cFS link: the guidance message is not linked");
    }
}

void CfsTelemetry::UpdateState(std::uint64_t currentSimNanos)
{
    if (!link_) {
        return;
    }
    if (origin_ == 0) {
        origin_ = monotonic_ns();
    }
    const std::int64_t due = origin_ + static_cast<std::int64_t>(currentSimNanos);
    if (pace && monotonic_ns() < due) {
        without_python([&] { return sleep_until(due); });
    }
    const std::int64_t start = monotonic_ns();
    sendLate_.push_back(ms(start - due));
    Time time = Time::from_ns(currentSimNanos);
    time.seconds += startSeconds_;
    const auto count = [this](bool done) { ++(done ? sent : notSent); };
    Bytes answered;
    for (Port& port : ports_) {
        if (*port.written != 0) {
            const Bytes message = telemetry(port.id, port.sequence++, time, port.payload, port.size);
            count(link_->send(message));
            if (port.id == answerId_) {
                answered = message;
            }
        }
    }
    if (sampleLimits) {
        const AttGuidMsgPayload guidance = guidInMsg();
        const double* sigma = guidance.sigma_BR;
        const auto error_deg = static_cast<float>(
            4.0 * std::atan(std::sqrt(sigma[0] * sigma[0] + sigma[1] * sigma[1] + sigma[2] * sigma[2])) * 180.0 / 3.14159265358979323846);
        monitored_.push_back(error_deg);
        count(link_->send(telemetry(kMonitor, monitorSequence_++, time, &error_deg, sizeof error_deg)));
        const std::uint16_t all[4] = {0xFFFF, 0xFFFF, 1, 0};
        count(link_->send(command(kLimitSample, 0, 0, all, sizeof all)));
    }
    stepTimes_.push_back(ms(monotonic_ns() - start));
    if (!answered.empty()) {
        const std::int64_t deadline = start + static_cast<std::int64_t>(answerLimitS_ * 1e9);
        const auto answer = without_python([&] { return link_->wait_for(answerId_, deadline); });
        if (answer) {
            ++answers;
            different += answer->message != answered;
            trips_.push_back(ms(answer->at_ns - start));
        } else {
            ++late;
        }
    }
}

void CfsCommands::Reset(std::uint64_t currentSimNanos)
{
    wheels_ = rwAvailOutMsg.zeroMsgPayload;  // 0: available
    rwAvailOutMsg.write(&wheels_, moduleID, currentSimNanos);
}

void CfsCommands::UpdateState(std::uint64_t currentSimNanos)
{
    if (telemetry_ == nullptr || !telemetry_->link_) {
        return;
    }
    for (const Arrival& arrival : telemetry_->link_->take()) {
        const Bytes& message = arrival.message;
        if (id_of(message) != kAdapter) {
            continue;
        }
        std::uint32_t value = 0;
        const bool whole = message.size() == kCommandHeader + sizeof value;
        if (whole) {
            std::memcpy(&value, message.data() + kCommandHeader, sizeof value);
        }
        std::string line = std::to_string(static_cast<double>(currentSimNanos) / 1e9) + ' ' + std::to_string(message[6]) + ' ';
        if (!whole) {
            line += "refused: wrong length";
        } else if (message[6] == 0) {
            line += "no operation";
        } else if (message[6] != 2) {
            line += "refused: unknown function code";
        } else if (value < 1 || value > MAX_EFF_CNT) {
            line += "refused: no wheel " + std::to_string(value);
        } else {
            wheels_.wheelAvailability[value - 1] = UNAVAILABLE;
            rwAvailOutMsg.write(&wheels_, moduleID, currentSimNanos);
            line += std::to_string(value);
        }
        taken_ += line + '\n';
    }
}
