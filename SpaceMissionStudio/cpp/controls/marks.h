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
// The marks on a widget that the app reads: gui/field_paths.py, gui/feedback.py, gui/page_tree.py.

#pragma once

namespace sms {

inline constexpr const char* kPath = "smsFieldPath";        // the field of the record that the widget shows
inline constexpr const char* kScope = "smsFieldScope";      // true: kPath is of a record that holds fields
inline constexpr const char* kFullLabel = "sms_full_label"; // a label with its unit
inline constexpr const char* kTold = "smsTold"; // edited() tells its changes: gui/page_tree.py need not watch it

} // namespace sms
