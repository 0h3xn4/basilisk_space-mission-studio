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

// The calculations as a library with a C interface (decision CPP-3): today's Python app calls it with ctypes,
// which lets go of the interpreter lock for the whole call. A C interface does not depend on the compiler or the
// Python version. Functions return 0, or -1 for arguments they refuse; they never throw.

#pragma once

#include <stdint.h>

#if defined(_WIN32)
#if defined(SMS_CORE_BUILD)
#define SMS_CORE_API __declspec(dllexport)
#else
#define SMS_CORE_API __declspec(dllimport)
#endif
#else
#define SMS_CORE_API __attribute__((visibility("default")))
#endif

#ifdef __cplusplus
extern "C"
{
#endif

    /// Goes up when a function below changes its meaning or its arguments.
    SMS_CORE_API int sms_core_abi(void);

    /// sms::displayIndices of `count` values into `indices` (room for `count` of them); `*kept` is how many.
    SMS_CORE_API int
    sms_display_indices(const double* values, int64_t count, int64_t max_points, int64_t* indices, int64_t* kept);

#ifdef __cplusplus
}
#endif
