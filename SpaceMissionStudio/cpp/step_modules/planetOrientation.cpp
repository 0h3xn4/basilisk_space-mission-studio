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
#include <cmath>
#include <cstring>

namespace {

using sms::steps::Matrix;
using sms::steps::product;
using sms::steps::transposed;
using sms::steps::Vector;

Matrix read(const double (&from)[3][3])
{
    Matrix out;
    for (int i = 0; i < 3; ++i) {
        std::copy_n(from[i], 3, out[i].begin());
    }
    return out;
}

/// `planet_rotation._nearest_rotation`: one Newton step of the polar decomposition.
Matrix nearestRotation(const Matrix& m)
{
    Matrix half = m;
    for (Vector& row : half) {
        for (double& value : row) {
            value *= 0.5;
        }
    }
    Matrix out = product(product(half, transposed(m)), m);
    for (int i = 0; i < 3; ++i) {
        for (int j = 0; j < 3; ++j) {
            out[i][j] = 1.5 * m[i][j] - out[i][j];
        }
    }
    return out;
}

/// `planet_rotation.rotated`: the orientation turned by its rate for `shift` seconds.
Matrix rotated(const Matrix& m, const Matrix& rate, double shift)
{
    Matrix against = rate;
    for (Vector& row : against) {
        for (double& value : row) {
            value = -value;
        }
    }
    const Matrix skew = product(against, transposed(m));
    const Vector omega = { 0.5 * (skew[2][1] - skew[1][2]),
                           0.5 * (skew[0][2] - skew[2][0]),
                           0.5 * (skew[1][0] - skew[0][1]) };
    const double speed = sms::steps::norm(omega); // [rad/s]
    if (speed == 0.0) {
        return m;
    }
    const Vector axis = { omega[0] / speed, omega[1] / speed, omega[2] / speed };
    const double angle = -speed * shift; // [rad]
    const Matrix cross = { { { 0.0, -axis[2], axis[1] }, { axis[2], 0.0, -axis[0] }, { -axis[1], axis[0], 0.0 } } };
    const Matrix twice = product(cross, cross);
    const double sine = std::sin(angle);
    const double versine = 1.0 - std::cos(angle);
    Matrix turn;
    for (int i = 0; i < 3; ++i) {
        for (int j = 0; j < 3; ++j) {
            turn[i][j] = ((i == j ? 1.0 : 0.0) + sine * cross[i][j]) + versine * twice[i][j];
        }
    }
    return product(turn, m);
}

} // namespace

void MidStepPlanetOrientation::setFrameTurn(const double matrix[3][3])
{
    std::copy_n(&matrix[0][0], 9, &frameTurn_[0][0]);
    turned_ = true;
}

void MidStepPlanetOrientation::Reset(uint64_t CurrentSimNanos)
{
    if (planetInMsg.isWritten()) {
        UpdateState(CurrentSimNanos);
    }
}

void MidStepPlanetOrientation::UpdateState(uint64_t CurrentSimNanos)
{
    SpicePlanetStateMsgPayload state = planetInMsg();
    Matrix orientation = read(state.J20002Pfix);
    const Matrix rate = read(state.J20002Pfix_dot);
    const double* first = &state.J20002Pfix_dot[0][0];
    if (std::any_of(first, first + 9, [](double value) { return value != 0.0; })) {
        if (exact) {
            orientation = rotated(orientation, rate, shift_s);
        } else {
            for (int i = 0; i < 3; ++i) {
                for (int j = 0; j < 3; ++j) {
                    orientation[i][j] += rate[i][j] * shift_s;
                }
            }
            orientation = nearestRotation(orientation);
        }
    }
    if (turned_) {
        orientation = product(read(frameTurn_), orientation);
    }
    for (int i = 0; i < 3; ++i) {
        std::copy_n(orientation[i].begin(), 3, state.J20002Pfix[i]);
        std::fill_n(state.J20002Pfix_dot[i], 3, 0.0);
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
