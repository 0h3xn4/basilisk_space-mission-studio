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
#include "dockingControl.h"

#include <cmath>

using namespace sms::steps;

void DockingControl::setPorts(const double port1[3], const double port2[3], const double joined[3][3])
{
    port1_ = vector(port1);
    port2_ = vector(port2);
    joinedTurn_ = { vector(joined[0]), vector(joined[1]), vector(joined[2]) };
}

void DockingControl::place(uint64_t) {}

void DockingControl::prepare() {}

/// `docking.separation`: whether the ports are close enough to join.
bool DockingControl::together()
{
    const SCStatesMsgPayload one = firstInMsg();
    const SCStatesMsgPayload two = secondInMsg();
    const Matrix dcm1 = mrpToMatrix(vector(one.sigma_BN));
    const Matrix dcm2 = mrpToMatrix(vector(two.sigma_BN));
    const Vector gap = minus(minus(plus(vector(two.r_BN_N), transposedProduct(dcm2, port2_)), vector(one.r_BN_N)),
                             transposedProduct(dcm1, port1_));
    const Matrix error = product(product(dcm2, transposed(dcm1)), transposed(joinedTurn_));
    const double sine = norm({ error[1][2] - error[2][1], error[2][0] - error[0][2], error[0][1] - error[1][0] }) / 2.0;
    const double angle = std::atan2(sine, (error[0][0] + error[1][1] + error[2][2] - 1.0) / 2.0); // [rad]
    return norm(gap) <= captureDistance && angle <= captureAngle;
}

void DockingControl::write(Message<DeviceStatusMsgPayload>& message, bool on, uint64_t now)
{
    DeviceStatusMsgPayload payload{};
    payload.deviceStatus = on ? deviceState::On : deviceState::Off;
    message.write(&payload, moduleID, now);
}

void DockingControl::Reset(uint64_t CurrentSimNanos)
{
    joined_ = startsDocked;
    done_ = false;
    if (startsDocked) {
        place(CurrentSimNanos);
    }
    write(joinedOutMsg, joined_, CurrentSimNanos);
    write(pushOutMsg, false, CurrentSimNanos);
}

void DockingControl::UpdateState(uint64_t CurrentSimNanos)
{
    bool push = false;
    if (!done_ && releaseNs >= 0 && releaseNs <= static_cast<int64_t>(CurrentSimNanos)) {
        push = joined_ && separationSpeed > 0.0;
        joined_ = false;
        done_ = true;
        if (push) {
            prepare();
        }
    } else if (!done_ && !joined_) {
        joined_ = together();
    }
    write(joinedOutMsg, joined_, CurrentSimNanos);
    write(pushOutMsg, push, CurrentSimNanos);
}
