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

#include "planetOrientation.h"

#include "products.hpp"

#include <algorithm>
#include <cstring>

namespace {

using sms::steps::Matrix;
using sms::steps::product;

Matrix read(const double (&from)[3][3])
{
    Matrix out;
    for (int i = 0; i < 3; ++i) {
        std::copy_n(from[i], 3, out[i].begin());
    }
    return out;
}

} // namespace

void FieldAxesOrientation::setFrameTurn(const double matrix[3][3])
{
    std::copy_n(&matrix[0][0], 9, &frameTurn_[0][0]);
}

void FieldAxesOrientation::Reset(uint64_t CurrentSimNanos)
{
    if (planetInMsg.isWritten()) {
        UpdateState(CurrentSimNanos);
    }
}

void FieldAxesOrientation::UpdateState(uint64_t CurrentSimNanos)
{
    SpicePlanetStateMsgPayload state = planetInMsg();
    const Matrix turn = read(frameTurn_);
    const Matrix orientation = product(turn, read(state.J20002Pfix));
    const Matrix rate = product(turn, read(state.J20002Pfix_dot));
    for (int i = 0; i < 3; ++i) {
        std::copy_n(orientation[i].begin(), 3, state.J20002Pfix[i]);
        std::copy_n(rate[i].begin(), 3, state.J20002Pfix_dot[i]);
    }
    planetOutMsg.write(&state, moduleID, CurrentSimNanos);
}

void RenamedPlanetState::UpdateState(uint64_t CurrentSimNanos)
{
    SpicePlanetStateMsgPayload state = planetInMsg();
    std::memset(state.PlanetName, 0, sizeof state.PlanetName);
    planetName.copy(state.PlanetName, sizeof state.PlanetName - 1);
    planetOutMsg.write(&state, moduleID, CurrentSimNanos);
}
