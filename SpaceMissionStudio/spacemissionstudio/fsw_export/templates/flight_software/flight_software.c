/* The flight software: see flight_software.h.
 *
 * This file is yours: use it as you like, without conditions and without any
 * warranty. It is for simulation; test and review it for any other use.
 */
#include "flight_software.h"

#include "control.h"
#include "guidance.h"
#include "mission_config.h"
#include "sun_vector.h"
#include "vector_math.h"

void flight_software_init(FlightSoftware *software, const SpacecraftData *spacecraft)
{
    const FlightSoftware empty = {0};

    *software = empty;
    software->spacecraft = *spacecraft;
    attitude_estimator_init(&software->estimator);
    mode_manager_init(&software->modes);
}

/* The target of the mode. 0 when it has none: then the body is only kept from turning. */
static int find_target(FlightSoftware *software, const SensorReadings *sensors, PointingError *error)
{
    const double sun_axis[3] = SUN_AXIS;

    if (software->modes.mode == MODE_SAFE && software->sun_seen) {
        guidance_to_sun(sun_axis, software->sun_body, error);
        return 1;
    }
    if (software->modes.mode == MODE_EARTH && software->estimator.valid && sensors->position_valid) {
        return guidance_to_earth(sensors->position_inertial_m, sensors->velocity_inertial_m_s, software->estimator.q, error);
    }
    return 0;
}

void flight_software_step(FlightSoftware *software, const SensorReadings *sensors, ActuatorCommands *commands)
{
    const ActuatorCommands nothing = {{0.0}, {0.0}};
    const PointingError no_error = {{0.0, 0.0, 0.0}, {0.0, 0.0, 0.0}};
    const SpacecraftData *spacecraft = &software->spacecraft;
    const double *rate = software->estimator.rate_rad_s;
    PointingError error = no_error;
    ModeInputs inputs;
    double momentum[3], torque[3], from_rods[3];

    *commands = nothing;

    /* 1. What do the sensors say? */
    attitude_estimator_step(&software->estimator, sensors);
    software->sun_seen = sun_vector(spacecraft, sensors, software->sun_body);
    wheel_momentum(spacecraft, sensors, momentum);
    software->momentum_n_m_s = vec_norm(momentum);

    /* 2. Which mode? */
    inputs.time_s = sensors->time_s;
    inputs.rate_rad_s = vec_norm(rate);
    inputs.rate_valid = software->estimator.rate_valid;
    inputs.attitude_valid = software->estimator.valid;
    inputs.position_valid = sensors->position_valid;
    mode_manager_step(&software->modes, &inputs);

    /* 3. Where to? */
    if (!find_target(software, sensors, &error)) {
        error = no_error;
    }
    software->pointing_error_rad = vec_norm(error.error_rad);
    if (!software->estimator.rate_valid) {
        return; /* no gyro: no torque is better than a wrong one */
    }

    /* 4. The commands */
    if (software->modes.mode == MODE_DETUMBLE && spacecraft->rod_count > 0) {
        if (sensors->magnetometer_valid) {
            rods_to_detumble(spacecraft, rate, sensors->field_t, commands->rod_dipole_a_m2);
        }
        return; /* the wheels stay at rest, for the modes that need them */
    }
    control_torque(spacecraft, &error, rate, momentum, torque);
    if (sensors->magnetometer_valid) {
        rods_to_unload(spacecraft, momentum, sensors->field_t, commands->rod_dipole_a_m2);
        rod_torque(spacecraft, commands->rod_dipole_a_m2, sensors->field_t, from_rods);
        vec_add_scaled(torque, -1.0, from_rods, torque); /* the wheels take up what the rods do to the body */
    }
    torque_to_wheels(spacecraft, torque, commands->wheel_torque_n_m);
}

int flight_software_set_mode(FlightSoftware *software, int mode, char *reply, size_t reply_size)
{
    return mode_manager_command(&software->modes, mode, reply, reply_size);
}
