/* The torque on the body, and the wheels and torque rods that give it.
 *
 * This file is yours: use it as you like, without conditions and without any
 * warranty. It is for simulation; test and review it for any other use.
 */
#ifndef CONTROL_H
#define CONTROL_H

#include "guidance.h"
#include "spacecraft.h"

/* [N*m*s] The momentum of the wheels, in body axes; 0 without wheel speeds. */
void wheel_momentum(const SpacecraftData *spacecraft, const SensorReadings *sensors, double momentum[3]);

/* The torque [N*m] that turns the body to its target, no faster than SLEW_RATE_MAX_RAD_S. */
void control_torque(const SpacecraftData *spacecraft, const PointingError *error, const double rate_rad_s[3],
                    const double momentum_wheels[3], double torque[3]);

/* The torque [N*m] that the magnetic field gives on the dipoles `rod_dipole_a_m2`. */
void rod_torque(const SpacecraftData *spacecraft, const double rod_dipole_a_m2[], const double field_t[3],
                double torque[3]);

/* The dipoles that brake the turn of the body (detumble). */
void rods_to_detumble(const SpacecraftData *spacecraft, const double rate_rad_s[3], const double field_t[3],
                      double rod_dipole_a_m2[]);

/* The dipoles that take momentum out of the wheels. */
void rods_to_unload(const SpacecraftData *spacecraft, const double momentum_wheels[3], const double field_t[3],
                    double rod_dipole_a_m2[]);

/* The motor torques of the wheels for `torque` on the body. */
void torque_to_wheels(const SpacecraftData *spacecraft, const double torque[3], double wheel_torque_n_m[]);

#endif
