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

/// The copies of a spacecraft's state that the environment models read:
/// `engine/mid_step.py` (decision LRI-2) and `engine/geodetic_atmosphere.py`
/// say why.

#pragma once

#include "architecture/_GeneralModuleFiles/sys_model.h"
#include "architecture/messaging/messaging.h"
#include "architecture/msgPayloadDefC/SCStatesMsgPayload.h"
#include "architecture/msgPayloadDefC/SpicePlanetStateMsgPayload.h"

#include <cstdint>

/// @brief Copies a spacecraft state, moved half a step forward on its Kepler orbit.
class MidStepState : public SysModel {
  public:
    MidStepState() = default;

    /// @brief Makes the first copy when the input is written.
    /// @param CurrentSimNanos the time in ns
    void Reset(uint64_t CurrentSimNanos) override;

    /// @brief Makes the copy of a step.
    /// @param CurrentSimNanos the time in ns
    void UpdateState(uint64_t CurrentSimNanos) override;

    ReadFunctor<SCStatesMsgPayload> scStateInMsg; //!< the spacecraft's state
    Message<SCStatesMsgPayload> scStateOutMsg;    //!< its copy
    double shift_s = 0.0;         //!< [s] from the start of the step to its middle
    double mu_m3_s2 = 0.0;        //!< [m^3/s^2] of the central body
    bool shift_at_start = false;  //!< move the state of t = 0 too (decision TRATE-2)
};

/// @brief Writes the position at which a spherical atmosphere model finds the
/// spacecraft's WGS-84 altitude and latitude.
class GeodeticProxy : public SysModel {
  public:
    GeodeticProxy() = default;

    /// @brief Makes the first copy when the inputs are written.
    /// @param CurrentSimNanos the time in ns
    void Reset(uint64_t CurrentSimNanos) override;

    /// @brief Makes the copy of a step.
    /// @param CurrentSimNanos the time in ns
    void UpdateState(uint64_t CurrentSimNanos) override;

    ReadFunctor<SCStatesMsgPayload> scStateInMsg;        //!< the spacecraft's state
    ReadFunctor<SpicePlanetStateMsgPayload> planetInMsg; //!< the planet's state
    Message<SCStatesMsgPayload> scStateOutMsg;           //!< position, velocity and attitude for the model
    double sphere_radius_m = 0.0; //!< [m] of the model's sphere
};
