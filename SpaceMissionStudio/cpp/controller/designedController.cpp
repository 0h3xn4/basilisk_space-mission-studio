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

/// One spacecraft's link to a ground tool, for a whole run
#include "designedController.h"

#include <algorithm>
#include <span>
#include <stdexcept>
#include <string>

namespace {

void expect(const std::vector<double>& values, std::size_t size, const char* what)
{
    if (values.size() != size) {
        throw std::invalid_argument(std::string(what) + ": " + std::to_string(size) + " numbers, got "
                                    + std::to_string(values.size()));
    }
}

void copy(const std::vector<double>& values, double (&to)[3], const char* what)
{
    expect(values, 3, what);
    std::copy(values.begin(), values.end(), to);
}

}  // namespace

void DesignedController::setGain(const std::vector<double>& gain)
{
    expect(gain, 27, "gain");
    std::copy(gain.begin(), gain.end(), &table_.gain[0][0]);
}

void DesignedController::setStates(const std::vector<double>& a, const std::vector<double>& b,
                                   const std::vector<double>& c)
{
    const std::size_t count = b.size() / 6;
    if (count > SMS_CONTROLLER_STATES) {
        throw std::invalid_argument("states: at most " + std::to_string(SMS_CONTROLLER_STATES));
    }
    expect(a, count * count, "A");
    expect(b, count * 6, "B");
    expect(c, 3 * count, "C");
    table_.stateCount = static_cast<int>(count);
    for (std::size_t i = 0; i < count; ++i) {
        for (std::size_t j = 0; j < count; ++j) table_.a[i][j] = a[i * count + j];
        for (std::size_t j = 0; j < 6; ++j) table_.b[i][j] = b[i * 6 + j];
        for (std::size_t j = 0; j < 3; ++j) table_.c[j][i] = c[j * count + i];
    }
}

void DesignedController::addFilter(int axes, const std::vector<double>& coefficients)
{
    expect(coefficients, 5, "filter");
    if (table_.filterCount == SMS_CONTROLLER_FILTERS) {
        throw std::invalid_argument("filters: at most " + std::to_string(SMS_CONTROLLER_FILTERS));
    }
    table_.filter[table_.filterCount++] = {axes, coefficients[0], coefficients[1], coefficients[2], coefficients[3],
                                           coefficients[4]};
}

void DesignedController::setLimits(const std::vector<double>& integral, const std::vector<double>& torque)
{
    copy(integral, table_.integralLimit, "integral limit");
    copy(torque, table_.maxTorque, "torque limit");
}

void DesignedController::setDeadband(const std::vector<double>& angle, const std::vector<double>& rate)
{
    copy(angle, table_.deadbandAngle, "deadband angle");
    copy(rate, table_.deadbandRate, "deadband rate");
}

void DesignedController::setFeedforward(bool gyroscopic, bool referenceAcceleration,
                                        const std::vector<double>& knownTorque)
{
    table_.gyroscopic = gyroscopic;
    table_.referenceAcceleration = referenceAcceleration;
    copy(knownTorque, table_.knownTorque, "known torque");
}

void DesignedController::Reset(std::uint64_t)
{
    if (!guidInMsg.isLinked()) bskLogger.bskError("DesignedController.guidInMsg was not linked.");
    if (!vehConfigInMsg.isLinked()) bskLogger.bskError("DesignedController.vehConfigInMsg was not linked.");
    if (rwParamsInMsg.isLinked() != rwSpeedsInMsg.isLinked()) {
        bskLogger.bskError("DesignedController needs both rwParamsInMsg and rwSpeedsInMsg, or none.");
    }
    if (table_.stepS <= 0.0) bskLogger.bskError("DesignedController has no step.");
    const VehicleConfigMsgPayload vehicle = vehConfigInMsg();
    std::copy(std::begin(vehicle.ISCPntB_B), std::end(vehicle.ISCPntB_B), &table_.inertia[0][0]);
    wheels_ = rwParamsInMsg.isLinked() ? rwParamsInMsg() : RWArrayConfigMsgPayload{};
    smsControllerReset(&state_);
}

void DesignedController::UpdateState(std::uint64_t currentSimNanos)
{
    const AttGuidMsgPayload guidance = guidInMsg();
    double momentum[3] = {0.0, 0.0, 0.0};  // [N m s] of the wheels, in the body frame
    if (wheels_.numRW > 0) {
        const RWSpeedMsgPayload speeds = rwSpeedsInMsg();
        for (int i = 0; i < wheels_.numRW; ++i) {
            const std::span<const double, 3> axis(&wheels_.GsMatrix_B[3 * i], 3);
            double rate = speeds.wheelSpeeds[i];  // [rad/s] of the wheel, and of the body about its axis
            for (int k = 0; k < 3; ++k) rate += axis[k] * (guidance.omega_BR_B[k] + guidance.omega_RN_B[k]);
            for (int k = 0; k < 3; ++k) momentum[k] += axis[k] * wheels_.JsList[i] * rate;
        }
    }
    CmdTorqueBodyMsgPayload torque{};
    if (!smsControllerStep(&table_, &state_, guidance.sigma_BR, guidance.omega_BR_B, guidance.omega_RN_B,
                           guidance.domega_RN_B, momentum, torque.torqueRequestBody)) {
        bskLogger.bskError("the designed controller asked for a torque that is not a number at %.3f s: its loop is unstable, "
                           "or a value in its table is too large", static_cast<double>(currentSimNanos) * 1e-9);
    }
    cmdTorqueOutMsg.write(&torque, moduleID, currentSimNanos);
}
