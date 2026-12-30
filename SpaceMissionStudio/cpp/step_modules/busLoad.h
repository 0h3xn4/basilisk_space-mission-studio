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
/// The bus's power that follows the attitude mode of a run that changes it.

#pragma once

#include "architecture/_GeneralModuleFiles/sys_model.h"

#include <cstdint>

/// @brief A module that chooses the attitude mode.
class ModeSource {
  public:
    virtual ~ModeSource() = default;
#ifndef SWIG
    virtual int mode() const = 0; // its number
#endif
};

/// @brief Tells the bus's power when the attitude mode changes: a call to Python (a SWIG director).
class BusLoad : public SysModel {
  public:
    BusLoad() = default;
    ~BusLoad() override = default;

    /// @brief The module that chooses the mode.
    /// @param source it must live longer than this module
    void setSource(ModeSource* source) { source_ = source; }

    /// @brief Sets the power, called when the mode changes.
    /// @param mode its number
    virtual void changed(int mode);

    /// @brief The mode at the start.
    /// @param CurrentSimNanos the time in ns
    void Reset(uint64_t CurrentSimNanos) override;

    /// @brief The mode of a step.
    /// @param CurrentSimNanos the time in ns
    void UpdateState(uint64_t CurrentSimNanos) override;

    int mode = -1; //!< the one that the power is for

#ifndef SWIG
  private:
    ModeSource* source_ = nullptr;
#endif
};
