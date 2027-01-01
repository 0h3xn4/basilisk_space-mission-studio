/* Where the Sun is, from the Sun sensors.
 *
 * A coarse Sun sensor is a small solar cell: it gives the cosine of the angle
 * between its normal and the Sun, and nothing when the Sun is behind it.
 *
 * This file is yours: use it as you like, without conditions and without any
 * warranty. It is for simulation; test and review it for any other use.
 */
#ifndef SUN_VECTOR_H
#define SUN_VECTOR_H

#include "spacecraft.h"

/* The direction of the Sun in body axes, one long. Returns 1, or 0 when no sensor sees the Sun (in eclipse). */
int sun_vector(const SpacecraftData *spacecraft, const SensorReadings *sensors, double sun_body[3]);

#endif
