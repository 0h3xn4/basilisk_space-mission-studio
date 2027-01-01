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
// The sizes of a form, as gui/theme/tokens.py has them (cpp/tests/test_native_pages.py compares the two).

#pragma once

namespace sms {

inline constexpr int kSpaceSmall = 8;       // [px]
inline constexpr int kSpaceMedium = 12;     // [px]
inline constexpr int kNumberWidth = 224;    // [px] a number beside its label, not across the page
inline constexpr int kVectorWidth = 128;    // [px] each number of a row of several (x, y, z)
inline constexpr int kVectorLeastWidth = 72; // [px] what one of them shrinks to on a narrow page
inline constexpr int kChoiceWidth = 320;    // [px]
inline constexpr int kRowHeight = 26;       // [px] of a table: theme/typography.py's ROW_HEIGHT
inline constexpr int kGroupTitle = 33;      // [px] of a group that is off: theme/typography.py's GROUP_TITLE_HEIGHT
inline constexpr int kLabelWidth = 224;     // [px] the most a label takes on one line

} // namespace sms
