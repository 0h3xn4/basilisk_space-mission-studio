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
//
// The native 3D views for today's PySide6 window (decision CPP-9), as sms_plots.h has the plots. Call these on the
// GUI thread only.

#pragma once

#include <stdint.h>

#if defined(_WIN32)
#if defined(SMS_VIEW3D_BUILD)
#define SMS_VIEW3D_C_API __declspec(dllexport)
#else
#define SMS_VIEW3D_C_API __declspec(dllimport)
#endif
#else
#define SMS_VIEW3D_C_API __attribute__((visibility("default")))
#endif

#ifdef __cplusplus
extern "C"
{
#endif

    /// Changes with this interface, so that a program does not call a library made for another one.
    SMS_VIEW3D_C_API int sms_view3d_abi(void);
    /// The Qt this library was built with, "6.11.2": the program's must have the same first two numbers.
    SMS_VIEW3D_C_API const char* sms_view3d_qt(void);

    /// A new sms::MissionView in `parent` (a QWidget*), which owns it. `pictures_utf8`: the folder of the Earth's and
    /// the stars' pictures. `reduced` is called when the view chose reduced quality by itself: 1 because the processor
    /// draws, 0 because frames took too long. `details` is called when a click opened (1) or closed (0) a section of the
    /// values, with the name that "setToggle" has for it.
    SMS_VIEW3D_C_API void* sms_mission_view_new(void* parent, const char* pictures_utf8, void (*reduced)(int software),
                                                void (*details)(const char* name_utf8, int on));
    /// Does `what_utf8` ("load", "append", "setStyle", "setFrame", ...: c_api.cpp has them all) with the list of values
    /// `json_utf8`. 0; 1 when the JSON cannot be read; 2 when there is no such thing to do.
    SMS_VIEW3D_C_API int sms_mission_view_do(void* view, const char* what_utf8, const char* json_utf8);
    /// What is shown, as JSON, handed to `take` in this call: for the tests.
    SMS_VIEW3D_C_API void sms_mission_view_state(void* view, void (*take)(const char* bytes, int64_t size));
    /// Frame `frame` as a PNG picture, handed to `take` in this call; no bytes where nothing can be drawn.
    SMS_VIEW3D_C_API void sms_mission_view_picture(void* view, int frame, void (*take)(const char* bytes, int64_t size));

    /// A new sms::ModelView in `parent` (a QWidget*), which owns it. `done(what, json)`: what the user did
    /// (ModelView::onDone), `json` a list with its value.
    SMS_VIEW3D_C_API void* sms_model_view_new(void* parent, void (*done)(int what, const char* json_utf8));
    /// Shows the figure `json_utf8` (native_model_view.described()), array k of it from values[starts[k]] to before
    /// values[starts[k + 1]]. 0; 1 when it cannot be read.
    SMS_VIEW3D_C_API int sms_model_view_set(void* view,
                                            const char* json_utf8,
                                            const double* values,
                                            const int64_t* starts,
                                            int64_t arrays);
    /// What is shown, as JSON, handed to `take` in this call: for the tests.
    SMS_VIEW3D_C_API void sms_model_view_state(void* view, void (*take)(const char* bytes, int64_t size));
    /// The view with its words as a PNG picture, handed to `take` in this call; no bytes where nothing can be drawn.
    SMS_VIEW3D_C_API void sms_model_view_picture(void* view, void (*take)(const char* bytes, int64_t size));

#ifdef __cplusplus
}
#endif
