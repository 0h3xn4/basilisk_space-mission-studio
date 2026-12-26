/*
 * SpaceMissionStudio
 *
 * Licensor: 0h3xn4 (https://github.com/0h3xn4)
 *
 * Licensed under the EUPL
 *
 * SPDX-License-Identifier: EUPL-1.2
 *
 * The European Union Public Licence v. 1.2 is in the files LICENSE
 * (English) and LICENSE.de (German) of the SpaceMissionStudio folder and
 * of every package.
 */

/*
 * A reference star tracker firmware for the bench cases ST-01 to ST-07
 * (slice FIL-32). It passes each case with the default limits on the
 * template trackers. It is a test of the bench, not flight code.
 *
 * - A frame older than max_age_ns sets the stale bit; a status word other
 *   than 0 the tracker bit; a norm off by more than the tolerance the
 *   norm bit. A turn from the last good frame larger than max_jump_deg
 *   sets the jump bit. Any of them clears valid.
 * - q_BN = q_BC * q_case, normalised, with its scalar made 0 or more.
 */
#include <math.h>
#include <string.h>

#include "fil_star_tracker_v1.h"

#define DEG_PER_RAD 57.29578f

static FilStConfig cfg;
static float last[4];
static int have_last;

void fil_st_init(void)
{
}

void fil_st_reset(const FilStConfig *config, const FilStInputs *inputs)
{
    (void)inputs;
    cfg = *config;
    have_last = 0;
}

/* q = b * a: the turn a, then the turn b (scalar first). */
static void compose(const float b[4], const float a[4], float q[4])
{
    q[0] = b[0] * a[0] - b[1] * a[1] - b[2] * a[2] - b[3] * a[3];
    q[1] = b[1] * a[0] + b[0] * a[1] + b[3] * a[2] - b[2] * a[3];
    q[2] = b[2] * a[0] - b[3] * a[1] + b[0] * a[2] + b[1] * a[3];
    q[3] = b[3] * a[0] + b[2] * a[1] - b[1] * a[2] + b[0] * a[3];
}

static float norm4(const float q[4])
{
    return sqrtf(q[0] * q[0] + q[1] * q[1] + q[2] * q[2] + q[3] * q[3]);
}

static float turn_deg(const float a[4], const float b[4])
{
    float dot = fabsf(a[0] * b[0] + a[1] * b[1] + a[2] * b[2] + a[3] * b[3]);
    return 2.0f * acosf(dot < 1.0f ? dot : 1.0f) * DEG_PER_RAD;
}

static uint32_t frame_flags(const FilStInputs *inputs, float n)
{
    uint32_t flags = 0u;
    uint64_t age = inputs->time_ns > inputs->frame_time_ns ? inputs->time_ns - inputs->frame_time_ns : 0u;
    if (age > cfg.max_age_ns) {
        flags |= FIL_ST_STATUS_STALE;
    }
    if (inputs->st_status != 0u) {
        flags |= FIL_ST_STATUS_TRACKER_INVALID;
    }
    if (!(fabsf(n - 1.0f) <= cfg.norm_tolerance)) {
        flags |= FIL_ST_STATUS_NORM_ERROR;
    }
    return flags;
}

void fil_st_step(const FilStInputs *inputs, FilStOutputs *outputs, FilStTelemetry *telemetry)
{
    float q[4];
    float n = norm4(inputs->q_case);
    uint32_t flags = frame_flags(inputs, n);
    uint32_t i;

    memset(outputs, 0, sizeof *outputs);
    memset(telemetry, 0, sizeof *telemetry);
    compose(cfg.q_BC, inputs->q_case, q);
    if (n > 0.0f) {
        for (i = 0u; i < 4u; ++i) {
            q[i] /= n;
        }
    }
    if (q[0] < 0.0f) {
        for (i = 0u; i < 4u; ++i) {
            q[i] = -q[i];
        }
    }
    if (flags == 0u && have_last && turn_deg(q, last) > cfg.max_jump_deg) {
        flags |= FIL_ST_STATUS_JUMP;
    }
    if ((flags & (FIL_ST_STATUS_STALE | FIL_ST_STATUS_TRACKER_INVALID | FIL_ST_STATUS_NORM_ERROR)) == 0u) {
        memcpy(last, q, sizeof last);
        have_last = 1;
    }
    memcpy(outputs->q_BN, q, sizeof q);
    telemetry->debug[0] = n;
    outputs->valid = flags == 0u ? 1u : 0u;
    outputs->status_flags = flags;
}
