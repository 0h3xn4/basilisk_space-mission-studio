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

    /// Changes with this interface, so that a program does not call a library made for another one.
    SMS_PLOTS_C_API int sms_plots_abi(void);
    /// The Qt this library was built with, "6.11.2": the program's must have the same first two numbers.
    SMS_PLOTS_C_API const char* sms_plots_qt(void);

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

    /// What the user did on figure `index`: `what` is 'h' (the pointer is at `x`; NaN: it left the plot), 'c' (a click
    /// at `x`), 's' (a click beside the lines) or 'l' (asked how the series was made). Called in the window's thread.
    typedef void (*sms_figures_event)(int what, int index, double x);

    /// A new sms::FigureGrid in `parent` (a QWidget*), which owns it.
    SMS_PLOTS_C_API void* sms_figures_new(void* parent, sms_figures_event event);
    /// The cells: `count` figures in `columns` columns, the selected one, and the colours (CSS).
    SMS_PLOTS_C_API void sms_figures_cells(void* grid, int count, int columns, int selected, const char* surface,
                                           const char* border, const char* accent, int lineage);
    /// Figure `index` from Plotly's JSON, whose arrays are `{"array": k}`: `starts[k]` to `starts[k + 1]` of `values`.
    /// 0, or 1 when the JSON cannot be read.
    SMS_PLOTS_C_API int sms_figures_set(void* grid, int index, const char* json_utf8, int linked,
                                        const double* values, const int64_t* starts, int64_t arrays);
    SMS_PLOTS_C_API void sms_figures_select(void* grid, int index);
    /// The time cursor of each figure; NaN: none.
    SMS_PLOTS_C_API void sms_figures_cursor(void* grid, const double* x, int count);
    /// The bytes of a picture of figure `index` ('p' PNG or 's' SVG) handed to `take`, in this call.
    SMS_PLOTS_C_API void sms_figures_picture(void* grid, int index, int format, int width, int height,
                                             const char* footer_utf8, void (*take)(const char* bytes, int64_t size));

#ifdef __cplusplus
}
#endif
