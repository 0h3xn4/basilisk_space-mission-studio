/* The attitude and the gyro bias, from the star tracker and the gyro.
 *
 * A multiplicative extended Kalman filter (MEKF): the gyro carries the attitude
 * from step to step, and each star tracker reading corrects it. The filter also
 * learns the bias of the gyro. Its state is the attitude quaternion and the
 * bias; its covariance is that of the attitude error [rad], and of the bias
 * error [rad/s], three numbers each.
 *
 * This file is yours: use it as you like, without conditions and without any
 * warranty. It is for simulation; test and review it for any other use.
 */
#ifndef ATTITUDE_ESTIMATOR_H
#define ATTITUDE_ESTIMATOR_H

#include "spacecraft.h"

typedef struct {
    int started;              /* a star tracker reading has come */
    int valid;                /* the attitude can be used for pointing */
    double q[4];              /* [-] inertial to body, vector first and scalar last */
    double gyro_bias_rad_s[3];
    double rate_rad_s[3];     /* [rad/s] body rate without the bias */
    int rate_valid;           /* the gyro gave it in this step */
    double last_gyro_rad_s[3]; /* [rad/s] the gyro's reading at the last step */
    double covariance[6][6];  /* [rad^2], [rad^2/s], [rad^2/s^2] */
    double tracker_time_s;    /* [s] when the last star tracker reading was used */
    int refused;              /* star tracker readings refused one after the other */
    double last_time_s;       /* [s] of the last step */
} AttitudeEstimator;

void attitude_estimator_init(AttitudeEstimator *filter);
void attitude_estimator_step(AttitudeEstimator *filter, const SensorReadings *sensors);
/* [rad] one standard deviation of the attitude error, over all axes. */
double attitude_estimator_sigma(const AttitudeEstimator *filter);

#endif
