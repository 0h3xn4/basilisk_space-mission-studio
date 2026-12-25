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
 * A reference magnetometer firmware for the bench cases TAM-01 to TAM-07
 * (slice FIL-32). It passes each case with the default limits on the
 * template magnetometers. It is a test of the bench, not flight code.
 *
 * - Each count times its axis's tesla per count, less the offset, is the
 *   sensor-frame field; dcm_BS turns it into the body frame.
 * - A count at the converter's full scale sets the saturated bit; a
 *   magnitude outside the plausible band the implausible bit; a sample
 *   counter that did not move the stale bit. Any of them clears valid.
 */
#include <math.h>
#include <string.h>

#include "fil_magnetometer_v1.h"

static FilTamConfig cfg;
static uint32_t last_sample;
static int have_sample;

void fil_tam_init(void)
{
}

void fil_tam_reset(const FilTamConfig *config, const FilTamInputs *inputs)
{
    (void)inputs;
    cfg = *config;
    have_sample = 0;
}

static int saturated(const int32_t counts[3])
{
    uint32_t i;
    for (i = 0u; i < 3u; ++i) {
        if (counts[i] >= cfg.range_counts || counts[i] <= -cfg.range_counts) {
            return 1;
        }
    }
    return 0;
}

void fil_tam_step(const FilTamInputs *inputs, FilTamOutputs *outputs, FilTamTelemetry *telemetry)
{
    float s[3];
    float magnitude;
    uint32_t flags = 0u;
    uint32_t i, j;

    memset(outputs, 0, sizeof *outputs);
    memset(telemetry, 0, sizeof *telemetry);
    for (i = 0u; i < 3u; ++i) {
        s[i] = (float)inputs->field_counts[i] * cfg.lsb_T[i] - cfg.offset_T[i];
    }
    for (i = 0u; i < 3u; ++i) {
        for (j = 0u; j < 3u; ++j) {
            outputs->field_B_T[i] += cfg.dcm_BS[3u * i + j] * s[j];
        }
    }
    magnitude = sqrtf(outputs->field_B_T[0] * outputs->field_B_T[0] + outputs->field_B_T[1] * outputs->field_B_T[1] +
                      outputs->field_B_T[2] * outputs->field_B_T[2]);
    if (saturated(inputs->field_counts)) {
        flags |= FIL_TAM_STATUS_SATURATED;
    }
    if (magnitude < cfg.field_min_T || magnitude > cfg.field_max_T) {
        flags |= FIL_TAM_STATUS_IMPLAUSIBLE;
    }
    if (have_sample && inputs->sample_count == last_sample) {
        flags |= FIL_TAM_STATUS_STALE;
    }
    last_sample = inputs->sample_count;
    have_sample = 1;
    telemetry->debug[0] = magnitude;
    outputs->valid = flags == 0u ? 1u : 0u;
    outputs->status_flags = flags;
}
