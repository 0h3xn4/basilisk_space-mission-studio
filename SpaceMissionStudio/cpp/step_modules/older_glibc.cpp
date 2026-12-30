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

// Linux: Basilisk's own conversion of an orbit, from its bsk-sdk, calls hypot.
// The C library has two names for it since version 2.35, for the same
// calculation. With the older name the extension loads on version 2.34 too,
// as the packages promise. The linker sends each call here (--wrap=hypot).

#if defined(__x86_64__)
__asm__(".symver sms_hypot, hypot@GLIBC_2.2.5");
#elif defined(__aarch64__)
__asm__(".symver sms_hypot, hypot@GLIBC_2.17");
#else
#error "Name the oldest version of hypot that the C library of this processor has"
#endif

extern "C" double sms_hypot(double x, double y);
extern "C" __attribute__((visibility("hidden"))) double __wrap_hypot(double x, double y);

extern "C" double __wrap_hypot(double x, double y)
{
    return sms_hypot(x, y);
}
