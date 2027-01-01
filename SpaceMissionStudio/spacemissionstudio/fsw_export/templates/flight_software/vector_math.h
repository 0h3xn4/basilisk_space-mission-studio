/* Vectors, 3x3 matrices and quaternions.
 *
 * A quaternion is q = [x, y, z, w]: the vector first and the scalar last, as in
 * Markley and Crassidis, "Fundamentals of Spacecraft Attitude Determination and
 * Control" (Springer, 2014), chapter 2. It turns inertial components into body
 * components: v_body = A(q) v_inertial. quat_multiply(p, q) is the turn q and
 * then the turn p, so that A(p q) = A(p) A(q).
 *
 * This file is yours: use it as you like, without conditions and without any
 * warranty. It is for simulation; test and review it for any other use.
 */
#ifndef VECTOR_MATH_H
#define VECTOR_MATH_H

double vec_dot(const double a[3], const double b[3]);
double vec_norm(const double a[3]);
void vec_cross(const double a[3], const double b[3], double out[3]);
/* out = a + scale * b */
void vec_add_scaled(const double a[3], double scale, const double b[3], double out[3]);
/* Makes `a` one long and gives its length before. A vector of (nearly) zero length stays zero. */
double vec_normalize(double a[3]);

/* out = m v */
void mat_vec(double m[3][3], const double v[3], double out[3]);
/* out = a b */
void mat_mul(double a[3][3], double b[3][3], double out[3][3]);
/* The inverse of a symmetric matrix. 0 when it has none (out is then zero), else 1. */
int mat_inverse_symmetric(double m[3][3], double out[3][3]);

void quat_normalize(double q[4]);
void quat_multiply(const double p[4], const double q[4], double out[4]);
void quat_conjugate(const double q[4], double out[4]);
/* The attitude matrix A(q). */
void quat_to_matrix(const double q[4], double out[3][3]);
void quat_from_matrix(double m[3][3], double q[4]);
/* The turn about `rotation` [rad] by its length. */
void quat_from_rotation(const double rotation[3], double q[4]);
/* The shortest turn of q as axis times angle [rad]. */
void quat_to_rotation(const double q[4], double rotation[3]);

#endif
