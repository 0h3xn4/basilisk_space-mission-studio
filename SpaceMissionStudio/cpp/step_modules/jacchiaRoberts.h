//
//  SpaceMissionStudio: the Jacchia-Roberts atmosphere, ported from GMAT
//
//  SPDX-License-Identifier: Apache-2.0
//
//  This file is a translation of GMAT's
//  src/base/solarsys/JacchiaRobertsAtmosphere.cpp (GMAT R2026a, the
//  0h3xn4/GMAT_forked repository at cecc225), by way of
//  spacemissionstudio/engine/jacchia_roberts.py:
//
//      GMAT: General Mission Analysis Tool.
//      Copyright (c) 2002-2026 United States Government as represented by the
//      Administrator of the National Aeronautics and Space Administration.
//      All Rights Reserved.
//      Licensed under the Apache License, Version 2.0. Developed jointly by
//      NASA/GSFC and Thinking Systems, Inc. under contract number NNG04CC06P.
//      Author: Waka A. Waktola.
//
//  Changed by the SpaceMissionStudio contributors (2026-12-30): a module of
//  Basilisk; the space weather comes from SpaceMissionStudio's own file; the
//  changes that jacchia_roberts.py lists. The licence text is
//  spacemissionstudio/engine/GMAT_LICENSE.txt.
//
/// The Jacchia-Roberts atmosphere: `engine/jacchia_roberts.py` says how it works.

#pragma once

#include "numbers.hpp"
#include "rotations.hpp"

#include "architecture/_GeneralModuleFiles/sys_model.h"
#include "architecture/messaging/messaging.h"
#include "architecture/msgPayloadDefC/AtmoPropsMsgPayload.h"
#include "architecture/msgPayloadDefC/SCStatesMsgPayload.h"
#include "architecture/msgPayloadDefC/SpicePlanetStateMsgPayload.h"

#include <cstdint>
#include <map>
#include <vector>

/// @brief The air at each spacecraft, with the inputs of Basilisk's atmosphere models and the Sun.
class JacchiaRoberts : public SysModel {
  public:
    JacchiaRoberts() = default;
    ~JacchiaRoberts() override;

    /// @brief The start of the run, in microseconds since the midnight that begins the year 1.
    void setStart(int64_t microseconds) { start_ = microseconds; }
    /// @brief The space weather of a day.
    /// @param day counted from 1 January of the year 1, which is 0
    /// @param ap eight values, one for each 3 hours
    /// @param f107 [sfu] of the day
    /// @param mean [sfu] over 81 days about it
    void addDay(int64_t day, const std::vector<double>& ap, double f107, double mean);
    /// @brief Makes the messages for one more spacecraft.
    void addSpacecraft();

    /// @brief The air at the start, if the spacecraft have a state.
    /// @param CurrentSimNanos the time in ns
    void Reset(uint64_t CurrentSimNanos) override;

    /// @brief The air of a step.
    /// @param CurrentSimNanos the time in ns
    void UpdateState(uint64_t CurrentSimNanos) override;

    std::vector<ReadFunctor<SCStatesMsgPayload>> scStateInMsgs;  //!< each spacecraft
    std::vector<Message<AtmoPropsMsgPayload>*> envOutMsgs;       //!< the air there
    ReadFunctor<SpicePlanetStateMsgPayload> planetPosInMsg;      //!< the Earth, if linked
    ReadFunctor<SpicePlanetStateMsgPayload> sunPosInMsg;         //!< the Sun, if linked
    double planetRadius = 0.0;                                   //!< [m] of the sphere under the spacecraft's altitudes
    double envMinReach = -1.0;                                   //!< [m] as Basilisk's models have it: no limit
    double envMaxReach = -1.0;                                   //!< [m] the same
    double gravity = 0.0;                                        //!< [m/s^2] the standard one

#ifndef SWIG
  private:
    struct Day {
        std::vector<double> ap;
        double f107, mean;
    };
    struct Weather {
        double f107, mean, kp;
    };

    const Day& day(int64_t microseconds) const;
    Weather weather(int64_t microseconds) const;

    int64_t start_ = 0;
    std::map<int64_t, Day> days_;
#endif
};
