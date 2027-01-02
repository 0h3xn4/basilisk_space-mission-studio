/* Where the Sun is: see sun_vector.h.
 *
 * Each sensor i that sees the Sun gives one equation: normal_i . sun = reading_i.
 * The Sun direction is their least-squares solution:
 *
 *     (sum of normal_i normal_i^T) sun = sum of normal_i reading_i
 *
 * (weighted least squares as in Markley and Crassidis, 2014, chapter 5). With
 * fewer than three sensors in the light, the sum has no inverse. A small number
 * on its diagonal then gives the shortest solution, which is the best guess.
 *
 * This file is yours: use it as you like, without conditions and without any
 * warranty. It is for simulation; test and review it for any other use.
 */
#include "sun_vector.h"

#include "mission_config.h"
#include "vector_math.h"

static const double DAMPING = 1.0e-3; /* [-] on the diagonal, next to sums of about 1 */

int sun_vector(const SpacecraftData *spacecraft, const SensorReadings *sensors, double sun_body[3])
{
    double normal_sum[3][3] = {{DAMPING, 0.0, 0.0}, {0.0, DAMPING, 0.0}, {0.0, 0.0, DAMPING}};
    double reading_sum[3] = {0.0, 0.0, 0.0};
    double inverse[3][3];
    int i, j, k, used = 0;

    for (k = 0; k < spacecraft->sun_sensor_count; k++) {
        const double *normal = spacecraft->sun_sensor_normal[k];
        const double reading = sensors->sun_sensor[k];

        if (!sensors->sun_sensor_valid[k] || reading < SUN_SENSOR_THRESHOLD) {
            continue;
        }
        used++;
        for (i = 0; i < 3; i++) {
            reading_sum[i] += normal[i] * reading;
            for (j = 0; j < 3; j++) {
                normal_sum[i][j] += normal[i] * normal[j];
            }
        }
    }
    if (used == 0 || !mat_inverse_symmetric(normal_sum, inverse)) {
        return 0;
    }
    mat_vec(inverse, reading_sum, sun_body);
    return vec_normalize(sun_body) > 0.0;
}
