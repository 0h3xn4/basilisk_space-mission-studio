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

/// @file fine_timer.hpp
/// Windows wakes a thread that sleeps only each 15.6 ms, so each step of a run at real time started up to 25 ms late.
/// While one of these exists, Windows wakes it to the millisecond. Linux needs nothing.
#pragma once

namespace sms::link {

/// @brief Fine timers for this process, while it exists.
class FineTimer {
  public:
    FineTimer();
    ~FineTimer();
    FineTimer(const FineTimer&) = delete;
    FineTimer& operator=(const FineTimer&) = delete;

  private:
    bool granted_ = false;
};

}  // namespace sms::link
