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

/// A wait in a step, without Python's lock.
#pragma once

#include <Python.h>  // before each other header: its own rule

#include <functional>

namespace sms::link {

/// A step can run with Python's lock, because Basilisk was called from Python. While it waits for another program, the
/// other threads of Python go on: the window stays quick.
inline void without_python(const std::function<void()>& wait)
{
    if (PyGILState_Check() == 0) {
        wait();
        return;
    }
    PyThreadState* const state = PyEval_SaveThread();
    wait();
    PyEval_RestoreThread(state);
}

}  // namespace sms::link
