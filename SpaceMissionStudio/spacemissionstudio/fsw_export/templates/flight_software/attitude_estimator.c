/* The attitude filter: see attitude_estimator.h.
 *
 * Source: Markley and Crassidis, "Fundamentals of Spacecraft Attitude
 * Determination and Control" (Springer, 2014), chapter 6, with the gyro noise
 * model of Farrenkopf ("Analytic Steady-State Accuracy Solutions for Two Common
 * Spacecraft Attitude Estimators", J. Guidance and Control 1(4), 1978). The
 * filter goes back to Lefferts, Markley and Shuster, "Kalman Filtering for
 * Spacecraft Attitude Estimation" (J. Guidance, Control and Dynamics 5(5), 1982).
 *
 * This file is yours: use it as you like, without conditions and without any
 * warranty. It is for simulation; test and review it for any other use.
 */
#include "attitude_estimator.h"

#include <math.h>

#include "flight_software.h"
#include "mission_config.h"
#include "vector_math.h"

/* Takes the attitude from the star tracker alone. The bias stays as it was last known. */
static void start(AttitudeEstimator *filter, const double tracker_q[4])
{
    int i, j;

    for (i = 0; i < 4; i++) {
        filter->q[i] = tracker_q[i];
    }
    quat_normalize(filter->q);
    for (i = 0; i < 6; i++) {
        for (j = 0; j < 6; j++) {
            filter->covariance[i][j] = 0.0;
        }
    }
    for (i = 0; i < 3; i++) {
        filter->covariance[i][i] = STAR_TRACKER_NOISE_RAD * STAR_TRACKER_NOISE_RAD;
        filter->covariance[i + 3][i + 3] = GYRO_BIAS_START_RAD_S * GYRO_BIAS_START_RAD_S;
    }
    filter->started = 1;
    filter->refused = 0;
}

/* The gyro carries the attitude over dt [s]: q = (turn by rate dt) q, and P = F P F^T + Q. The rate is the mean
 * of the readings at the start and at the end of the step, because the body speeds up or slows down in between. */
static void propagate(AttitudeEstimator *filter, const double gyro_rad_s[3], double dt)
{
    const double angle_noise = GYRO_NOISE_RAD_SQRT_S * GYRO_NOISE_RAD_SQRT_S;         /* [rad^2/s] */
    const double bias_noise = GYRO_BIAS_WALK_RAD_S_SQRT_S * GYRO_BIAS_WALK_RAD_S_SQRT_S; /* [rad^2/s^3] */
    double turn[3], turn_q[4], turn_matrix[3][3];
    double transition[6][6] = {{0.0}};
    double product[6][6];
    int i, j, k;

    for (i = 0; i < 3; i++) {
        turn[i] = dt * (0.5 * (gyro_rad_s[i] + filter->last_gyro_rad_s[i]) - filter->gyro_bias_rad_s[i]);
    }
    quat_from_rotation(turn, turn_q);
    quat_multiply(turn_q, filter->q, filter->q);
    quat_normalize(filter->q);

    /* F = [turn, -dt (1 + turn) / 2; 0, 1]: the effect of the bias turns with the body during the step */
    quat_to_matrix(turn_q, turn_matrix);
    for (i = 0; i < 3; i++) {
        for (j = 0; j < 3; j++) {
            transition[i][j] = turn_matrix[i][j];
            transition[i][j + 3] = -0.5 * dt * (turn_matrix[i][j] + (i == j ? 1.0 : 0.0));
        }
        transition[i + 3][i + 3] = 1.0;
    }
    for (i = 0; i < 6; i++) {
        for (j = 0; j < 6; j++) {
            product[i][j] = 0.0;
            for (k = 0; k < 6; k++) {
                product[i][j] += transition[i][k] * filter->covariance[k][j];
            }
        }
    }
    for (i = 0; i < 6; i++) {
        for (j = 0; j < 6; j++) {
            filter->covariance[i][j] = 0.0;
            for (k = 0; k < 6; k++) {
                filter->covariance[i][j] += product[i][k] * transition[j][k];
            }
        }
    }
    for (i = 0; i < 3; i++) {
        filter->covariance[i][i] += angle_noise * dt + bias_noise * dt * dt * dt / 3.0;
        filter->covariance[i][i + 3] -= 0.5 * bias_noise * dt * dt;
        filter->covariance[i + 3][i] -= 0.5 * bias_noise * dt * dt;
        filter->covariance[i + 3][i + 3] += bias_noise * dt;
    }
}

