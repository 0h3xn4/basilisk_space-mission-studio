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

/// A ground station's access from the geodetic elevation:
/// `engine/geodetic_access.py` says why (audit 2026-12 SIM-08).

#pragma once

#include "architecture/_GeneralModuleFiles/sys_model.h"
#include "architecture/messaging/messaging.h"
#include "architecture/msgPayloadDefC/AccessMsgPayload.h"

#include <cstdint>
#include <vector>

/// @brief One station's access to every spacecraft.
class GeodeticAccess : public SysModel {
  public:
    GeodeticAccess() = default;
    ~GeodeticAccess() override;

    /// @brief Makes an input and an output message for each spacecraft.
    /// @param count how many spacecraft
    void setCount(int count);

    /// @brief Turns the station's frame from its geocentric to its geodetic zenith.
    /// @param geocentric the station's geocentric latitude in rad
    /// @param geodetic its geodetic latitude in rad
    void setLatitudes(double geocentric, double geodetic);

    /// @brief Writes the access of a step.
    /// @param CurrentSimNanos the time in ns
    void UpdateState(uint64_t CurrentSimNanos) override;

    std::vector<ReadFunctor<AccessMsgPayload>> accessInMsgs; //!< Basilisk's access messages
    std::vector<Message<AccessMsgPayload>*> accessOutMsgs;   //!< the same with the geodetic access
    double minimumElevation = 0.0; //!< [rad] above the geodetic horizon

  private:
    double cosine_ = 1.0, sine_ = 0.0;
};
