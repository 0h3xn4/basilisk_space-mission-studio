/*
 ISC License

 Copyright (c) 2026, Autonomous Vehicle Systems Lab, University of Colorado at Boulder

 Permission to use, copy, modify, and/or distribute this software for any
 purpose with or without fee is hereby granted, provided that the above
 copyright notice and this permission notice appear in all copies.

 THE SOFTWARE IS PROVIDED "AS IS" AND THE AUTHOR DISCLAIMS ALL WARRANTIES
 WITH REGARD TO THIS SOFTWARE INCLUDING ALL IMPLIED WARRANTIES OF
 MERCHANTABILITY AND FITNESS. IN NO EVENT SHALL THE AUTHOR BE LIABLE FOR
 ANY SPECIAL, DIRECT, INDIRECT, OR CONSEQUENTIAL DAMAGES OR ANY DAMAGES
 WHATSOEVER RESULTING FROM LOSS OF USE, DATA OR PROFITS, WHETHER IN AN
 ACTION OF CONTRACT, NEGLIGENCE OR OTHER TORTIOUS ACTION, ARISING OUT OF
 OR IN CONNECTION WITH THE USE OR PERFORMANCE OF THIS SOFTWARE.
*/

/*
 * The process guard of firmware in the loop (slice FIL-07, decision FIL-12):
 * resource limits that the program sets on itself before any user code
 * runs. The simulation names them in the environment variable
 * SMS_FIL_LIMITS, for example "as=1073741824;cpu=120;nofile=64":
 *
 *   as      the address space [B]: an allocation past it fails (RLIMIT_AS)
 *   cpu     the processor time [s]: past it the system ends the program (RLIMIT_CPU)
 *   nofile  the number of open files (RLIMIT_NOFILE)
 *
 * A core dump is always off (RLIMIT_CORE 0). Without the variable nothing
 * changes, so a program that the user runs by hand behaves as before. On
 * Windows the simulation puts the program in a Job Object instead, and
 * this file does nothing.
 *
 * Header only: each host includes it once and calls fsw_guard_apply first.
 */

#ifndef FSW_GUARD_H
#define FSW_GUARD_H

#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define FSW_GUARD_ENV "SMS_FIL_LIMITS"

#ifndef _WIN32
#include <sys/resource.h>

/*
 * Sets one limit, never above the hard limit already in force. The hard
 * limit is the soft one plus `slack`: past the soft processor time the
 * system sends SIGXCPU, which names the cause, and SIGKILL only one second
 * later (with equal limits Linux sends SIGKILL at once).
 */
static int fswGuardSet(int resource, unsigned long long value, unsigned long long slack, const char *name,
                       char *error, size_t errorSize)
{
    struct rlimit limit;
    rlim_t wanted = (rlim_t)value;
    rlim_t hard = (rlim_t)(value + slack);
    if (getrlimit(resource, &limit) != 0) {
        snprintf(error, errorSize, "cannot read the limit %s", name);
        return -1;
    }
    if (limit.rlim_max != RLIM_INFINITY && hard > limit.rlim_max) {
        hard = limit.rlim_max;
    }
    if (wanted > hard) {
        wanted = hard;
    }
    limit.rlim_cur = wanted;
    limit.rlim_max = hard;
    if (setrlimit(resource, &limit) != 0) {
        snprintf(error, errorSize, "cannot set the limit %s to %llu", name, value);
        return -1;
    }
    return 0;
}
#endif

/*!
 * @brief Applies the limits named in SMS_FIL_LIMITS to this process.
 * @param error a buffer for the reason when it fails
 * @param errorSize the buffer's size
 * @return 0 when the limits are in force (or none were asked for), -1 with the reason in error
 */
static int fsw_guard_apply(char *error, size_t errorSize)
{
    const char *text = getenv(FSW_GUARD_ENV);
#ifdef _WIN32
    (void)text;
    (void)error;
    (void)errorSize;
    return 0;
#else
    char item[64];
    if (text == NULL || *text == '\0') {
        return 0;
    }
    if (fswGuardSet(RLIMIT_CORE, 0ULL, 0ULL, "core", error, errorSize) != 0) {
        return -1;
    }
    while (*text != '\0') {
        size_t length = strcspn(text, ";");
        char *end = NULL;
        char *equals;
        unsigned long long value;
        int status = 0;
        if (length == 0 || length >= sizeof item) {
            snprintf(error, errorSize, "%s holds a part that is empty or too long", FSW_GUARD_ENV);
            return -1;
        }
        memcpy(item, text, length);
        item[length] = '\0';
        text += length;
        if (*text == ';') {
            ++text;
        }
        equals = strchr(item, '=');
        if (equals == NULL || equals[1] < '0' || equals[1] > '9') {
            snprintf(error, errorSize, "%s: \"%s\" is not <name>=<number>", FSW_GUARD_ENV, item);
            return -1;
        }
        *equals = '\0';
        value = strtoull(equals + 1, &end, 10);
        if (end == NULL || *end != '\0') {
            snprintf(error, errorSize, "%s: the value of %s is not a whole number", FSW_GUARD_ENV, item);
            return -1;
        }
        if (strcmp(item, "as") == 0) {
            status = fswGuardSet(RLIMIT_AS, value, 0ULL, "as", error, errorSize);
        } else if (strcmp(item, "cpu") == 0) {
            status = fswGuardSet(RLIMIT_CPU, value, 1ULL, "cpu", error, errorSize);
        } else if (strcmp(item, "nofile") == 0) {
            status = fswGuardSet(RLIMIT_NOFILE, value, 0ULL, "nofile", error, errorSize);
        } else {
            snprintf(error, errorSize, "%s: unknown limit \"%s\"", FSW_GUARD_ENV, item);
            status = -1;
        }
        if (status != 0) {
            return -1;
        }
    }
    return 0;
#endif
}

#endif