/* One star tracker reading corrects the attitude and the bias. 0 when it is too far from the estimate. */
static int correct(AttitudeEstimator *filter, const double tracker_q[4])
{
    double inverse_q[4], error_q[4], error[3], weighted[3], change[6];
    double innovation[3][3], innovation_inverse[3][3], gain[6][3];
    double updated[6][6];
    int i, j, k;

    quat_conjugate(filter->q, inverse_q);
    quat_multiply(tracker_q, inverse_q, error_q);
    quat_to_rotation(error_q, error);

    for (i = 0; i < 3; i++) {
        for (j = 0; j < 3; j++) {
            innovation[i][j] = filter->covariance[i][j];
        }
        innovation[i][i] += STAR_TRACKER_NOISE_RAD * STAR_TRACKER_NOISE_RAD;
    }
    if (!mat_inverse_symmetric(innovation, innovation_inverse)) {
        return 0;
    }
    mat_vec(innovation_inverse, error, weighted);
    if (vec_dot(error, weighted) > STAR_TRACKER_GATE_SIGMA * STAR_TRACKER_GATE_SIGMA) {
        return 0;
    }

    for (i = 0; i < 6; i++) {
        change[i] = 0.0;
        for (j = 0; j < 3; j++) {
            gain[i][j] = 0.0;
            for (k = 0; k < 3; k++) {
                gain[i][j] += filter->covariance[i][k] * innovation_inverse[k][j];
            }
            change[i] += gain[i][j] * error[j];
        }
    }
    quat_from_rotation(change, error_q);
    quat_multiply(error_q, filter->q, filter->q);
    quat_normalize(filter->q);
    for (i = 0; i < 3; i++) {
        filter->gyro_bias_rad_s[i] += change[i + 3];
        filter->rate_rad_s[i] -= change[i + 3];
    }

    /* P = P - K H P, kept symmetric */
    for (i = 0; i < 6; i++) {
        for (j = 0; j < 6; j++) {
            updated[i][j] = filter->covariance[i][j];
            for (k = 0; k < 3; k++) {
                updated[i][j] -= gain[i][k] * filter->covariance[k][j];
            }
        }
    }
    for (i = 0; i < 6; i++) {
        for (j = 0; j < 6; j++) {
            filter->covariance[i][j] = 0.5 * (updated[i][j] + updated[j][i]);
        }
    }
    return 1;
}

void attitude_estimator_init(AttitudeEstimator *filter)
{
    const AttitudeEstimator empty = {0};

    *filter = empty;
    filter->q[3] = 1.0;
}

void attitude_estimator_step(AttitudeEstimator *filter, const SensorReadings *sensors)
{
    const double dt = sensors->time_s - filter->last_time_s;
    int i, k, recent;

    filter->last_time_s = sensors->time_s;
    filter->rate_valid = sensors->gyro_valid;
    if (sensors->gyro_valid) {
        vec_add_scaled(sensors->gyro_rad_s, -1.0, filter->gyro_bias_rad_s, filter->rate_rad_s);
    }
    if (filter->started && dt > 0.0) {
        if (sensors->gyro_valid) {
            propagate(filter, sensors->gyro_rad_s, dt);
        } else {
            filter->started = 0; /* without the gyro the attitude is lost: wait for the star tracker */
        }
    }

    for (i = 0; i < 3; i++) {
        filter->last_gyro_rad_s[i] = sensors->gyro_rad_s[i];
    }

    /* Long after the last star tracker reading, the filter starts again with the next one. */
    recent = filter->started && sensors->time_s - filter->tracker_time_s <= STAR_TRACKER_TIMEOUT_S;

    /* A star tracker sees no stars in a fast turn, whatever it says. */
    if (sensors->star_tracker_valid && filter->rate_valid && vec_norm(filter->rate_rad_s) < STAR_TRACKER_RATE_MAX_RAD_S) {
        if (!recent) {
            start(filter, sensors->star_tracker_q);
            filter->tracker_time_s = sensors->time_s;
        } else if (correct(filter, sensors->star_tracker_q)) {
            filter->refused = 0;
            filter->tracker_time_s = sensors->time_s;
        } else {
            filter->refused++;
            if (filter->refused >= STAR_TRACKER_REFUSED_MAX) {
                report_event("filter_restarted", "the star tracker and the gyro did not agree");
                for (i = 0; i < 3; i++) {
                    filter->gyro_bias_rad_s[i] = 0.0;
                }
                start(filter, sensors->star_tracker_q);
                filter->tracker_time_s = sensors->time_s;
            }
        }
    }

    filter->valid = filter->started && sensors->time_s - filter->tracker_time_s <= STAR_TRACKER_TIMEOUT_S;
    for (k = 0; k < 4; k++) {
        filter->valid = filter->valid && fabs(filter->q[k]) < 2.0;  /* a unit quaternion; a NaN fails this, too */
    }
}

double attitude_estimator_sigma(const AttitudeEstimator *filter)
{
    return sqrt(filter->covariance[0][0] + filter->covariance[1][1] + filter->covariance[2][2]);
}
