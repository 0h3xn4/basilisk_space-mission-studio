/* Where the body should point, and how far it is from there.
 *
 * This file is yours: use it as you like, without conditions and without any
 * warranty. It is for simulation; test and review it for any other use.
 */
#ifndef GUIDANCE_H
#define GUIDANCE_H

/* How the body stands against its target. */
typedef struct {
    double error_rad[3];        /* [rad] the turn from the target to the body, about the body axes */
    double target_rate_rad_s[3]; /* [rad/s] how fast the target turns, in body axes */
} PointingError;

/* The body axis `axis` to the direction `sun` (both in body axes, one long). The turn about the axis is free. */
void guidance_to_sun(const double axis[3], const double sun[3], PointingError *error);

/* EARTH_AXIS to the Earth and ORBIT_NORMAL_AXIS along the orbit's normal (mission_config.h).
 * `q` is the attitude, inertial to body. 0 when the position gives no orbit plane. */
int guidance_to_earth(const double position_inertial_m[3], const double velocity_inertial_m_s[3], const double q[4],
                      PointingError *error);

#endif
