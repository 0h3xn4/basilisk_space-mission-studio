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
#include "fine_timer.hpp"

#ifdef _WIN32
#include <windows.h>

#include <timeapi.h>
#endif

namespace sms::link {

#ifdef _WIN32
FineTimer::FineTimer() : granted_(timeBeginPeriod(1) == TIMERR_NOERROR) {}
FineTimer::~FineTimer()
{
    if (granted_) {
        timeEndPeriod(1);
    }
}
#else
FineTimer::FineTimer() = default;
FineTimer::~FineTimer() = default;
#endif

}  // namespace sms::link
