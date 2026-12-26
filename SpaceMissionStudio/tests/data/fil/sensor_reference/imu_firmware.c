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
 * A reference IMU firmware for the bench cases IMU-01 to IMU-07 (slice
 * FIL-32). It passes each case with the default limits on the template
 * IMUs. It is a test of the bench, not flight code.
 *
 * - Each count times its step, less the bias, is the platform-frame
 *   value; dcm_BP turns it into the body frame.
 * - A count at a converter's full scale sets the saturated bit; a sample
 *   counter that did not move for stale_steps steps the stale bit; a
 *   status word other than 0 the device fault bit. Any of them clears
 *   valid.
 */
#include <string.h>

#include "fil_imu_v1.h"

static FilImuConfig cfg;
static uint32_t last_sample;
static uint32_t same_samples;
static int have_sample;

void fil_imu_init(void)
{
}

void fil_imu_reset(const FilImuConfig *config, const FilImuInputs *inputs)
{
    (void)inputs;
    cfg = *config;
    have_sample = 0;
    same_samples = 0u;
}

static int at_full_scale(const int32_t counts[3], int32_t top)
{
    uint32_t i;
    for (i = 0u; i < 3u; ++i) {
        if (counts[i] >= top || counts[i] <= -top) {
            return 1;
        }
    }
    return 0;
}

static void to_body(const int32_t counts[3], float lsb, const float bias[3], float out[3])
{
    float p[3];
    uint32_t i, j;
    for (i = 0u; i < 3u; ++i) {
        p[i] = (float)counts[i] * lsb - bias[i];
    }
    for (i = 0u; i < 3u; ++i) {
        out[i] = 0.0f;
        for (j = 0u; j < 3u; ++j) {
            out[i] += cfg.dcm_BP[3u * i + j] * p[j];
        }
    }
}

void fil_imu_step(const FilImuInputs *inputs, FilImuOutputs *outputs, FilImuTelemetry *telemetry)
{
    uint32_t flags = 0u;

    memset(outputs, 0, sizeof *outputs);
    memset(telemetry, 0, sizeof *telemetry);
    to_body(inputs->rate_counts, cfg.rate_lsb_rad_s, cfg.rate_bias_rad_s, outputs->rate_B_rad_s);
    to_body(inputs->accel_counts, cfg.accel_lsb_m_s2, cfg.accel_bias_m_s2, outputs->accel_B_m_s2);
    if (at_full_scale(inputs->rate_counts, cfg.rate_range_counts) ||
        at_full_scale(inputs->accel_counts, cfg.accel_range_counts)) {
        flags |= FIL_IMU_STATUS_SATURATED;
    }
    same_samples = (have_sample && inputs->sample_count == last_sample) ? same_samples + 1u : 0u;
    if (same_samples >= cfg.stale_steps) {
        flags |= FIL_IMU_STATUS_STALE;
    }
    if (inputs->imu_status != 0u) {
        flags |= FIL_IMU_STATUS_DEVICE_FAULT;
    }
    last_sample = inputs->sample_count;
    have_sample = 1;
    telemetry->debug[0] = (float)same_samples;
    outputs->valid = flags == 0u ? 1u : 0u;
    outputs->status_flags = flags;
}
