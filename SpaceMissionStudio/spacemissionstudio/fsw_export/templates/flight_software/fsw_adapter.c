/* Connects the flight software to the simulation of @SPACECRAFT@.
 *
 * SpaceMissionStudio wrote this file for the sensors and actuators of the
 * spacecraft. It is the only file that knows the simulation: it copies each
 * message into the structs of spacecraft.h and back. On a flight computer, the
 * drivers of your hardware would do this. fsw_adapter.h, which the app adds to
 * each build, has every message (fsw_adapter_inputs, fsw_adapter_outputs).
 *
 * This file is yours: use it as you like, without conditions and without any
 * warranty. It is for simulation; test and review it for any other use.
 */
#include <math.h>
#include <stdio.h>

#include "flight_software.h"
#include "fsw_adapter.h"
#include "fsw_ports.h"
#include "fsw_scheduler.h"
#include "mission_config.h"
#include "vector_math.h"

/* What the simulation asks of each program: a name, a mark that it was not exported, and its step. */
const char fsw_spacecraft_name[] = "@NAME@";
const char fsw_config_digest[] = "@DIGEST@";
const uint64_t fsw_rate_ns = @RATE@; /* [ns] */

static const double RAD_TO_DEG = 57.29577951308232;

static FlightSoftware software;

/* ---- From the simulation's messages to the flight software */

static int smaller(int a, int b)
{
    return a < b ? a : b;
}

static void copy(const double from[3], double to[3])
{
    int i;

    for (i = 0; i < 3; i++) {
        to[i] = from[i];
    }
}

static void add_sun_sensor(SpacecraftData *data, const double normal[3])
{
    if (data->sun_sensor_count < MAX_SUN_SENSORS) {
        copy(normal, data->sun_sensor_normal[data->sun_sensor_count]);
        data->sun_sensor_count++;
    }
}

static SpacecraftData spacecraft_data(void)
{
    SpacecraftData data = {0};
    int i, k;

    data.step_s = (double)fsw_rate_ns * 1.0e-9;
    for (i = 0; i < 3; i++) {
        for (k = 0; k < 3; k++) {
            data.inertia_kg_m2[i][k] = @VEHICLE@.ISCPntB_B[3 * i + k];
        }
    }
    data.wheel_count = smaller(@WHEELS@.numRW, MAX_WHEELS);
    for (k = 0; k < data.wheel_count; k++) {
        copy(&@WHEELS@.GsMatrix_B[3 * k], data.wheel_axis[k]);
        data.wheel_inertia_kg_m2[k] = @WHEELS@.JsList[k];
        data.wheel_torque_max_n_m[k] = @WHEELS@.uMax[k];
    }
@SETUP_RODS@@SETUP_SUN_SENSORS@    return data;
}

static void read_sensors(uint64_t time_ns, SensorReadings *sensors)
{
    const double *q = fsw_adapter_inputs.@STAR_TRACKER@.qInrtl2Case;
    int k;

    sensors->time_s = (double)time_ns * 1.0e-9;

    sensors->gyro_valid = fsw_adapter_inputs_written.@GYRO@;
    copy(fsw_adapter_inputs.@GYRO@.AngVelPlatform, sensors->gyro_rad_s);

    /* Basilisk's quaternion has the scalar first; the flight software has it last. */
    sensors->star_tracker_valid = fsw_adapter_inputs_written.@STAR_TRACKER@;
    for (k = 0; k < 4; k++) {
        sensors->star_tracker_q[k] = q[(k + 1) % 4];
    }

@READ_FIELD@
@READ_POSITION@
@READ_WHEELS@
@READ_SUN_SENSORS@
    /* The simulation sets these flags again with each message. So a sensor that gives nothing at the next step
     * is not taken for one that still works. */
    fsw_adapter_inputs_written = (FswAdapterInputFlags){0};
}

static void write_commands(const ActuatorCommands *commands)
{
    int k;

    for (k = 0; k < software.spacecraft.wheel_count; k++) {
        fsw_adapter_outputs.@WHEEL_COMMAND@.motorTorque[k] = commands->wheel_torque_n_m[k];
    }
    fsw_adapter_outputs_written.@WHEEL_COMMAND@ = 1;
@WRITE_RODS@}

/* ---- To the ground: events, the command "set_mode", and values for the plots of the run */

void report_event(const char *name, const char *text)
{
    fsw_event(FSW_EVENT_INFO, name, text);
}

static int on_command(uint64_t time_ns, const char *name, const double *arguments, uint32_t count, char *reply,
                      size_t reply_size)
{
    (void)time_ns;
    (void)name; /* there is only one */
    (void)count;
    return flight_software_set_mode(&software, (int)arguments[0], reply, reply_size) ? 0 : 1;
}

static void send_telemetry(void)
{
    const double axis[3] = SUN_AXIS;

    fsw_debug("mode", (double)software.modes.mode);
    fsw_debug("body_rate_deg_s", vec_norm(software.estimator.rate_rad_s) * RAD_TO_DEG);
    fsw_debug("target_error_deg", software.pointing_error_rad * RAD_TO_DEG);
    if (software.sun_seen) {
        fsw_debug("sun_angle_deg", acos(fmax(-1.0, fmin(1.0, vec_dot(axis, software.sun_body)))) * RAD_TO_DEG);
    }
    fsw_debug("wheel_momentum_n_m_s", software.momentum_n_m_s);
    if (software.estimator.started) {
        fsw_debug("attitude_sigma_arcsec", attitude_estimator_sigma(&software.estimator) * RAD_TO_DEG * 3600.0);
        fsw_debug("gyro_bias_x_deg_h", software.estimator.gyro_bias_rad_s[0] * RAD_TO_DEG * 3600.0);
        fsw_debug("gyro_bias_y_deg_h", software.estimator.gyro_bias_rad_s[1] * RAD_TO_DEG * 3600.0);
        fsw_debug("gyro_bias_z_deg_h", software.estimator.gyro_bias_rad_s[2] * RAD_TO_DEG * 3600.0);
    }
}

/* ---- What the simulation calls */

void fsw_init(void)
{
    static const FswCommand commands[] = {{"set_mode", 1, "0 DETUMBLE, 1 SAFE, 2 EARTH"}};
    const SpacecraftData data = spacecraft_data();

    fsw_adapter_clear();
    fsw_set_commands(commands, 1, on_command);
    flight_software_init(&software, &data);
}

void fsw_reset(uint64_t time_ns)
{
    const SpacecraftData data = software.spacecraft;

    (void)time_ns;
    flight_software_init(&software, &data);
}

void fsw_step(uint64_t time_ns)
{
    SensorReadings sensors = {0};
    ActuatorCommands commands;

    read_sensors(time_ns, &sensors);
    flight_software_step(&software, &sensors, &commands);
    write_commands(&commands);
    send_telemetry();
}
