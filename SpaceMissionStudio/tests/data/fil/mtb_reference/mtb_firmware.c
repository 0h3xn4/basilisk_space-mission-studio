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
 * A reference magnetorquer firmware for the bench cases MTB-01 to MTB-12
 * (slice FIL-30). It passes each case with the default limits on the
 * default coil. It is a test of the bench, not flight code.
 *
 * - Each fitted rod: the dipole command held within the rod's largest
 *   dipole, the coil current it needs (dipole over k_m, within 95 % of the
 *   driver's limit), and the PWM duty that gives that current from the
 *   measured bus voltage and the coil's resistance at the measured
 *   temperature. The polarity is the command's sign.
 * - Status: saturation while a command is above a rod's largest dipole,
 *   undervoltage below 4 V, over-temperature above 85 degC, command
 *   timeout after 0.25 s without a new command (then the bridges are open).
 * - An open coil: a rod that carried under 10 % of the current asked of it
 *   in the step before, for three steps, sets the internal fault bit and
 *   is left off until the next reset.
 */
#include <math.h>
#include <string.h>

#include "fil_magnetorquer_v1.h"

#define TIMEOUT_NS 250000000ull       /* [ns] no new command for this long: the bridges open */
#define CURRENT_MARGIN 0.95f          /* [-] of the driver's current limit */
#define UNDERVOLTAGE_V 4.0f           /* [V] */
#define OVER_TEMPERATURE_DEGC 85.0f   /* [degC] */
#define OPEN_FRACTION 0.1f            /* [-] of the current asked */
#define OPEN_MIN_FRACTION 0.25f       /* [-] of the driver's limit: smaller requests are not judged */
#define OPEN_STEPS 3u                 /* [-] */

static FilMtbConfig cfg;
static uint32_t last_seq;
static uint64_t last_new_ns;
static float asked_A[FIL_MTB_RODS_MAX];   /* [A] the current asked in the step before */
static uint32_t low_steps[FIL_MTB_RODS_MAX];
static int open_coil[FIL_MTB_RODS_MAX];

void fil_mtb_init(void)
{
}

void fil_mtb_reset(const FilMtbConfig *config, const FilMtbInputs *inputs)
{
    cfg = *config;
    last_seq = inputs->cmd_seq;
    last_new_ns = inputs->time_ns;
    memset(asked_A, 0, sizeof asked_A);
    memset(low_steps, 0, sizeof low_steps);
    memset(open_coil, 0, sizeof open_coil);
}

/* Whether the rod's coil looks open: it carried too little of what the step before asked, three steps running. */
static int coil_is_open(const FilMtbInputs *inputs, uint32_t rod)
{
    float asked = fabsf(asked_A[rod]);
    if (open_coil[rod]) {
        return 1;
    }
    if (asked >= OPEN_MIN_FRACTION * cfg.current_max_A
        && fabsf(inputs->coil_current_meas_A[rod]) < OPEN_FRACTION * asked) {
        low_steps[rod]++;
    } else {
        low_steps[rod] = 0u;
    }
    open_coil[rod] = low_steps[rod] >= OPEN_STEPS;
    return open_coil[rod];
}

static float clampf(float value, float low, float high)
{
    return value < low ? low : (value > high ? high : value);
}

/* The duty and polarity of one rod; returns 1 when its command is above the rod's largest dipole. */
static int drive_rod(const FilMtbInputs *inputs, uint32_t rod, float resistance, FilMtbOutputs *outputs)
{
    float command = inputs->dipole_cmd_Am2[rod];
    float maximum = cfg.dipole_max_Am2[rod];
    float limit = CURRENT_MARGIN * cfg.current_max_A;
    float current = clampf(clampf(command, -maximum, maximum) / cfg.dipole_per_amp_Am2_per_A[rod], -limit, limit);
    float duty = inputs->bus_voltage_V > 0.0f ? fabsf(current) * resistance / inputs->bus_voltage_V : 0.0f;

    outputs->duty[rod] = clampf(duty, 0.0f, 1.0f);
    outputs->polarity[rod] = current > 0.0f ? 1 : (current < 0.0f ? -1 : 0);
    outputs->current_cmd_A[rod] = current;
    return fabsf(command) > maximum * 1.0001f;
}

void fil_mtb_step(const FilMtbInputs *inputs, FilMtbOutputs *outputs, FilMtbTelemetry *telemetry)
{
    uint32_t flags = 0u;
    uint32_t rod;
    float resistance = cfg.coil_resistance_ohm * (1.0f + cfg.resistance_tempco_per_K
                                                  * (inputs->temperature_degC - 20.0f));

    memset(outputs, 0, sizeof *outputs);
    memset(telemetry, 0, sizeof *telemetry);
    if (inputs->cmd_seq != last_seq) {
        last_seq = inputs->cmd_seq;
        last_new_ns = inputs->time_ns;
    }
    if (inputs->time_ns - last_new_ns > TIMEOUT_NS) {
        flags |= FIL_MTB_STATUS_COMMAND_TIMEOUT;
        outputs->drive_mode = FIL_MTB_DRIVE_OFF;
    } else {
        outputs->drive_mode = FIL_MTB_DRIVE_PWM;
        for (rod = 0u; rod < cfg.num_rods && rod < FIL_MTB_RODS_MAX; ++rod) {
            if (coil_is_open(inputs, rod)) {
                flags |= FIL_MTB_STATUS_INTERNAL_FAULT;
                continue;  /* the rod stays off: its outputs are 0 */
            }
            if (drive_rod(inputs, rod, resistance, outputs)) {
                flags |= FIL_MTB_STATUS_SATURATION;
            }
        }
    }
    for (rod = 0u; rod < FIL_MTB_RODS_MAX; ++rod) {
        asked_A[rod] = outputs->drive_mode == FIL_MTB_DRIVE_PWM ? outputs->current_cmd_A[rod] : 0.0f;
    }
    if (inputs->bus_voltage_V < UNDERVOLTAGE_V) {
        flags |= FIL_MTB_STATUS_UNDERVOLTAGE;
    }
    if (inputs->temperature_degC > OVER_TEMPERATURE_DEGC) {
        flags |= FIL_MTB_STATUS_OVER_TEMPERATURE;
    }
    outputs->status_flags = flags;
    for (rod = 0u; rod < FIL_MTB_RODS_MAX; ++rod) {
        telemetry->dipole_est_Am2[rod] = cfg.dipole_per_amp_Am2_per_A[rod] * inputs->coil_current_meas_A[rod];
    }
}
