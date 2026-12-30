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
#include "busLoad.h"

void BusLoad::changed(int) {}

void BusLoad::Reset(uint64_t CurrentSimNanos)
{
    UpdateState(CurrentSimNanos);
}

void BusLoad::UpdateState(uint64_t)
{
    if (source_->mode() != mode) {
        mode = source_->mode();
        changed(mode);
    }
}
