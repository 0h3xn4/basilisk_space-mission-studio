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
/// What the logs and the sums of the modules share.

#pragma once

#include <cstddef>
#include <optional>
#include <vector>

namespace sms::steps {

/// @brief When a module's log is due: `engine/orbit_maintenance.LogThinner`.
class LogThinner {
  public:
    /// @param t the time in s
    /// @param interval between two records in s; 0: every step
    bool due(double t, double interval)
    {
        if (interval <= 0.0 || !last_ || t - *last_ >= interval - 1e-6) {
            last_ = t;
            return true;
        }
        return false;
    }

  private:
    std::optional<double> last_; // [s]
};

/// @brief `numpy.interp(x, xs, ys)`, with rising `xs`.
inline double interpolated(double x, const std::vector<double>& xs, const std::vector<double>& ys)
{
    if (x < xs.front()) {
        return ys.front();
    }
    std::size_t low = 0;
    std::size_t high = xs.size();
    while (high - low > 1) { // xs[low] <= x < xs[high]
        const std::size_t middle = (low + high) / 2;
        (x >= xs[middle] ? low : high) = middle;
    }
    if (low + 1 == xs.size() || xs[low] == x) {
        return ys[low];
    }
    const double slope = (ys[low + 1] - ys[low]) / (xs[low + 1] - xs[low]);
    return slope * (x - xs[low]) + ys[low];
}

} // namespace sms::steps
