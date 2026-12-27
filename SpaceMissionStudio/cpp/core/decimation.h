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

// The samples of a long line that are worth drawing.

#pragma once

#include <cstddef>
#include <cstdint>
#include <span>
#include <vector>

namespace sms {

/// The most points that a plot draws for one line (gui/results_widget.py, _MAX_PLOT_POINTS_PER_LINE).
inline constexpr std::size_t kMaxPlotPoints = 10000;

/// Indices of `values` to draw: all of them when there are at most `max_points`, otherwise the first, the last,
/// and the least and greatest finite value of each of `(max_points - 2) / 2` equal stretches (min-max decimation).
/// Gives the indices that gui/results_widget.py's _display_indices gives.
std::vector<std::int64_t>
displayIndices(std::span<const double> values, std::size_t max_points = kMaxPlotPoints);

} // namespace sms
