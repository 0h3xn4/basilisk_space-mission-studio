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

// The native plots for today's PySide6 window (decision CPP-4): the C++ widget is made here, and shiboken6 wraps
// its address as a QWidget. PySide6 and this library must use the same Qt, built by the same compiler. Call these
// on the GUI thread only.

#pragma once

#include <stdint.h>

#if defined(_WIN32)
#if defined(SMS_PLOTS_BUILD)
#define SMS_PLOTS_C_API __declspec(dllexport)
#else
#define SMS_PLOTS_C_API __declspec(dllimport)
#endif
#else
#define SMS_PLOTS_C_API __attribute__((visibility("default")))
#endif

#ifdef __cplusplus
extern "C"
{
#endif

    /// A new sms::TimePlot in `parent` (a QWidget*), which owns it.
    SMS_PLOTS_C_API void* sms_time_plot_new(void* parent);
    SMS_PLOTS_C_API void sms_time_plot_title(void* plot, const char* title_utf8, const char* units_utf8);
    /// Shows `lines` lines of `samples` each: the times once, then `values` row by row (samples x lines).
    SMS_PLOTS_C_API void sms_time_plot_lines(void* plot,
                                             const char* const* names_utf8,
                                             int64_t lines,
                                             const double* time_s,
                                             const double* values,
                                             int64_t samples);

#ifdef __cplusplus
}
#endif
