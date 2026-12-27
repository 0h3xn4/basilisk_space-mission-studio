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

#include "sms_core.h"

#include "decimation.h"

#include <algorithm>
#include <exception>

int
sms_core_abi(void)
{
    return 1;
}

int
sms_display_indices(const double* values, int64_t count, int64_t max_points, int64_t* indices, int64_t* kept)
{
    if (count < 0 || max_points < 1 || kept == nullptr || (count > 0 && (values == nullptr || indices == nullptr))) {
        return -1;
    }
    try {
        const auto keep =
            sms::displayIndices({values, static_cast<std::size_t>(count)}, static_cast<std::size_t>(max_points));
        std::copy(keep.begin(), keep.end(), indices);
        *kept = static_cast<int64_t>(keep.size());
        return 0;
    } catch (const std::exception&) { // no memory
        return -1;
    }
}
