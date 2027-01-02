/* The control laws: see control.h.
 *
 * Sources:
 *  - The turn to the target, with a limit on its rate: B. Wie, "Space Vehicle
 *    Dynamics and Control" (AIAA, 2nd edition, 2008), chapter 7.
 *  - The detumble: Avanzini and Giulietti, "Magnetic Detumbling of a Rigid
 *    Spacecraft" (J. Guidance, Control and Dynamics 35(4), 2012). Its law is the
 *    B-dot law, written with the rate of the gyro.
 *  - The unloading of the wheels (the cross product law), and the shares of the
 *    wheels: Markley and Crassidis (2014), chapter 7.
 *
 * This file is yours: use it as you like, without conditions and without any
 * warranty. It is for simulation; test and review it for any other use.
 */
#include "control.h"

#include <math.h>

#include "mission_config.h"
#include "vector_math.h"

/* The share of `vector` for each of `count` actuators along `axis`: the smallest shares whose sum is the
 * vector (the pseudo-inverse). When one is over its limit, all get smaller, so that the direction stays. */
static void share(const double vector[3], int count, double axis[][3], const double limit[], double out[])
{
    double sum[3][3] = {{0.0}};
    double inverse[3][3], factor[3];
    double over = 1.0;
    int i, j, k;

    for (k = 0; k < count; k++) {
        for (i = 0; i < 3; i++) {
            for (j = 0; j < 3; j++) {
                sum[i][j] += axis[k][i] * axis[k][j];
            }
        }
    }
    for (i = 0; i < 3; i++) {
        sum[i][i] += 1.0e-9; /* fewer than three directions: give what they can */
    }
    (void)mat_inverse_symmetric(sum, inverse);
    mat_vec(inverse, vector, factor);
    for (k = 0; k < count; k++) {
        out[k] = vec_dot(axis[k], factor);
        if (fabs(out[k]) > over * limit[k]) {
            over = limit[k] > 0.0 ? fabs(out[k]) / limit[k] : over;
        }
    }
    for (k = 0; k < count; k++) {
        out[k] = limit[k] > 0.0 ? out[k] / over : 0.0;
    }
}

void wheel_momentum(const SpacecraftData *spacecraft, const SensorReadings *sensors, double momentum[3])
{
    int i, k;

    for (i = 0; i < 3; i++) {
        momentum[i] = 0.0;
        for (k = 0; k < spacecraft->wheel_count && sensors->wheel_speed_valid; k++) {
            momentum[i] += spacecraft->wheel_axis[k][i] * spacecraft->wheel_inertia_kg_m2[k] * sensors->wheel_speed_rad_s[k];
        }
    }
}

void control_torque(const SpacecraftData *spacecraft, const PointingError *error, const double rate_rad_s[3],
                    const double momentum_wheels[3], double torque[3])
{
    double inertia[3][3];
    double to_go[3], wanted_rate[3], acceleration[3], momentum[3], gyroscopic[3], moving_target[3];
    double angle, speed;
    int i, j;

    for (i = 0; i < 3; i++) {
        to_go[i] = -error->error_rad[i];
        for (j = 0; j < 3; j++) {
            inertia[i][j] = spacecraft->inertia_kg_m2[i][j];
        }
    }
    /* Toward the target: the closer, the slower. Far away, the speed is at its limit. */
    angle = vec_normalize(to_go);
    speed = fmin(angle * CONTROL_BANDWIDTH_RAD_S / (2.0 * CONTROL_DAMPING), SLEW_RATE_MAX_RAD_S);
    vec_add_scaled(error->target_rate_rad_s, speed, to_go, wanted_rate);

    /* The target turns with the orbit, so its rate turns in the body axes. */
    vec_cross(error->target_rate_rad_s, rate_rad_s, moving_target);
    for (i = 0; i < 3; i++) {
        acceleration[i] = 2.0 * CONTROL_DAMPING * CONTROL_BANDWIDTH_RAD_S * (wanted_rate[i] - rate_rad_s[i]) + moving_target[i];
    }
    mat_vec(inertia, acceleration, torque);

    /* A body that turns with its wheels' momentum needs this torque to stay on its way. */
    mat_vec(inertia, rate_rad_s, momentum);
    vec_add_scaled(momentum, 1.0, momentum_wheels, momentum);
    vec_cross(rate_rad_s, momentum, gyroscopic);
    vec_add_scaled(torque, 1.0, gyroscopic, torque);
}

/* The dipole whose torque in the field is as close as it can be to `torque`, as shares of the rods. A field
 * gives no torque about itself: this part is lost. */
static void dipoles_for(const SpacecraftData *spacecraft, const double torque[3], const double field_t[3],
                        double rod_dipole_a_m2[])
{
    const double zero[3] = {0.0, 0.0, 0.0};
    const double field_squared = vec_dot(field_t, field_t);
    double axis[MAX_RODS][3];
    double dipole[3];
    int i, k;

    for (k = 0; k < spacecraft->rod_count; k++) {
        rod_dipole_a_m2[k] = 0.0;
        for (i = 0; i < 3; i++) {
            axis[k][i] = spacecraft->rod_axis[k][i];
        }
    }
    if (spacecraft->rod_count == 0 || field_squared < 1.0e-14) { /* [T^2] no field: 0.1 uT */
        return;
    }
    vec_cross(field_t, torque, dipole);
    vec_add_scaled(zero, 1.0 / field_squared, dipole, dipole);
    share(dipole, spacecraft->rod_count, axis, spacecraft->rod_dipole_max_a_m2, rod_dipole_a_m2);
}

void rod_torque(const SpacecraftData *spacecraft, const double rod_dipole_a_m2[], const double field_t[3],
                double torque[3])
{
    double dipole[3] = {0.0, 0.0, 0.0};
    int k;

    for (k = 0; k < spacecraft->rod_count; k++) {
        vec_add_scaled(dipole, rod_dipole_a_m2[k], spacecraft->rod_axis[k], dipole);
    }
    vec_cross(dipole, field_t, torque);
}

void rods_to_detumble(const SpacecraftData *spacecraft, const double rate_rad_s[3], const double field_t[3],
                      double rod_dipole_a_m2[])
{
    const double zero[3] = {0.0, 0.0, 0.0};
    double brake[3];

    vec_add_scaled(zero, -DETUMBLE_GAIN_N_M_S, rate_rad_s, brake);
    dipoles_for(spacecraft, brake, field_t, rod_dipole_a_m2);
}

void rods_to_unload(const SpacecraftData *spacecraft, const double momentum_wheels[3], const double field_t[3],
                    double rod_dipole_a_m2[])
{
    const double zero[3] = {0.0, 0.0, 0.0};
    double torque[3];

    vec_add_scaled(zero, -1.0 / UNLOAD_TIME_S, momentum_wheels, torque);
    dipoles_for(spacecraft, torque, field_t, rod_dipole_a_m2);
}

void torque_to_wheels(const SpacecraftData *spacecraft, const double torque[3], double wheel_torque_n_m[])
{
    double axis[MAX_WHEELS][3];
    double reaction[3];
    int i, k;

    for (i = 0; i < 3; i++) {
        reaction[i] = -torque[i]; /* the motor turns the wheel, and the body gets the opposite */
    }
    for (k = 0; k < spacecraft->wheel_count; k++) {
        for (i = 0; i < 3; i++) {
            axis[k][i] = spacecraft->wheel_axis[k][i];
        }
    }
    share(reaction, spacecraft->wheel_count, axis, spacecraft->wheel_torque_max_n_m, wheel_torque_n_m);
}
