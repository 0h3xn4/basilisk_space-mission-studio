/* Where the body should point: see guidance.h.
 *
 * The Earth target is the local orbital frame (Markley and Crassidis, 2014,
 * section 2.6.4), turned so that the two axes of mission_config.h point along it.
 *
 * This file is yours: use it as you like, without conditions and without any
 * warranty. It is for simulation; test and review it for any other use.
 */
#include "guidance.h"

#include <math.h>

#include "mission_config.h"
#include "vector_math.h"

void guidance_to_sun(const double axis[3], const double sun[3], PointingError *error)
{
    const double x[3] = {1.0, 0.0, 0.0}, y[3] = {0.0, 1.0, 0.0};
    double direction[3];
    double angle;
    int i;

    /* The body has to turn about (axis x sun) by the angle between them. */
    vec_cross(axis, sun, direction);
    angle = atan2(vec_norm(direction), vec_dot(axis, sun));
    if (vec_normalize(direction) < 1.0e-6 && angle > 1.0) {
        vec_cross(axis, fabs(axis[0]) < 0.9 ? x : y, direction); /* the Sun is right behind: any way round */
        (void)vec_normalize(direction);
    }
    for (i = 0; i < 3; i++) {
        error->error_rad[i] = -angle * direction[i];
        error->target_rate_rad_s[i] = 0.0;
    }
}

int guidance_to_earth(const double position_inertial_m[3], const double velocity_inertial_m_s[3], const double q[4],
                      PointingError *error)
{
    double down[3], normal[3], side[3];                /* inertial */
    double body_down[3] = EARTH_AXIS, body_normal[3] = ORBIT_NORMAL_AXIS, body_side[3];
    double target[3][3], target_q[4], inverse_q[4], error_q[4];
    double attitude[3][3];
    double distance, orbit_rate;
    int i, j;

    for (i = 0; i < 3; i++) {
        down[i] = -position_inertial_m[i];
    }
    distance = vec_normalize(down);
    vec_cross(position_inertial_m, velocity_inertial_m_s, normal);
    orbit_rate = vec_normalize(normal); /* r x v = r^2 times the rate, for now */
    if (distance <= 0.0 || orbit_rate <= 0.0) {
        return 0;
    }
    orbit_rate /= distance * distance; /* [rad/s] */
    vec_cross(normal, down, side);
    vec_cross(body_normal, body_down, body_side);

    /* The matrix that turns each inertial direction into its body axis */
    for (i = 0; i < 3; i++) {
        for (j = 0; j < 3; j++) {
            target[i][j] = body_down[i] * down[j] + body_normal[i] * normal[j] + body_side[i] * side[j];
        }
    }
    quat_from_matrix(target, target_q);
    quat_conjugate(target_q, inverse_q);
    quat_multiply(q, inverse_q, error_q);
    quat_to_rotation(error_q, error->error_rad);

    /* The target turns about the orbit's normal. */
    quat_to_matrix(q, attitude);
    mat_vec(attitude, normal, error->target_rate_rad_s);
    for (i = 0; i < 3; i++) {
        error->target_rate_rad_s[i] *= orbit_rate;
    }
    return 1;
}
