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

/// The planet states that the gravity model and the shadow read:
/// `engine/planet_rotation.py` says why (decisions LRI-2 and GF-2).

#pragma once

#include "architecture/_GeneralModuleFiles/sys_model.h"
#include "architecture/messaging/messaging.h"
#include "architecture/msgPayloadDefC/SpicePlanetStateMsgPayload.h"

#include <cstdint>
#include <string>

/// @brief Copies a planet state with its orientation in the axes of its
/// gravity field.
class FieldAxesOrientation : public SysModel {
  public:
    FieldAxesOrientation() = default;

    /// @brief Makes the first copy when the input is written.
    /// @param CurrentSimNanos the time in ns
    void Reset(uint64_t CurrentSimNanos) override;

    /// @brief Makes the copy of a step.
    /// @param CurrentSimNanos the time in ns
    void UpdateState(uint64_t CurrentSimNanos) override;

    /// @brief Sets the turn from the planet's axes of SPICE to those of the field.
    /// @param matrix the rotation, by rows
    void setFrameTurn(const double matrix[3][3]);

    ReadFunctor<SpicePlanetStateMsgPayload> planetInMsg; //!< the planet's state from SPICE
    Message<SpicePlanetStateMsgPayload> planetOutMsg;    //!< its copy

  private:
    double frameTurn_[3][3] = { { 1.0, 0.0, 0.0 }, { 0.0, 1.0, 0.0 }, { 0.0, 0.0, 1.0 } };
};

/// @brief Copies a planet state under another planet name.
class RenamedPlanetState : public SysModel {
  public:
    RenamedPlanetState() = default;

    /// @brief Makes the copy of a step.
    /// @param CurrentSimNanos the time in ns
    void UpdateState(uint64_t CurrentSimNanos) override;

    ReadFunctor<SpicePlanetStateMsgPayload> planetInMsg; //!< the planet's state
    Message<SpicePlanetStateMsgPayload> planetOutMsg;    //!< its copy
    std::string planetName;                              //!< the name in the copy
};
