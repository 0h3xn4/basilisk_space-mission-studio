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
// The C interface of sms::SheetStyle, for today's PySide6 window (ctypes, decision CPP-4). Texts are UTF-8. Every
// function is called on the GUI thread only.

#pragma once

#if defined(_WIN32)
#if defined(SMS_STYLE_BUILD)
#define SMS_STYLE_C_API __declspec(dllexport)
#else
#define SMS_STYLE_C_API __declspec(dllimport)
#endif
#else
#define SMS_STYLE_C_API __attribute__((visibility("default")))
#endif

#ifdef __cplusplus
extern "C"
{
#endif

    /// Changes with this interface, so that a program does not call a library made for another one.
    SMS_STYLE_C_API int sms_style_abi(void);
    /// The Qt this library was built with, "6.11.2": the program's must have the same first two numbers.
    SMS_STYLE_C_API const char* sms_style_qt(void);

    /// Called with each combo box (`kind` 'c'), dialog ('d') and tooltip ('t') that the style polishes, a QWidget*.
    typedef void (*sms_style_polished)(int kind, void* widget);

    /// A new style (a QProxyStyle*), which QApplication::setStyle takes.
    SMS_STYLE_C_API void* sms_style_new(sms_style_polished polished);
    /// Draws with `sheet` from now on. Returns what of it could not be read, one line each; valid until the next call.
    SMS_STYLE_C_API const char* sms_style_sheet(void* style, const char* sheet);
    /// `icon` (a QIcon*) in place of Qt's `standard_pixmap`.
    SMS_STYLE_C_API void sms_style_icon(void* style, int standard_pixmap, const void* icon);

#ifdef __cplusplus
}
#endif
