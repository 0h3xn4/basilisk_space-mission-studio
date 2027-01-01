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

#include "csv_rows.h"

#include <charconv>
#include <cmath>
#include <stdexcept>

namespace sms {

namespace {

/// `value` with nine significant digits, as Python's ".9g": std::to_chars does not depend on the computer's language.
char*
number(double value, char* to, char* end)
{
    // Python gives a NaN no sign.
    const auto [next, error] =
        std::to_chars(to, end, std::isnan(value) ? std::fabs(value) : value, std::chars_format::general, 9);
    if (error != std::errc{}) {
        throw std::length_error("no room for a number");
    }
    return next;
}

} // namespace

std::size_t
csvRows(std::span<const double> time_s, std::span<const double> values, std::span<char> to)
{
    const std::size_t rows = time_s.size();
    if (rows == 0) {
        return 0;
    }
    const std::size_t columns = values.size() / rows;
    if (columns * rows != values.size() || to.size() < rows * (columns + 1) * CSV_NUMBER) {
        throw std::invalid_argument("the arrays do not fit together");
    }
    char* at = to.data();
    char* const end = at + to.size();
    for (std::size_t row = 0; row < rows; ++row) {
        at = number(time_s[row], at, end);
        for (const double value : values.subspan(row * columns, columns)) {
            *at++ = ',';
            at = number(value, at, end);
        }
        *at++ = '\r';
        *at++ = '\n';
    }
    return static_cast<std::size_t>(at - to.data());
}

} // namespace sms
