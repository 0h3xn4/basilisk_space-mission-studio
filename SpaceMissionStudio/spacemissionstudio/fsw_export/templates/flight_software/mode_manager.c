/* The modes of the flight software: see mode_manager.h. */
/* This file is yours: use it as you like, without conditions and without any
 * warranty. It is for simulation; test and review it for any other use.
 */
#include "mode_manager.h"

#include <stdio.h>

#include "flight_software.h"
#include "mission_config.h"

const char *mode_name(Mode mode)
{
    switch (mode) {
    case MODE_DETUMBLE:
        return "DETUMBLE";
    case MODE_SAFE:
        return "SAFE";
    case MODE_EARTH:
        return "EARTH";
    case MODE_COUNT:
    default:
        return "unknown";
    }
}

static void go_to(ModeManager *manager, Mode mode, const char *why)
{
    char text[120];

    (void)snprintf(text, sizeof text, "%s to %s: %s", mode_name(manager->mode), mode_name(mode), why);
    report_event("mode_changed", text);
    manager->mode = mode;
    manager->slow = 0;
    manager->blind = 0;
}

void mode_manager_init(ModeManager *manager)
{
    const ModeManager start = {.mode = MODE_DETUMBLE};

    *manager = start;
}

void mode_manager_step(ModeManager *manager, const ModeInputs *inputs)
{
    manager->inputs = *inputs;
    if (!inputs->rate_valid) {
        return; /* without the gyro nothing is known: stay, and command no torque (flight_software.c) */
    }

    if (manager->mode != MODE_DETUMBLE && inputs->rate_rad_s > DETUMBLE_START_RAD_S) {
        go_to(manager, MODE_DETUMBLE, "the body turns too fast");
        return;
    }

    switch (manager->mode) {
    case MODE_DETUMBLE:
        if (inputs->rate_rad_s > DETUMBLE_END_RAD_S) {
            manager->slow = 0;
        } else if (!manager->slow) {
            manager->slow = 1;
            manager->slow_since_s = inputs->time_s;
        } else if (inputs->time_s - manager->slow_since_s >= DETUMBLE_END_HOLD_S) {
            go_to(manager, MODE_SAFE, "the body turns slowly");
        }
        break;
    case MODE_EARTH:
        if (inputs->attitude_valid && inputs->position_valid) {
            manager->blind = 0;
        } else if (!manager->blind) {
            manager->blind = 1;
            manager->blind_since_s = inputs->time_s;
        } else if (inputs->time_s - manager->blind_since_s >= EARTH_LOSS_HOLD_S) {
            go_to(manager, MODE_SAFE, inputs->attitude_valid ? "no position" : "no star tracker");
        }
        break;
    case MODE_SAFE:
    case MODE_COUNT:
    default:
        break;
    }
}

int mode_manager_command(ModeManager *manager, int mode, char *reply, size_t reply_size)
{
    if (mode < 0 || mode >= (int)MODE_COUNT) {
        (void)snprintf(reply, reply_size, "no mode %d: 0 is DETUMBLE, 1 is SAFE, 2 is EARTH", mode);
        return 0;
    }
    if (mode != (int)MODE_DETUMBLE && manager->inputs.rate_rad_s > DETUMBLE_START_RAD_S) {
        (void)snprintf(reply, reply_size, "not to %s: the body turns too fast", mode_name((Mode)mode));
        return 0;
    }
    if (mode == (int)MODE_EARTH && (!manager->inputs.attitude_valid || !manager->inputs.position_valid)) {
        (void)snprintf(reply, reply_size, "not to EARTH: %s",
                       manager->inputs.attitude_valid ? "no position" : "no attitude from the star tracker");
        return 0;
    }
    if (mode != (int)manager->mode) {
        go_to(manager, (Mode)mode, "by command");
    }
    (void)snprintf(reply, reply_size, "in %s", mode_name(manager->mode));
    return 1;
}
