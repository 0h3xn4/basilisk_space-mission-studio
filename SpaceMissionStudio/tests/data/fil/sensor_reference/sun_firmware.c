/*
 * SpaceMissionStudio
 *
 * Licensor: 0h3xn4 (https://github.com/0h3xn4)
 *
 * Licensed under the EUPL
 *
 * SPDX-License-Identifier: EUPL-1.2
 *
 * The European Union Public Licence v. 1.2 is in the files LICENSE
 * (English) and LICENSE.de (German) of the SpaceMissionStudio folder and
 * of every package.
 */

/*
 * A reference Sun sensor firmware for the bench cases CSS-01 to CSS-07
 * (slice FIL-32). It passes each case with the default limits on the
 * template cells. It is a test of the bench, not flight code.
 *
 * - A cell is lit above 2 % of full Sun; a cell above 120 % is faulty
 *   (cell fault bit) and left out.
 * - Three or more lit cells: the weighted least-squares direction, as
 *   Basilisk's cssWlsEst. Two: the shortest vector that fits both. One:
 *   the cell's normal. Fewer than three set the degraded bit; none sets
 *   the no-Sun bit and the output is not valid.
 */
#include <math.h>
#include <string.h>

#include "fil_sun_sensor_v1.h"

#define LIT_FRACTION 0.02f     /* [-] of full Sun */
#define FAULT_FRACTION 1.2f    /* [-] of full Sun */

static FilCssConfig cfg;

void fil_css_init(void)
{
}

void fil_css_reset(const FilCssConfig *config, const FilCssInputs *inputs)
{
    (void)inputs;
    cfg = *config;
}

static const float *normal(uint32_t cell)
{
    return &cfg.normal_B[3u * cell];
}

/* Solves the 3x3 system m x = b; returns 0 when m is singular. */
static int solve3(float m[3][3], const float b[3], float x[3])
{
    float c00 = m[1][1] * m[2][2] - m[1][2] * m[2][1];
    float c01 = m[1][2] * m[2][0] - m[1][0] * m[2][2];
    float c02 = m[1][0] * m[2][1] - m[1][1] * m[2][0];
    float det = m[0][0] * c00 + m[0][1] * c01 + m[0][2] * c02;
    float inv[3][3];
    uint32_t i;
    if (fabsf(det) < 1e-6f) {
        return 0;
    }
    inv[0][0] = c00 / det;
    inv[0][1] = (m[0][2] * m[2][1] - m[0][1] * m[2][2]) / det;
    inv[0][2] = (m[0][1] * m[1][2] - m[0][2] * m[1][1]) / det;
    inv[1][0] = c01 / det;
    inv[1][1] = (m[0][0] * m[2][2] - m[0][2] * m[2][0]) / det;
    inv[1][2] = (m[0][2] * m[1][0] - m[0][0] * m[1][2]) / det;
    inv[2][0] = c02 / det;
    inv[2][1] = (m[0][1] * m[2][0] - m[0][0] * m[2][1]) / det;
    inv[2][2] = (m[0][0] * m[1][1] - m[0][1] * m[1][0]) / det;
    for (i = 0u; i < 3u; ++i) {
        x[i] = inv[i][0] * b[0] + inv[i][1] * b[1] + inv[i][2] * b[2];
    }
    return 1;
}

/* Least squares over the lit cells: (H^T H) s = H^T y. */
static int least_squares(const uint32_t *lit, uint32_t count, const float *y, float s[3])
{
    float m[3][3] = {{0.0f}};
    float b[3] = {0.0f, 0.0f, 0.0f};
    uint32_t k, i, j;
    for (k = 0u; k < count; ++k) {
        const float *n = normal(lit[k]);
        for (i = 0u; i < 3u; ++i) {
            b[i] += n[i] * y[k];
            for (j = 0u; j < 3u; ++j) {
                m[i][j] += n[i] * n[j];
            }
        }
    }
    return solve3(m, b, s);
}

/* Two cells: s = a n1 + b n2 with n1.s = y1 and n2.s = y2 (the shortest such vector). */
static void two_cells(const uint32_t *lit, const float *y, float s[3])
{
    const float *n1 = normal(lit[0]);
    const float *n2 = normal(lit[1]);
    float c = n1[0] * n2[0] + n1[1] * n2[1] + n1[2] * n2[2];
    float det = 1.0f - c * c;
    float a = det > 1e-6f ? (y[0] - c * y[1]) / det : y[0];
    float b = det > 1e-6f ? (y[1] - c * y[0]) / det : 0.0f;
    uint32_t i;
    for (i = 0u; i < 3u; ++i) {
        s[i] = a * n1[i] + b * n2[i];
    }
}

void fil_css_step(const FilCssInputs *inputs, FilCssOutputs *outputs, FilCssTelemetry *telemetry)
{
    uint32_t lit[FIL_CSS_CELLS_MAX];
    float y[FIL_CSS_CELLS_MAX];
    uint32_t count = 0u, flags = 0u, cell;
    float s[3] = {0.0f, 0.0f, 0.0f};
    float norm;
    int ok = 1;

    memset(outputs, 0, sizeof *outputs);
    memset(telemetry, 0, sizeof *telemetry);
    for (cell = 0u; cell < cfg.num_cells && cell < FIL_CSS_CELLS_MAX; ++cell) {
        float fraction = inputs->cell_current_A[cell] / cfg.full_sun_current_A;
        if (!(fraction <= FAULT_FRACTION)) {  /* also NaN */
            flags |= FIL_CSS_STATUS_CELL_FAULT;
        } else if (fraction > LIT_FRACTION) {
            lit[count] = cell;
            y[count] = fraction;
            count++;
        }
    }
    if (count >= 3u) {
        ok = least_squares(lit, count, y, s);
    } else if (count == 2u) {
        two_cells(lit, y, s);
    } else if (count == 1u) {
        memcpy(s, normal(lit[0]), sizeof s);
    }
    if (count < 3u || !ok) {
        flags |= FIL_CSS_STATUS_DEGRADED;
    }
    norm = sqrtf(s[0] * s[0] + s[1] * s[1] + s[2] * s[2]);
    if (count == 0u || !(norm > 0.0f)) {
        flags |= FIL_CSS_STATUS_NO_SUN;
    } else {
        outputs->sun_vector_B[0] = s[0] / norm;
        outputs->sun_vector_B[1] = s[1] / norm;
        outputs->sun_vector_B[2] = s[2] / norm;
        outputs->valid = 1u;
    }
    outputs->cells_used = count;
    outputs->status_flags = flags;
    telemetry->debug[0] = norm;
}
