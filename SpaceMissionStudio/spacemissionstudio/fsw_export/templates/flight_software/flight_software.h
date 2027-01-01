/* The flight software of the spacecraft: read this file first.
 *
 * At each step, flight_software_step() reads the sensors, estimates the
 * attitude, chooses the mode, and commands the wheels and the torque rods.
 *
 * This file is yours: use it as you like, without conditions and without any
 * warranty. It is for simulation; test and review it for any other use.
 */
#ifndef FLIGHT_SOFTWARE_H
#define FLIGHT_SOFTWARE_H

#include <stddef.h>

#include "attitude_estimator.h"
#include "mode_manager.h"
#include "spacecraft.h"

/* Everything the flight software keeps from step to step, and what it last found. */
typedef struct {
    SpacecraftData spacecraft;
    AttitudeEstimator estimator;
    ModeManager modes;
    double field_t[3]; /* [T] the last magnetic field */
    /* For the telemetry */
    int sun_seen;
    double sun_body[3];       /* [-] */
    double pointing_error_rad; /* [rad] to the target of the mode; 0 without one */
    double momentum_n_m_s;    /* [N*m*s] of the wheels */
} FlightSoftware;

void flight_software_init(FlightSoftware *software, const SpacecraftData *spacecraft);
void flight_software_step(FlightSoftware *software, const SensorReadings *sensors, ActuatorCommands *commands);
/* The command "set_mode": as mode_manager_command(). */
int flight_software_set_mode(FlightSoftware *software, int mode, char *reply, size_t reply_size);

/* Tells the ground that something happened. fsw_adapter.c defines it. */
void report_event(const char *name, const char *text);

#endif
