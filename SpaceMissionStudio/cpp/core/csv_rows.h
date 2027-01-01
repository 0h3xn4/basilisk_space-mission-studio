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

#pragma once

#include <cstddef>
#include <span>

namespace sms {

/// The most characters that a number has in csvRows, with the comma or the line end after it.
inline constexpr std::size_t CSV_NUMBER = 18;

/// The rows `time,value,value...` of a result series, as `engine.results.TimeSeries.to_csv` writes them: each number
/// with nine significant digits as Python's format ".9g" gives it, lines that end with "\r\n". `values` is row by row.
/// `to` holds CSV_NUMBER characters for each number. Returns the number of characters written.
std::size_t csvRows(std::span<const double> time_s, std::span<const double> values, std::span<char> to);

} // namespace sms
