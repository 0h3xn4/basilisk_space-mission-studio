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

#include "decimation.h"

#include <algorithm>
#include <cmath>
#include <numeric>

namespace sms {

std::vector<std::int64_t>
displayIndices(std::span<const double> values, std::size_t max_points)
{
    const auto count = static_cast<std::int64_t>(values.size());
    std::vector<std::int64_t> keep;
    if (values.size() <= max_points) {
        keep.resize(values.size());
        std::iota(keep.begin(), keep.end(), std::int64_t{0});
        return keep;
    }
    const auto buckets = std::max<std::int64_t>(1, (static_cast<std::int64_t>(max_points) - 2) / 2);
    // The edges as numpy.linspace(0, n, buckets + 1).astype(int) makes them: a multiple of the step, cut off.
    const double step = static_cast<double>(count) / static_cast<double>(buckets);
    const auto edge = [&](std::int64_t k) {
        return k == buckets ? count : static_cast<std::int64_t>(static_cast<double>(k) * step);
    };
    keep.reserve(static_cast<std::size_t>(2 * buckets + 2));
    keep.push_back(0);
    for (std::int64_t k = 0; k < buckets; ++k) {
        const std::int64_t start = edge(k);
        const std::int64_t end = edge(k + 1);
        std::int64_t lowest = start;
        std::int64_t highest = start;
        bool found = false;
        for (std::int64_t i = start; i < end; ++i) {
            const double value = values[static_cast<std::size_t>(i)];
            if (!std::isfinite(value)) {
                continue;
            }
            if (!found) {
                lowest = highest = i;
                found = true;
                continue;
            }
            // Of equal samples the first counts.
            if (value < values[static_cast<std::size_t>(lowest)]) {
                lowest = i;
            }
            if (value > values[static_cast<std::size_t>(highest)]) {
                highest = i;
            }
        }
        keep.push_back(std::min(lowest, highest));
        keep.push_back(std::max(lowest, highest));
    }
    keep.push_back(count - 1);
    keep.erase(std::unique(keep.begin(), keep.end()), keep.end());
    return keep;
}

} // namespace sms
