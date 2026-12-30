//
//  SpaceMissionStudio
//
//  Licensor: 0h3xn4 (https://github.com/0h3xn4)
//
//  Licensed under the EUPL
//
//  SPDX-License-Identifier: EUPL-1.2
//
//  The European Union Public Licence v. 1.2 is in the files LICENSE
//  (English) and LICENSE.de (German) of the SpaceMissionStudio folder and
//  of every package. Third-party components, each under its own licence,
//  are listed in THIRD_PARTY_NOTICES.
//

/// One spacecraft's link to a ground tool, for a whole run
/** The control law that a user designs in a table (docs/models/designed-controller.md): the same C99 code runs in the
    simulation (designedController.cpp) and in the exported flight software. No memory allocation, no loop without a
    fixed limit.

    A step, with e the rotation vector from the reference to the body [rad], w the rate error [rad/s] and q the
    integral of e [rad s]:

        v = -(G [e, w, q] + C x),  x := A x + B [e, w]
        u = filters(v) + feedforward, limited per axis [N m]
*/
#ifndef SMS_CONTROLLER_LAW_H
#define SMS_CONTROLLER_LAW_H

#ifdef __cplusplus
extern "C" {
#endif

#define SMS_CONTROLLER_STATES 24
#define SMS_CONTROLLER_FILTERS 8

/** One filter of the second order, discrete: y = b0 u + b1 u' + b2 u'' - a1 y' - a2 y''. */
typedef struct {
    int axes; /**< the body axes that it filters: 1 x + 2 y + 4 z */
    double b0, b1, b2, a1, a2;
} SmsControllerFilter;

/** What the user designed; it does not change in a run. */
typedef struct {
    double gain[3][9];                 /**< G: columns e [N m/rad], w [N m s/rad], q [N m/(rad s)] */
    int stateCount;                    /**< of x, at most SMS_CONTROLLER_STATES; 0 for none */
    double a[SMS_CONTROLLER_STATES][SMS_CONTROLLER_STATES];
    double b[SMS_CONTROLLER_STATES][6];
    double c[3][SMS_CONTROLLER_STATES];
    int filterCount;                   /**< at most SMS_CONTROLLER_FILTERS */
    SmsControllerFilter filter[SMS_CONTROLLER_FILTERS];
    double integralLimit[3];           /**< [rad s] of q, per axis */
    double deadbandAngle[3];           /**< [rad] an axis with less error and less rate error than these rests */
    double deadbandRate[3];            /**< [rad/s] */
    double maxTorque[3];               /**< [N m] per axis; 0: no limit */
    double knownTorque[3];             /**< [N m] outside torque that the law takes out */
    double inertia[3][3];              /**< [kg m^2] for the feedforward */
    int gyroscopic;                    /**< take out w_BN x (I w_BN + h), h the wheels' momentum */
    int referenceAcceleration;         /**< add the torque that the reference's own motion needs */
    double stepS;                      /**< [s] from one step to the next */
} SmsControllerTable;

/** What the law remembers from one step to the next. */
typedef struct {
    double q[3];
    double x[SMS_CONTROLLER_STATES];
    double z[SMS_CONTROLLER_FILTERS][3][2];
    int limited[3]; /**< 1: the torque of this axis was at its limit in the last step */
} SmsControllerState;

/** The state at the start. */
void smsControllerReset(SmsControllerState* state);

/** One step. sigma_BR [-], omega_BR_B [rad/s], omega_RN_B [rad/s] and domega_RN_B [rad/s^2] as in Basilisk's
    AttGuidMsg; wheelMomentum [N m s] that of the reaction wheels in the body frame, for the gyroscopic torque; torque
    [N m] on the body. Returns 0 when a number is infinite or not a number: the torque is then 0. */
int smsControllerStep(const SmsControllerTable* table, SmsControllerState* state, const double sigma_BR[3],
                      const double omega_BR_B[3], const double omega_RN_B[3], const double domega_RN_B[3],
                      const double wheelMomentum[3], double torque[3]);

#ifdef __cplusplus
}
#endif

#endif
