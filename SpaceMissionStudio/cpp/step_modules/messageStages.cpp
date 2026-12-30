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
#include "messageStages.h"

#include "numbers.hpp"

#include <algorithm>
#include <cmath>
#include <limits>
#include <sstream>
#include <stdexcept>

using namespace sms::steps;

void DensityFactor::addSpacecraft()
{
    atmoInMsgs.emplace_back();
    kept_.push_back(std::make_unique<Message<AtmoPropsMsgPayload>>());
    atmoOutMsgs.push_back(kept_.back().get());
}

void DensityFactor::Reset(uint64_t CurrentSimNanos)
{
    if (!std::isfinite(scale) || scale < 0.0) {
        std::ostringstream text;
        text << "the atmospheric density scale must be a finite number >= 0, got " << scale;
        throw std::invalid_argument(text.str());
    }
    if (std::all_of(atmoInMsgs.begin(), atmoInMsgs.end(), [](auto& reader) { return reader.isWritten(); })) {
        UpdateState(CurrentSimNanos);
    }
}

void DensityFactor::UpdateState(uint64_t CurrentSimNanos)
{
    for (std::size_t i = 0; i < atmoInMsgs.size(); ++i) {
        const AtmoPropsMsgPayload given = atmoInMsgs[i]();
        AtmoPropsMsgPayload payload{};
        payload.neutralDensity = given.neutralDensity * scale; // [kg/m^3]
        payload.localTemp = given.localTemp;                   // [K]
        atmoOutMsgs[i]->write(&payload, moduleID, CurrentSimNanos);
    }
}

void LoopStage::Reset(uint64_t CurrentSimNanos)
{
    before_.clear();
    startLogs();
    send(cmdTorqueOutMsg, CmdTorqueBodyMsgPayload{}, CurrentSimNanos); // for the reader's first step
}

void LoopStage::UpdateState(uint64_t CurrentSimNanos)
{
    const CmdTorqueBodyMsgPayload command = cmdInMsg.isWritten() ? cmdInMsg() : CmdTorqueBodyMsgPayload{};
    before_.push_back({ command.torqueRequestBody[0], command.torqueRequestBody[1], command.torqueRequestBody[2] });
    const std::size_t kept = static_cast<std::size_t>(delay_steps) + 1;
    if (before_.size() > kept) {
        before_.pop_front();
    }
    CmdTorqueBodyMsgPayload payload{};
    if (before_.size() == kept) {
        for (std::size_t i = 0; i < 3; ++i) {
            payload.torqueRequestBody[i] = gain * before_.front()[i]; // [N*m]
        }
    }
    send(cmdTorqueOutMsg, payload, CurrentSimNanos);
    if (guidInMsg.isLinked() && guidInMsg.isWritten()) {
        const AttGuidMsgPayload guidance = guidInMsg();
        const double* sigma = guidance.sigma_BR;
        const double size = std::sqrt(std::pow(sigma[0], 2.0) + std::pow(sigma[1], 2.0) + std::pow(sigma[2], 2.0));
        record("time_s", seconds(CurrentSimNanos));
        record("error_rad", std::isfinite(size) ? 4.0 * std::atan(size) : std::numeric_limits<double>::infinity());
    }
}

void WheelBiases::Reset(uint64_t CurrentSimNanos)
{
    for (std::size_t i = 0; i < wheels.size(); ++i) {
        if (!std::isfinite(wheels[i].torque)) {
            std::ostringstream text;
            text << "the torque bias of wheel " << i << " must be a finite number [N*m], got " << wheels[i].torque;
            throw std::invalid_argument(text.str());
        }
    }
    UpdateState(CurrentSimNanos);
}

void WheelBiases::UpdateState(uint64_t CurrentSimNanos)
{
    ArrayMotorTorqueMsgPayload payload = cmdInMsg.isWritten() ? cmdInMsg() : ArrayMotorTorqueMsgPayload{};
    for (std::size_t i = 0; i < wheels.size(); ++i) {
        payload.motorTorque[i] += wheels[i].torque;
    }
    cmdOutMsg.write(&payload, moduleID, CurrentSimNanos);
}

void EclipseProduct::UpdateState(uint64_t CurrentSimNanos)
{
    EclipseMsgPayload payload{};
    payload.illuminationFactor = 1.0;
    for (auto& reader : eclipseInMsgs) {
        payload.illuminationFactor *= reader().illuminationFactor;
    }
    eclipseOutMsg.write(&payload, moduleID, CurrentSimNanos);
}
