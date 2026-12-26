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
 * The reference reaction-wheel firmware with one fault (slice FIL-20): a
 * step counter that fil_rw_reset never clears changes the current command.
 * The first run after power-on and a run after a second RESET differ, which
 * the Monte Carlo's state-across-reset check finds. Not flight code.
 *
 * The rest is the reference firmware (slice FIL-17):
 *
 * - Torque mode: the drive in current control at the torque over k_t, the
 *   set point held within 95 % of the driver's current limit.
 * - Speed mode: an I-PD loop (integral on the error, proportional on the
 *   speed) on the filtered measured speed, with conditional integration
 *   against wind-up. The target stays within 98 % of Omega_max.
 * - Status: overspeed above 96 % of Omega_max, undervoltage below 24 V,
 *   command timeout after 0.2 s without a new command (then the drive is
 *   off).
 */
#include <math.h>
#include <string.h>

#include "fil_reaction_wheel_v1.h"

#define RW_CURRENT_FRACTION 0.95f /* of the driver's current limit */
#define RW_TARGET_FRACTION 0.98f /* of Omega_max */
#define RW_OVERSPEED_FRACTION 0.96f /* of Omega_max */
#define RW_UNDERVOLTAGE_V 24.0f /* [V] */
#define RW_TIMEOUT_S 0.2f /* [s] */
#define RW_FILTER_TAU_S 0.05f /* [s] the speed filter's time constant */
#define RW_LOOP_WN 1.2f /* [rad/s] the speed loop's natural frequency */
#define RW_LOOP_ZETA 1.0f /* [-] the speed loop's damping */

static FilRwConfig cfg;
static float period_s;
static float speed_est;
static float integral;
static float stale_s;
static uint32_t last_seq;
static uint32_t last_mode;
static uint32_t steps_since_power_on; /* the fault: never reset */

static float clampf(float value, float limit)
{
    return value > limit ? limit : (value < -limit ? -limit : value);
}

void fil_rw_init(void)
{
}

void fil_rw_reset(const FilRwConfig *config, const FilRwInputs *inputs)
{
    cfg = *config;
    period_s = (float)((double)config->rate_ns * 1e-9);
    speed_est = inputs->speed_meas_rad_s;
    integral = 0.0f;
    stale_s = 0.0f;
    last_seq = inputs->cmd_seq;
    last_mode = FIL_RW_CMD_IDLE;
}

static float speed_loop(const FilRwInputs *inputs, float torque_max)
{
    float limit = RW_TARGET_FRACTION * cfg.speed_max_rad_s;
    float target = clampf(inputs->cmd_speed_rad_s, limit);
    float kp = 2.0f * RW_LOOP_ZETA * RW_LOOP_WN * cfg.wheel_inertia_kg_m2;
    float ki = RW_LOOP_WN * RW_LOOP_WN * cfg.wheel_inertia_kg_m2;
    float error = target - speed_est;
    if (last_mode != FIL_RW_CMD_SPEED) {
        integral = kp * speed_est; /* bumpless entry: the torque starts at 0 */
    }
    float torque = integral + ki * error * period_s - kp * speed_est;
    if (fabsf(torque) < torque_max) {
        integral += ki * error * period_s; /* conditional integration: no wind-up */
    }
    return clampf(integral - kp * speed_est, torque_max);
}

void fil_rw_step(const FilRwInputs *inputs, FilRwOutputs *outputs, FilRwTelemetry *telemetry)
{
    float alpha = period_s / (RW_FILTER_TAU_S + period_s);
    float torque_max = cfg.torque_max_Nm;
    float current_limit = RW_CURRENT_FRACTION * cfg.current_max_A;
    float torque = 0.0f;
    uint32_t flags = 0u;

    memset(telemetry, 0, sizeof *telemetry);
    speed_est += alpha * (inputs->speed_meas_rad_s - speed_est);
    if (inputs->cmd_seq == last_seq) {
        stale_s += period_s;
    } else {
        stale_s = 0.0f;
    }
    last_seq = inputs->cmd_seq;

    if (fabsf(inputs->speed_meas_rad_s) > RW_OVERSPEED_FRACTION * cfg.speed_max_rad_s) {
        flags |= FIL_RW_STATUS_OVERSPEED;
    }
    if (inputs->bus_voltage_V < RW_UNDERVOLTAGE_V) {
        flags |= FIL_RW_STATUS_UNDERVOLTAGE;
    }
    if (stale_s >= RW_TIMEOUT_S && inputs->cmd_mode != FIL_RW_CMD_IDLE) {
        flags |= FIL_RW_STATUS_COMMAND_TIMEOUT;
    }

    if (inputs->cmd_mode == FIL_RW_CMD_TORQUE) {
        torque = clampf(inputs->cmd_torque_Nm, torque_max);
    } else if (inputs->cmd_mode == FIL_RW_CMD_SPEED) {
        torque = speed_loop(inputs, torque_max);
    }
    if (inputs->cmd_mode == FIL_RW_CMD_IDLE || (flags & FIL_RW_STATUS_COMMAND_TIMEOUT) != 0u) {
        outputs->drive_mode = FIL_RW_DRIVE_OFF;
        outputs->current_cmd_A = 0.0f;
        integral = 0.0f;
    } else {
        outputs->drive_mode = FIL_RW_DRIVE_CURRENT;
        outputs->current_cmd_A = clampf(torque / cfg.kt_Nm_per_A, current_limit);
        /* The fault: a correction that grows with the steps since power-on, which fil_rw_reset never clears. */
        outputs->current_cmd_A += 1.0e-6f * (float)steps_since_power_on;
    }
    steps_since_power_on++;
    last_mode = inputs->cmd_mode;
    outputs->voltage_cmd_V = 0.0f;
    outputs->status_flags = flags;
    telemetry->speed_est_rad_s = speed_est;
    telemetry->torque_est_Nm = outputs->current_cmd_A * cfg.kt_Nm_per_A;
    telemetry->config_echo_kt_Nm_per_A = cfg.kt_Nm_per_A;
}
