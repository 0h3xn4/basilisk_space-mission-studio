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
 * A reference thruster valve firmware for the bench cases THR-01 to THR-12
 * (slice FIL-31). It passes each case with the default limits on the
 * default valve. It is a test of the bench, not flight code.
 *
 * - Each fitted thruster: a command under the minimum on-time is not
 *   fired (below-minimum bit); a longer one opens the driver at the step's
 *   start for the on-time, lengthened by the open delay and half the on
 *   ramp, shortened by the close delay and half the off ramp. A valve still
 *   open from the step before has no open delay or on ramp to make up. A
 *   command of the whole period or more keeps the driver open to the
 *   step's end, so the valve stays open into the next step; more than the
 *   period sets the saturation bit.
 * - Status: command timeout after 0.5 s without a new command, and
 *   undervoltage below the valves' pull-in voltage; both shut every valve.
 * - A stuck valve: when the position switch disagrees with where the valve
 *   must be, two steps running, the valve mismatch bit is set and the
 *   thruster is left shut until the next reset.
 */
#include <math.h>
#include <string.h>

#include "fil_thruster_valve_v1.h"

#define TIMEOUT_NS 500000000ull  /* [ns] no new command for this long: every valve shuts */
#define MISMATCH_STEPS 2u        /* [-] */
#define MARGIN_TICKS 2ull        /* [-] beyond a delay before the switch is judged */

static FilThrConfig cfg;
static uint32_t last_seq;
static uint64_t last_new_ns;
static int open_at_end[FIL_THR_THRUSTERS_MAX];        /* the driver was open at the end of the step before */
static uint64_t opened_ns[FIL_THR_THRUSTERS_MAX];     /* [ns] when the driver last opened */
static uint64_t closed_ns[FIL_THR_THRUSTERS_MAX];     /* [ns] when it last closed */
static uint32_t mismatches[FIL_THR_THRUSTERS_MAX];
static int failed[FIL_THR_THRUSTERS_MAX];

void fil_thr_init(void)
{
}

void fil_thr_reset(const FilThrConfig *config, const FilThrInputs *inputs)
{
    cfg = *config;
    last_seq = inputs->cmd_seq;
    last_new_ns = inputs->time_ns;
    memset(open_at_end, 0, sizeof open_at_end);
    memset(opened_ns, 0, sizeof opened_ns);
    memset(closed_ns, 0, sizeof closed_ns);
    memset(mismatches, 0, sizeof mismatches);
    memset(failed, 0, sizeof failed);
}

static uint64_t ns_of(float seconds)
{
    return seconds > 0.0f ? (uint64_t)(seconds * 1e9f + 0.5f) : 0ull;
}

/* Where the valve must be at the step's start: 1 open, 0 shut, -1 not sure yet. */
static int expected(uint32_t i, uint64_t now)
{
    uint64_t margin = MARGIN_TICKS * cfg.tick_ns;
    if (open_at_end[i]) {
        return now - opened_ns[i] >= ns_of(cfg.open_delay_s) + margin ? 1 : -1;
    }
    return now - closed_ns[i] >= ns_of(cfg.close_delay_s) + margin ? 0 : -1;
}

/* Counts the steps the switch disagrees; latches the thruster off after MISMATCH_STEPS. */
static void check_valve(const FilThrInputs *inputs, uint32_t i)
{
    int want = expected(i, inputs->time_ns);
    if (want < 0) {
        return;
    }
    mismatches[i] = (int)(inputs->valve_state[i] != 0u) != want ? mismatches[i] + 1u : 0u;
    if (mismatches[i] >= MISMATCH_STEPS) {
        failed[i] = 1;
    }
}

/* The driver's close time in the step [ns] for the command, or FIL_THR_NEVER; 0: not fired. */
static uint32_t close_time(uint32_t i, float command, uint32_t *flags)
{
    float period_s = (float)cfg.rate_ns * 1e-9f;
    float width;
    if (command > period_s * 1.0001f) {
        *flags |= FIL_THR_STATUS_SATURATION;
    }
    if (command <= 0.0f) {
        return 0u;
    }
    if (command < cfg.min_on_time_s) {
        *flags |= FIL_THR_STATUS_BELOW_MINIMUM;
        return 0u;
    }
    if (command >= period_s) {
        return FIL_THR_NEVER;
    }
    if (open_at_end[i]) {
        width = command - cfg.close_delay_s - 0.5f * cfg.off_ramp_s;
    } else {
        width = command + cfg.open_delay_s - cfg.close_delay_s + 0.5f * (cfg.on_ramp_s - cfg.off_ramp_s);
    }
    if (width >= period_s) {
        return FIL_THR_NEVER;
    }
    return width > 0.0f ? (uint32_t)ns_of(width) : 0u;
}

/* Keeps what the driver does in this step, for the next step's checks. */
static void remember(uint32_t i, uint64_t now, uint32_t close)
{
    if (close == 0u) {
        if (open_at_end[i]) {
            closed_ns[i] = now;
        }
        open_at_end[i] = 0;
        return;
    }
    if (!open_at_end[i]) {
        opened_ns[i] = now;
    }
    if (close == FIL_THR_NEVER) {
        open_at_end[i] = 1;
    } else {
        closed_ns[i] = now + close;
        open_at_end[i] = 0;
    }
}

void fil_thr_step(const FilThrInputs *inputs, FilThrOutputs *outputs, FilThrTelemetry *telemetry)
{
    uint32_t flags = 0u;
    uint32_t i;
    int shut_all;
    float period_s = (float)cfg.rate_ns * 1e-9f;

    memset(telemetry, 0, sizeof *telemetry);
    if (inputs->cmd_seq != last_seq) {
        last_seq = inputs->cmd_seq;
        last_new_ns = inputs->time_ns;
    }
    if (inputs->time_ns - last_new_ns > TIMEOUT_NS) {
        flags |= FIL_THR_STATUS_COMMAND_TIMEOUT;
    }
    if (inputs->bus_voltage_V < cfg.pull_in_voltage_V) {
        flags |= FIL_THR_STATUS_UNDERVOLTAGE;
    }
    shut_all = flags != 0u;
    for (i = 0u; i < FIL_THR_THRUSTERS_MAX; ++i) {
        uint32_t close = 0u;
        outputs->open_at_ns[i] = FIL_THR_NEVER;
        outputs->close_at_ns[i] = FIL_THR_NEVER;
        if (i >= cfg.num_thrusters) {
            continue;
        }
        check_valve(inputs, i);
        if (failed[i]) {
            flags |= FIL_THR_STATUS_VALVE_MISMATCH;
        } else if (!shut_all) {
            close = close_time(i, inputs->on_time_cmd_s[i], &flags);
        }
        if (close != 0u) {
            outputs->open_at_ns[i] = 0u;
            outputs->close_at_ns[i] = close;
            telemetry->fired_on_time_s[i] = close == FIL_THR_NEVER ? period_s : (float)close * 1e-9f;
        }
        remember(i, inputs->time_ns, close);
    }
    outputs->status_flags = flags;
}
