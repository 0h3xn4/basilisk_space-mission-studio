/* Vectors, 3x3 matrices and quaternions: see vector_math.h.
 *
 * Equations: Markley and Crassidis (2014), chapter 2. quat_from_matrix() is
 * Shepperd's method ("Quaternion from Rotation Matrix", J. Guidance and Control
 * 1(3), 1978), which divides by the largest of the four components.
 *
 * This file is yours: use it as you like, without conditions and without any
 * warranty. It is for simulation; test and review it for any other use.
 */
#include "vector_math.h"

#include <math.h>

static const double TINY = 1.0e-12;

double vec_dot(const double a[3], const double b[3])
{
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
}

double vec_norm(const double a[3])
{
    return sqrt(vec_dot(a, a));
}

void vec_cross(const double a[3], const double b[3], double out[3])
{
    const double x = a[1] * b[2] - a[2] * b[1];
    const double y = a[2] * b[0] - a[0] * b[2];
    const double z = a[0] * b[1] - a[1] * b[0];

    out[0] = x;
    out[1] = y;
    out[2] = z;
}

void vec_add_scaled(const double a[3], double scale, const double b[3], double out[3])
{
    int i;

    for (i = 0; i < 3; i++) {
        out[i] = a[i] + scale * b[i];
    }
}

double vec_normalize(double a[3])
{
    const double length = vec_norm(a);
    int i;

    for (i = 0; i < 3; i++) {
        a[i] = length > TINY ? a[i] / length : 0.0;
    }
    return length;
}

void mat_vec(double m[3][3], const double v[3], double out[3])
{
    double result[3];
    int i;

    for (i = 0; i < 3; i++) {
        result[i] = vec_dot(m[i], v);
    }
    for (i = 0; i < 3; i++) {
        out[i] = result[i];
    }
}

void mat_mul(double a[3][3], double b[3][3], double out[3][3])
{
    int i, j, k;

    for (i = 0; i < 3; i++) {
        for (j = 0; j < 3; j++) {
            out[i][j] = 0.0;
            for (k = 0; k < 3; k++) {
                out[i][j] += a[i][k] * b[k][j];
            }
        }
    }
}

int mat_inverse_symmetric(double m[3][3], double out[3][3])
{
    double columns[3][3];
    double determinant, size = 0.0;
    int i, j;

    /* The rows of the inverse times the determinant are the cross products of m's rows. */
    vec_cross(m[1], m[2], columns[0]);
    vec_cross(m[2], m[0], columns[1]);
    vec_cross(m[0], m[1], columns[2]);
    determinant = vec_dot(m[0], columns[0]);
    for (i = 0; i < 3; i++) {
        size = fmax(size, fabs(m[i][i]));
    }
    for (i = 0; i < 3; i++) {
        for (j = 0; j < 3; j++) {
            out[i][j] = fabs(determinant) > TINY * size * size * size ? columns[i][j] / determinant : 0.0;
        }
    }
    return fabs(determinant) > TINY * size * size * size;
}

void quat_normalize(double q[4])
{
    const double length = sqrt(q[0] * q[0] + q[1] * q[1] + q[2] * q[2] + q[3] * q[3]);
    int i;

    for (i = 0; i < 4; i++) {
        q[i] = length > TINY ? q[i] / length : (i == 3 ? 1.0 : 0.0);
    }
}

void quat_multiply(const double p[4], const double q[4], double out[4])
{
    double result[4];
    int i;

    vec_cross(p, q, result);
    for (i = 0; i < 3; i++) {
        result[i] = p[3] * q[i] + q[3] * p[i] - result[i];
    }
    result[3] = p[3] * q[3] - vec_dot(p, q);
    for (i = 0; i < 4; i++) {
        out[i] = result[i];
    }
}

void quat_conjugate(const double q[4], double out[4])
{
    out[0] = -q[0];
    out[1] = -q[1];
    out[2] = -q[2];
    out[3] = q[3];
}

void quat_to_matrix(const double q[4], double out[3][3])
{
    const double x = q[0], y = q[1], z = q[2], w = q[3];

    out[0][0] = w * w + x * x - y * y - z * z;
    out[0][1] = 2.0 * (x * y + z * w);
    out[0][2] = 2.0 * (x * z - y * w);
    out[1][0] = 2.0 * (x * y - z * w);
    out[1][1] = w * w - x * x + y * y - z * z;
    out[1][2] = 2.0 * (y * z + x * w);
    out[2][0] = 2.0 * (x * z + y * w);
    out[2][1] = 2.0 * (y * z - x * w);
    out[2][2] = w * w - x * x - y * y + z * z;
}

void quat_from_matrix(double m[3][3], double q[4])
{
    const double trace = m[0][0] + m[1][1] + m[2][2];
    int i, j, k, largest = 3;
    double best = trace;

    for (i = 0; i < 3; i++) {
        if (m[i][i] > best) {
            best = m[i][i];
            largest = i;
        }
    }
    if (largest == 3) {
        q[0] = m[1][2] - m[2][1];
        q[1] = m[2][0] - m[0][2];
        q[2] = m[0][1] - m[1][0];
        q[3] = 1.0 + trace;
    } else {
        i = largest;
        j = (i + 1) % 3;
        k = (i + 2) % 3;
        q[i] = 1.0 + 2.0 * m[i][i] - trace;
        q[j] = m[i][j] + m[j][i];
        q[k] = m[i][k] + m[k][i];
        q[3] = m[j][k] - m[k][j];
    }
    quat_normalize(q);
}

void quat_from_rotation(const double rotation[3], double q[4])
{
    const double angle = vec_norm(rotation);
    /* sin(angle / 2) / angle, which is 1/2 at a small angle */
    const double factor = angle > 1.0e-8 ? sin(0.5 * angle) / angle : 0.5;
    int i;

    for (i = 0; i < 3; i++) {
        q[i] = factor * rotation[i];
    }
    q[3] = cos(0.5 * angle);
    quat_normalize(q);
}

void quat_to_rotation(const double q[4], double rotation[3])
{
    const double sign = q[3] < 0.0 ? -1.0 : 1.0; /* q and -q are the same attitude */
    const double half_sine = vec_norm(q);
    const double angle = 2.0 * atan2(half_sine, sign * q[3]);
    const double factor = half_sine > 1.0e-8 ? angle / half_sine : 2.0;
    int i;

    for (i = 0; i < 3; i++) {
        rotation[i] = sign * factor * q[i];
    }
}
