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

#include "geodeticAccess.h"

#include <cmath>

GeodeticAccess::~GeodeticAccess()
{
    for (Message<AccessMsgPayload>* message : accessOutMsgs) {
        delete message;
    }
}

void GeodeticAccess::setCount(int count)
{
    while (static_cast<int>(accessOutMsgs.size()) < count) {
        accessInMsgs.emplace_back();
        accessOutMsgs.push_back(new Message<AccessMsgPayload>);
    }
}

void GeodeticAccess::setLatitudes(double geocentric, double geodetic)
{
    const double angle = geocentric - geodetic; // [rad]
    cosine_ = std::cos(angle);
    sine_ = std::sin(angle);
}

void GeodeticAccess::UpdateState(uint64_t CurrentSimNanos)
{
    for (std::size_t i = 0; i < accessOutMsgs.size(); ++i) {
        AccessMsgPayload access = accessInMsgs[i]();
        const double south = cosine_ * access.r_BL_L[0] - sine_ * access.r_BL_L[2];
        const double east = access.r_BL_L[1];
        const double zenith = sine_ * access.r_BL_L[0] + cosine_ * access.r_BL_L[2];
        const double range = std::sqrt(south * south + east * east + zenith * zenith);
        const double elevation = range > 0.0 ? std::asin(zenith / range) : 0.0; // [rad]
        const bool seen = std::isfinite(elevation) && elevation >= minimumElevation;
        access.hasAccess = seen && access.slantRange > 0.0 ? 1 : 0;
        accessOutMsgs[i]->write(&access, moduleID, CurrentSimNanos);
    }
}
