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
 * A reference heater control firmware for the bench cases HTR-01 to
 * HTR-08 (slice FIL-34). It passes each case with the default limits on
 * template 23's two battery heaters. It is a test of the bench, not
 * flight code.
 *
 * - A thermistor reading out of the plausible band, changing faster than
 *   max_rate_degC_s, or the same for stuck_steps steps is broken for good.
 *   Its heater then reads a working thermistor on the same node, or runs
 *   at fail_safe_duty when there is none.
 * - Each heater is a thermostat: on below on_degC, off above off_degC.
 * - A heater whose current stays below current_fault_fraction of what its
 *   duty should draw is broken for good; a working heater on the same
 *   node takes its demand.
 * - When the heaters want more than power_available_W, the last heaters
 *   give up power first.
 */
#include <math.h>
#include <string.h>

#include "fil_heater_v1.h"

static FilHtrConfig cfg;
static float last_reading[FIL_HTR_HEATERS_MAX];
static uint32_t same_steps[FIL_HTR_HEATERS_MAX];
static int sensor_bad[FIL_HTR_HEATERS_MAX];
static int heater_bad[FIL_HTR_HEATERS_MAX];
static int thermostat_on[FIL_HTR_HEATERS_MAX];
static float last_duty[FIL_HTR_HEATERS_MAX];

static uint32_t count(void)
{
    return cfg.num_heaters < FIL_HTR_HEATERS_MAX ? cfg.num_heaters : FIL_HTR_HEATERS_MAX;
}

void fil_htr_init(void)
{
}

void fil_htr_reset(const FilHtrConfig *config, const FilHtrInputs *inputs)
{
    uint32_t i;

    cfg = *config;
    for (i = 0u; i < FIL_HTR_HEATERS_MAX; ++i) {
        last_reading[i] = inputs->temperature_degC[i];
        same_steps[i] = 0u;
        sensor_bad[i] = 0;
        heater_bad[i] = 0;
        thermostat_on[i] = 0;
        last_duty[i] = 0.0f;
    }
}

static void check_sensors(const FilHtrInputs *inputs)
{
    const float dt = (float)cfg.rate_ns * 1e-9f;
    uint32_t i;

    for (i = 0u; i < count(); ++i) {
        const float r = inputs->temperature_degC[i];
        int bad = !isfinite(r) || r < cfg.plausible_min_degC || r > cfg.plausible_max_degC
                  || fabsf(r - last_reading[i]) > cfg.max_rate_degC_s * dt;
        same_steps[i] = (!(r < last_reading[i]) && !(r > last_reading[i])) ? same_steps[i] + 1u : 0u;
        if (cfg.stuck_steps > 0u && same_steps[i] >= cfg.stuck_steps) {
            bad = 1;
        }
        if (bad) {
            sensor_bad[i] = 1;
        }
        last_reading[i] = r;
    }
}

/* The reading of heater i: its own thermistor or a working one on its node; 0 when there is none. */
static int reading(const FilHtrInputs *inputs, uint32_t i, float *value)
{
    uint32_t j;

    if (!sensor_bad[i]) {
        *value = inputs->temperature_degC[i];
        return 1;
    }
    for (j = 0u; j < count(); ++j) {
        if (!sensor_bad[j] && cfg.node_index[j] == cfg.node_index[i]) {
            *value = inputs->temperature_degC[j];
            return 1;
        }
    }
    return 0;
}

static void check_heaters(const FilHtrInputs *inputs)
{
    uint32_t i;

    for (i = 0u; i < count(); ++i) {
        const float expected = last_duty[i] * cfg.power_W[i] / inputs->bus_voltage_V;
        if (last_duty[i] >= 0.5f && inputs->heater_current_A[i] < cfg.current_fault_fraction * expected) {
            heater_bad[i] = 1;
        }
    }
}

static void hand_over(float *duty)
{
    uint32_t i, j;

    for (i = 0u; i < count(); ++i) {
        if (!heater_bad[i] || duty[i] <= 0.0f) {
            continue;
        }
        for (j = 0u; j < count(); ++j) {
            if (j != i && !heater_bad[j] && cfg.node_index[j] == cfg.node_index[i]) {
                duty[j] = duty[j] > duty[i] ? duty[j] : duty[i];
                break;
            }
        }
        duty[i] = 0.0f;
    }
}

static int limit_power(float *duty, float available_W)
{
    float total = 0.0f;
    uint32_t i;

    for (i = 0u; i < count(); ++i) {
        total += duty[i] * cfg.power_W[i];
    }
    if (total <= available_W) {
        return 0;
    }
    for (i = count(); i-- > 0u && total > available_W;) {
        const float cut = (total - available_W) / cfg.power_W[i];
        const float kept = duty[i] - cut > 0.0f ? duty[i] - cut : 0.0f;
        total -= (duty[i] - kept) * cfg.power_W[i];
        duty[i] = kept;
    }
    return 1;
}

static uint32_t thermostats(const FilHtrInputs *inputs, float *duty)
{
    uint32_t flags = 0u;
    uint32_t i;

    for (i = 0u; i < count(); ++i) {
        float t;
        if (!reading(inputs, i, &t)) {
            duty[i] = cfg.fail_safe_duty;
            continue;
        }
        if (t < cfg.on_degC[i]) {
            thermostat_on[i] = 1;
        } else if (t > cfg.off_degC[i]) {
            thermostat_on[i] = 0;
        }
        duty[i] = thermostat_on[i] ? 1.0f : 0.0f;
        if (t < cfg.limit_low_degC[i]) {
            flags |= FIL_HTR_STATUS_UNDER_TEMPERATURE;
        }
        if (t > cfg.limit_high_degC[i]) {
            flags |= FIL_HTR_STATUS_OVER_TEMPERATURE;
        }
    }
    return flags;
}

void fil_htr_step(const FilHtrInputs *inputs, FilHtrOutputs *outputs, FilHtrTelemetry *telemetry)
{
    float duty[FIL_HTR_HEATERS_MAX] = {0.0f};
    uint32_t flags;
    uint32_t i;

    memset(outputs, 0, sizeof *outputs);
    memset(telemetry, 0, sizeof *telemetry);
    check_sensors(inputs);
    check_heaters(inputs);
    flags = thermostats(inputs, duty);
    hand_over(duty);
    if (limit_power(duty, inputs->power_available_W)) {
        flags |= FIL_HTR_STATUS_POWER_LIMIT;
    }
    for (i = 0u; i < count(); ++i) {
        if (duty[i] < cfg.duty_min) {
            duty[i] = 0.0f;
        }
        if (sensor_bad[i]) {
            flags |= FIL_HTR_STATUS_SENSOR_FAULT;
        }
        if (heater_bad[i]) {
            flags |= FIL_HTR_STATUS_HEATER_FAULT;
        }
        outputs->duty[i] = duty[i];
        last_duty[i] = duty[i];
        telemetry->debug[i] = (float)(sensor_bad[i] + 2 * heater_bad[i]);
    }
    outputs->status_flags = flags;
}
