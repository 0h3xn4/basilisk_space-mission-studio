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
 * A reference power control firmware for the bench cases PWR-01 to
 * PWR-08 (slice FIL-33). It passes each case with the default limits on
 * the template power sections. It is a test of the bench, not flight
 * code.
 *
 * - A cell reading outside 1 V to 5 V is a sensor fault: it is flagged
 *   and left out of the highest and lowest cell.
 * - The charge set point is an integral controller on the highest cell:
 *   constant current up to charge_current_max_A, then constant voltage
 *   at cell_v_max_V. Out of the temperature band it is 0.
 * - It connects the fewest sections that give the loads and the set
 *   point, from each connected section's measured current.
 */
#include <math.h>
#include <string.h>

#include "fil_power_v1.h"

#define CV_GAIN_A_PER_V_S 100.0f   /* [A/(V*s)] */
#define OVERVOLTAGE_MARGIN_V 0.05f /* [V] */
#define CELL_LOW_V 1.0f            /* [V] a lower reading is a sensor fault */
#define CELL_HIGH_V 5.0f           /* [V] a higher reading is a sensor fault */

static FilPcuConfig cfg;
static float set_A;
static float dt_s;

void fil_pcu_init(void)
{
}

void fil_pcu_reset(const FilPcuConfig *config, const FilPcuInputs *inputs)
{
    (void)inputs;
    cfg = *config;
    set_A = 0.0f;
    dt_s = (float)cfg.rate_ns * 1e-9f;
}

/* The highest and lowest plausible cell; 1 when a reading is implausible. */
static int cell_range(const FilPcuInputs *inputs, float *high, float *low)
{
    int fault = 0;
    uint32_t i;
    *high = 0.0f;
    *low = 1e9f;
    for (i = 0u; i < cfg.num_cells && i < FIL_PCU_CELLS_MAX; ++i) {
        float v = inputs->cell_voltage_V[i];
        if (!(v >= CELL_LOW_V && v <= CELL_HIGH_V)) {
            fault = 1;
            continue;
        }
        *high = v > *high ? v : *high;
        *low = v < *low ? v : *low;
    }
    return fault;
}

static uint32_t count_on(uint32_t word)
{
    uint32_t n = 0u, i;
    for (i = 0u; i < cfg.num_sections; ++i) {
        n += (word >> i) & 1u;
    }
    return n;
}

static uint32_t sections_for(const FilPcuInputs *inputs, float wanted_A)
{
    uint32_t on = count_on(inputs->sections_on);
    float per = cfg.section_current_A;
    uint32_t n;
    if (on > 0u && inputs->array_current_A / (float)on > 0.1f * cfg.section_current_A) {
        per = inputs->array_current_A / (float)on; /* else the shadow or none on: the full-Sun current */
    }
    n = (uint32_t)ceilf(wanted_A / per);
    n = n < 1u ? 1u : n > cfg.num_sections ? cfg.num_sections : n;
    return (1u << n) - 1u;
}

void fil_pcu_step(const FilPcuInputs *inputs, FilPcuOutputs *outputs, FilPcuTelemetry *telemetry)
{
    float high, low, shunt_W;
    uint32_t flags = 0u;
    int temp_ok = inputs->battery_temp_degC >= cfg.charge_temp_min_degC &&
                  inputs->battery_temp_degC <= cfg.charge_temp_max_degC;

    memset(outputs, 0, sizeof *outputs);
    memset(telemetry, 0, sizeof *telemetry);
    if (cell_range(inputs, &high, &low)) {
        flags |= FIL_PCU_STATUS_SENSOR_FAULT;
    }
    if (high > cfg.cell_v_max_V + OVERVOLTAGE_MARGIN_V) {
        flags |= FIL_PCU_STATUS_OVERVOLTAGE;
    }
    if (low < cfg.cell_v_min_V) {
        flags |= FIL_PCU_STATUS_UNDERVOLTAGE;
    }
    if (high - low > cfg.imbalance_max_V) {
        flags |= FIL_PCU_STATUS_IMBALANCE;
    }
    if (!temp_ok) {
        flags |= FIL_PCU_STATUS_TEMPERATURE;
    }
    if (!temp_ok || (flags & FIL_PCU_STATUS_OVERVOLTAGE) != 0u) {
        set_A = 0.0f;
    } else {
        set_A += CV_GAIN_A_PER_V_S * (cfg.cell_v_max_V - high) * dt_s;
        set_A = set_A < 0.0f ? 0.0f : set_A > cfg.charge_current_max_A ? cfg.charge_current_max_A : set_A;
    }
    shunt_W = (inputs->array_current_A - inputs->load_current_A - inputs->battery_current_A) * inputs->bus_voltage_V;
    if (shunt_W > cfg.shunt_power_max_W) {
        flags |= FIL_PCU_STATUS_SHUNT_OVERLOAD;
    }
    outputs->charge_current_set_A = set_A;
    outputs->array_switch = sections_for(inputs, inputs->load_current_A + set_A);
    telemetry->debug[0] = high;
    telemetry->debug[1] = shunt_W;
    outputs->status_flags = flags;
}
