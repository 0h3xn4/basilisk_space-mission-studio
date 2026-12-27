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
// The C++ pages for today's PySide6 window (decision CPP-12): plain C, used by gui/native_pages.py through ctypes.
// Texts are UTF-8 and records are JSON; a text that is given back is valid until the next call.

#ifndef SMS_PAGES_H
#define SMS_PAGES_H

#if defined(_WIN32) && defined(SMS_PAGES_BUILD)
#define SMS_PAGES_API __declspec(dllexport)
#elif defined(_WIN32)
#define SMS_PAGES_API __declspec(dllimport)
#else
#define SMS_PAGES_API __attribute__((visibility("default")))
#endif

#ifdef __cplusplus
extern "C"
{
#endif

    /// The version of this interface; the caller refuses another one.
    SMS_PAGES_API int sms_pages_abi(void);
    /// The Qt version that the library was built with.
    SMS_PAGES_API const char* sms_pages_qt(void);

    /// The user changed the value at `path` of the record that `page` shows; `value` is [value] as JSON.
    typedef void (*sms_pages_edited)(void* page, const char* path, const char* value);
    /// The user asked for something that is not a change of the record ("download"); `of` is [what for] as JSON.
    typedef void (*sms_pages_asked)(void* page, const char* what, const char* of);

    /// The page `name` as a QWidget*, or NULL. `context` has what it offers: {"otherSpacecraft": [...],
    /// "groundStations": [...]}.
    SMS_PAGES_API void* sms_pages_new(const char* name, const char* context, sms_pages_edited edited, sms_pages_asked asked);
    /// Shows the record; sms_pages_edited stays silent. 0: `record` is not JSON, and nothing changed.
    SMS_PAGES_API int sms_pages_load(void* page, const char* record);
    /// Changes one value as the app, not the user; `value` is [value].
    SMS_PAGES_API void sms_pages_set(void* page, const char* path, const char* value);
    /// The same, but a part of the record that is left out (null) stays so: only the field at `path` shows the value.
    SMS_PAGES_API void sms_pages_fill(void* page, const char* path, const char* value);
    /// The record as the page shows it.
    SMS_PAGES_API const char* sms_pages_record(void* page);
    /// The page's fields: {"power.panel_area_m2": the address of its QWidget as text, ...}.
    SMS_PAGES_API const char* sms_pages_fields(void* page);
    /// What the app worked out from the record, by the names that the page knows: {"default gains": {...}, ...}.
    SMS_PAGES_API void sms_pages_tell(void* page, const char* values);
    /// Puts `widget` in the place that the page keeps for the field at `path`; the page takes it.
    SMS_PAGES_API void sms_pages_put(void* page, const char* path, void* widget);
    /// What a table or a list of numbers of a page holds now, as JSON: {"entries": [...]}, or {"problem": "..."} which
    /// names a cell that does not read. A list of numbers has the "names" of its rows and the addresses of their
    /// "fields" too.
    SMS_PAGES_API const char* sms_pages_entries(void* list);
    /// One number for each of the names (a JSON list) in a list of numbers whose names the app gives.
    SMS_PAGES_API void sms_pages_names(void* list, const char* names);
    /// The font (a const QFont*) of the number fields that are made from now on.
    SMS_PAGES_API void sms_pages_number_font(const void* font);
    /// Changes the range of a number field.
    SMS_PAGES_API void sms_pages_range(void* field, double minimum, double maximum);

    /// How a number typed as `number` with `unit` reads in `field_unit` (gui/units.py's convert_typed), as JSON:
    /// {"value": 0.012} or {"problem": "...", "stillTyping": false}.
    SMS_PAGES_API const char* sms_pages_convert(const char* number, const char* unit, const char* field_unit);

#ifdef __cplusplus
}
#endif

#endif
