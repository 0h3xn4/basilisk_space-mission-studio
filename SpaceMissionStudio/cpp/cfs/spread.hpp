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

/// How long something took, over a whole run: how many times, the largest, and
/// any quantile to 3 %. It has the same size after a second and after a month.
#pragma once

#include <algorithm>
#include <array>
#include <cmath>
#include <cstddef>
#include <cstdint>

namespace sms::cfs {

class Spread {
  public:
    void add(std::int64_t ns)
    {
        const std::int64_t value = std::max<std::int64_t>(ns, 0);
        largest_ = std::max(largest_, value);
        ++count_;
        // Bin 0 is up to 1 us; each next one is 1.03 times wider.
        const double at = value <= 1000 ? 0.0 : std::log(static_cast<double>(value) / 1000.0) / std::log(kStep);
        ++bins_[std::min(static_cast<std::size_t>(std::ceil(at)), kBins - 1)];
    }

    std::uint64_t count() const { return count_; }
    double largest_ms() const { return static_cast<double>(largest_) / 1e6; }

    /// [ms] `share` (0 to 1) of all are not longer than this.
    double quantile_ms(double share) const
    {
        std::uint64_t seen = 0;
        for (std::size_t i = 0; i < kBins; ++i) {
            seen += bins_[i];
            if (count_ > 0 && static_cast<double>(seen) >= share * static_cast<double>(count_)) {
                return std::min(std::pow(kStep, static_cast<double>(i)) / 1000.0, largest_ms());
            }
        }
        return largest_ms();
    }

  private:
    static constexpr double kStep = 1.03;
    static constexpr std::size_t kBins = 700;  // up to 1000 s
    std::array<std::uint64_t, kBins> bins_{};
    std::uint64_t count_ = 0;
    std::int64_t largest_ = 0;
};

}  // namespace sms::cfs
