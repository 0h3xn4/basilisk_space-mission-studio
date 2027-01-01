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

#include "spacecraftCopies.h"

#include "kepler.hpp"

#include <algorithm>

namespace {

using sms::steps::Vector;

Vector read(const double (&from)[3])
{
    return { from[0], from[1], from[2] };
}

} // namespace

void MidStepState::Reset(uint64_t CurrentSimNanos)
{
    if (scStateInMsg.isWritten()) {
        UpdateState(CurrentSimNanos);
    }
}

void MidStepState::UpdateState(uint64_t CurrentSimNanos)
{
    SCStatesMsgPayload state = scStateInMsg();
    std::fill_n(state.TotalAccumDV_CN_N, 3, 0.0); // the Python module never copied it, and no reader takes it here
    Vector position = read(state.r_BN_N);
    Vector velocity = read(state.v_BN_N);
    sms::steps::keplerShift(position, velocity, mu_m3_s2, CurrentSimNanos > 0 || shift_at_start ? shift_s : 0.0);
    std::copy_n(position.begin(), 3, state.r_BN_N);
    std::copy_n(velocity.begin(), 3, state.v_BN_N);
    scStateOutMsg.write(&state, moduleID, CurrentSimNanos);
}
