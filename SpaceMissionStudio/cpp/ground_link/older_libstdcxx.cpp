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

// Linux: lets the library load with the libstdc++ of GCC 12, which Debian 12
// has. Since GCC 13, <iostream> only refers to this function: the libstdc++
// it comes with makes std::cout ready itself. An older one does not, so the
// function is here, and with it what <iostream> did until GCC 12.
#include <ios>

extern "C" __attribute__((visibility("hidden"))) void sms_streams_are_ready() __asm__("_ZSt21ios_base_library_initv");
extern "C" void sms_streams_are_ready() {}

static const std::ios_base::Init streams;
