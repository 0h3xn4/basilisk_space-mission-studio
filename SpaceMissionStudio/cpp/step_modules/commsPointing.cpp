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
#include "commsPointing.h"

#include "rotations.hpp"

#include <cmath>

using namespace sms::steps;

void CommsPointing::transmit(bool) {}

void CommsPointing::Reset(uint64_t)
{
    if (drivesPower) {
        transmit(false);
        powered_ = false;
    }
}

void CommsPointing::UpdateState(uint64_t CurrentSimNanos)
{
    const double t = static_cast<double>(CurrentSimNanos) * 1.0e-9; // [s]
    activeComms = accessInMsg().hasAccess != 0;
    AttGuidMsgPayload guidance = activeComms ? commsGuidInMsg() : sunGuidInMsg();
    attGuidOutMsg.write(&guidance, moduleID, CurrentSimNanos);
    if (drivesPower && powered_ != activeComms) {
        transmit(activeComms);
        powered_ = activeComms;
    }
    if (thinner_.due(t, logInterval)) {
        times_.push_back(t);
        modes_.push_back(activeComms ? 1.0 : 0.0);
        // The angle of an MRP: sigma = tan(theta / 4) e.
        errors_.push_back(4.0 * std::atan(norm(vector(guidance.sigma_BR))) * (180.0 / 3.14159265358979323846));
    }
}
