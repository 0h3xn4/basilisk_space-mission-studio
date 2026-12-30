#
#  SpaceMissionStudio: the Jacchia-Roberts atmosphere, ported from GMAT
#
#  SPDX-License-Identifier: Apache-2.0
#
#  This file is a Python translation of GMAT's
#  src/base/solarsys/JacchiaRobertsAtmosphere.cpp (GMAT R2026a, the
#  0h3xn4/GMAT_forked repository at cecc225):
#
#      GMAT: General Mission Analysis Tool.
#      Copyright (c) 2002-2026 United States Government as represented by the
#      Administrator of the National Aeronautics and Space Administration.
#      All Rights Reserved.
#      Licensed under the Apache License, Version 2.0. Developed jointly by
#      NASA/GSFC and Thinking Systems, Inc. under contract number NNG04CC06P.
#      Author: Waka A. Waktola.
#
#  Changed by the SpaceMissionStudio contributors (2026-12-20): translated
#  to Python; the model's state is passed in a small object instead of
#  members of a C++ class; the space-weather inputs come from
#  SpaceMissionStudio's own space-weather file; three guards where GMAT
#  throws or divides by zero (see the module docstring); the division of a
#  polynomial by one of its roots is SpaceMissionStudio's own code
#  (2026-12-27). The licence text is GMAT_LICENSE.txt beside this file.
#
r"""
The Jacchia-Roberts atmosphere (``space_weather.atmosphere_model``
``"jacchia_roberts"``, schema 21; 42 review I42-14, decisions JR-1 to
JR-7).

Jacchia's 1970 static diffusion model with Roberts' analytic integration
(Roberts, *Celestial Mechanics* 4, 1971), as GMAT has it. The exospheric
temperature follows the Sun (F10.7 of the day before and its 81-day mean
centred on the day), the local solar time and latitude, and the
geomagnetic index Kp 6.7 hours earlier. The density is integrated:

* 90-100 km: the mean molecular mass falls (``rho_100``);
* 100-125 km: diffusive equilibrium of N2, Ar, He, O2 and O
  (``rho_125``);
* 125-2500 km: each gas on its own, plus hydrogen above 500 km
  (``rho_high``);

and corrected for the geomagnetic activity below 200 km, the semi-annual
variation and the seasonal-latitudinal variation of helium
(``rho_cor``). It is 0 above 2500 km and 3.46e-6 kg/m^3 below 90 km.

Three changes from GMAT, none of which moves a density GMAT gives:

1. GMAT refuses a height below 100 km. A run that decays through it would
   stop; SMS uses the model's own 90-100 km branch, which GMAT keeps.
2. GMAT throws where the spacecraft and the Sun lie in one plane with the
   pole (hour angle exactly 0 or 180 deg); SMS uses that angle.
3. At a solar declination of exactly 0 GMAT divides 0 by 0 in the helium
   term; SMS takes the sign of +0.

Everything above :class:`JacchiaRobertsAtmosphere` is Basilisk-free.
"""

from __future__ import annotations

import bisect
import csv
import math
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from ..constants import STANDARD_GRAVITY_M_S2

# Constants of the model, as GMAT has them (JacchiaRobertsAtmosphere.cpp).
RHO_ZERO = 3.46e-9  # [g/cm^3] density at 90 km
TZERO = 183.0  # [K] temperature at 90 km
G_ZERO = STANDARD_GRAVITY_M_S2  # [m/s^2] 9.80665, as GMAT (tuned with AVOGADRO, see GMAT's constructor)
GAS_CON = 8.31432  # [J/(K mol)]
AVOGADRO = 6.022045e23
CON_C = (-89284375.0, 3542400.0, -52687.5, 340.5, -0.8)
CON_L = (0.1031445e5, 0.2341230e1, 0.1579202e-2, -0.1252487e-5, 0.2462708e-9)
MZERO = 28.82678
M_CON = (-435093.363387, 28275.5646391, -765.33466108, 11.043387545, -0.08958790995, 0.00038737586,
         -0.000000697444)
S_CON = (3144902516.672729, -123774885.4832917, 1816141.096520398, -11403.31079489267, 24.36498612105595,
         0.008957502869707995)
S_BETA = (-52864482.17910969, -16632.50847336828, -1.308252378125, 0.0, 0.0, 0.0)
OMEGA = -0.94585589
ZETA_CON = (0.1985549e-10, -0.1833490e-14, 0.1711735e-17, -0.1021474e-20, 0.3727894e-24, -0.7734110e-28,
            0.7026942e-32)
MOL_MASS = (28.0134, 39.948, 4.0026, 31.9988, 15.9994, 1.00797)  # [g/mol] N2, Ar, He, O2, O, H
NUM_DENS = (0.78110, 0.93432e-2, 0.61471e-5, 0.161778, 0.95544e-1)
CON_DEN = (
    (0.1093155e2, 0.1186783e-2, -0.1677341e-5, 0.1420228e-8, -0.7139785e-12, 0.1969715e-15, -0.2296182e-19),
    (0.8049405e1, 0.2382822e-2, -0.3391366e-5, 0.2909714e-8, -0.1481702e-11, 0.4127600e-15, -0.4837461e-19),
    (0.7646886e1, -0.4383486e-3, 0.4694319e-6, -0.2894886e-9, 0.9451989e-13, -0.1270838e-16, 0.0),
    (0.9924237e1, 0.1600311e-2, -0.2274761e-5, 0.1938454e-8, -0.9782183e-12, 0.2698450e-15, -0.3131808e-19),
    (0.1097083e2, 0.6118742e-4, -0.1165003e-6, 0.9239354e-10, -0.3490739e-13, 0.5116298e-17, 0.0),
)
#: [km] the Earth's polar radius as GMAT's Earth has it (6378.1363 km, flattening 0.0033527)
POLAR_RADIUS_KM = 6356.7516
#: [day] GMAT's modified Julian date counts from JD 2430000.0
GMAT_MJD_OFFSET = 2430000.0
#: [h] Jacchia's lag of the temperature behind the geomagnetic index
KP_LAG_H = 6.7
TOP_KM = 2500.0  # [km] above it the model gives 0
_REAL_TOL = 2.220446049250313e-16


@dataclass
class _State:
    """What GMAT keeps in members between ``exotherm`` and the density
    functions."""

    xtemp: float  # [K] the night-time minimum exospheric temperature
    tkp: float  # [-] Kp
    polar: float = POLAR_RADIUS_KM
    t_infinity: float = 0.0
    tx: float = 0.0
    sum: float = 0.0
    root1: float = 0.0
    root2: float = 0.0
    x_root: float = 0.0
    y_root: float = 0.0


def _roots(a: list, na: int, guess: complex) -> complex:
    """One root of the polynomial ``a`` (lowest power first, ``na``
    coefficients) by Newton's method from ``guess`` (GMAT's ``roots``)."""
    n1 = na - 1
    n2 = n1 - 1
    z = guess
    for _ in range(200):
        cb = complex(a[n1])
        cc = complex(a[n1])
        for i in range(n2 + 1):
            j = n2 - i
            cb = z * cb + a[j]
            if j != 0:
                cc = z * cc + cb
        zs = z
        z = z - cb / cc
        dif = abs((zs.real - z.real) / zs.real)
        if zs.imag != 0.0:
            dif += abs((zs.imag - z.imag) / zs.imag)
        if dif <= 1.0e-14:
            break
    return z


def _without_root(polynomial: list, root: float) -> list:
    """The quotient q of the polynomial p (lowest power first) by
    (z - root), one coefficient shorter.

    Written from the definition: comparing the powers of z in
    p(z) = (z - root) q(z) + p(root) gives q[m-1] = p[m] for the highest
    power m, then q[k-1] = p[k] + root q[k] downwards (Horner's scheme)."""
    quotient = [polynomial[-1]]  # highest power first, while it grows
    for coefficient in reversed(polynomial[1:-1]):
        quotient.append(coefficient + root * quotient[-1])
    return quotient[::-1]


def exotherm(state: _State, sc_xy, sun, height: float, sun_dec: float, geo_lat: float) -> float:
    """[K] The temperature at ``height`` [km]; sets the state's
    ``t_infinity``, ``tx``, ``sum`` and, at or below 125 km, the roots."""
    sun_denom = math.sqrt(sun[0] * sun[0] + sun[1] * sun[1])
    cross = sun[0] * sc_xy[1] - sun[1] * sc_xy[0]
    cos_denom = math.sqrt(sc_xy[0] * sc_xy[0] + sc_xy[1] * sc_xy[1])
    if sun_denom < _REAL_TOL or cos_denom < _REAL_TOL:
        hour_angle = 0.0  # over a pole, or the Sun over one: no local time
    else:
        cos_alpha = (sun[0] * sc_xy[0] + sun[1] * sc_xy[1]) / (sun_denom * cos_denom)
        if cos_alpha >= 1.0 - 1.0e-14:
            hour_angle = 0.0
        elif cos_alpha <= -1.0 + 1.0e-14 or abs(cross) < _REAL_TOL:
            hour_angle = math.pi  # GMAT throws when cross is 0 (change 2)
        else:
            hour_angle = math.copysign(1.0, cross) * math.acos(cos_alpha)
    theta = 0.5 * abs(geo_lat + sun_dec)
    eta = 0.5 * abs(geo_lat - sun_dec)
    tau = hour_angle - 0.64577182325 + 0.10471975512 * math.sin(hour_angle + 0.75049157836)
    if tau < -math.pi:
        tau += 2.0 * math.pi
    elif tau > math.pi:
        tau -= 2.0 * math.pi
    th22 = math.sin(theta) ** 2.2
    t1 = state.xtemp * (1.0 + 0.3 * (th22 + math.cos(0.5 * tau) ** 3.0 * (math.cos(eta) ** 2.2 - th22)))
    expkp = math.exp(state.tkp)
    if height < 200.0:
        state.t_infinity = t1 + 14.0 * state.tkp + 0.02 * expkp
    else:
        state.t_infinity = t1 + 28.0 * state.tkp + 0.03 * expkp
    t_inf = state.t_infinity
    state.tx = tx = 371.6678 + 0.0518806 * t_inf - 294.3505 * math.exp(-0.00216222 * t_inf)
    if height < 125.0:
        total = CON_C[4]
        for i in range(3, -1, -1):
            total = CON_C[i] + total * height
        state.sum = total
        exotemp = tx + (tx - TZERO) * total / 1.500625e6
    elif height > 125.0:
        total = CON_L[4]
        for i in range(3, -1, -1):
            total = CON_L[i] + total * t_inf
        state.sum = total
        exotemp = t_inf - (t_inf - tx) * math.exp(-(tx - TZERO) / (t_inf - tx) * (height - 125.0) / 35.0
                                                    * total / (state.polar + height))
    else:
        exotemp = tx
    if height <= 125.0:
        c_star = [CON_C[0] + 1500625.0 * tx / (tx - TZERO), *CON_C[1:]]
        state.root1 = _roots(c_star, 5, complex(125.0, 0.0)).real
        c_star = _without_root(c_star, state.root1)
        state.root2 = _roots(c_star, 4, complex(200.0, 0.0)).real
        c_star = _without_root(c_star, state.root2)
        last = _roots(c_star, 3, complex(10.0, 125.0))
        state.x_root, state.y_root = last.real, abs(last.imag)
    return exotemp


def _partial_fractions(state: _State) -> tuple:
    r1, r2, xr, yr, rp = state.root1, state.root2, state.x_root, state.y_root, state.polar
    roots_2 = xr * xr + yr * yr
    rp2 = rp * rp
    x_star = -2.0 * r1 * r2 * rp * (rp2 + 2.0 * rp * xr + roots_2)
    v = (rp + r1) * (rp + r2) * (rp2 + 2.0 * rp * xr + roots_2)
    u = ((r1 - r2) * (r1 + rp) * (r1 + rp) * (r1 * r1 - 2.0 * r1 * xr + roots_2),
         (r1 - r2) * (r2 + rp) * (r2 + rp) * (r2 * r2 - 2.0 * r2 * xr + roots_2))
    w = (r1 * r2 * rp * (rp + r1) * (rp + roots_2 / r1),
         r1 * r2 * rp * (rp + r2) * (rp + roots_2 / r2))
    return roots_2, x_star, v, u, w


def rho_100(state: _State, height: float, temperature: float) -> float:
    """[g/cm^3] The density between 90 and 100 km."""
    tx, r1, r2, xr, yr, rp = state.tx, state.root1, state.root2, state.x_root, state.y_root, state.polar
    rp2 = rp * rp
    m_poly = M_CON[6]
    for i in range(5, -1, -1):
        m_poly = m_poly * height + M_CON[i]
    b = [S_CON[i] + S_BETA[i] * tx / (tx - TZERO) for i in range(6)]
    roots_2, x_star, v, u, w = _partial_fractions(state)

    def s_poly(x):
        total = b[5]
        for i in range(4, -1, -1):
            total = total * x + b[i]
        return total

    p2 = s_poly(r1) / u[0]
    p3 = -s_poly(r2) / u[1]
    total = b[5]
    for i in range(4, -1, -1):
        total = -total * rp + b[i]
    p5 = total / v
    p4 = (b[0] - r1 * r2 * rp2 * (b[4] + b[5] * (2.0 * xr + r1 + r2 - rp)) + w[0] * p2 + w[1] * p3
          - r1 * r2 * b[5] * rp * roots_2 + r1 * r2 * (rp2 - roots_2) * p5) / x_star
    p1 = b[5] - 2.0 * p4 - p3 - p2
    p6 = (b[4] + b[5] * (2.0 * xr + r1 + r2 - rp) - p5 - 2.0 * (xr + rp) * p4 - (r2 + rp) * p3
          - (r1 + rp) * p2)
    log_f1 = (p1 * math.log((height + rp) / (90.0 + rp)) + p2 * math.log((height - r1) / (90.0 - r1))
              + p3 * math.log((height - r2) / (90.0 - r2))
              + p4 * math.log((height * height - 2.0 * xr * height + roots_2) / (8100.0 - 180.0 * xr + roots_2)))
    f2 = ((height - 90.0) * (M_CON[6] + p5 / ((height + rp) * (90.0 + rp)))
          + p6 * math.atan(yr * (height - 90.0) / (yr * yr + (height - xr) * (90.0 - xr))) / yr)
    factor_k = -G_ZERO / (GAS_CON * (tx - TZERO))
    return RHO_ZERO * TZERO * m_poly * math.exp(factor_k * (log_f1 + f2)) / (MZERO * temperature)


def rho_125(state: _State, height: float, temperature: float) -> float:
    """[g/cm^3] The density between 100 and 125 km."""
    tx, r1, r2, xr, yr, rp = state.tx, state.root1, state.root2, state.x_root, state.y_root, state.polar
    rp2 = rp * rp
    rho_prime = ZETA_CON[6]
    for i in range(5, -1, -1):
        rho_prime = rho_prime * state.t_infinity + ZETA_CON[i]
    t_100 = tx + OMEGA * (tx - TZERO)
    roots_2, x_star, v, u, w = _partial_fractions(state)
    q2 = 1.0 / u[0]
    q3 = -1.0 / u[1]
    q5 = 1.0 / v
    q4 = (1.0 + w[0] * q2 + w[1] * q3 + r1 * r2 * (rp2 - roots_2) * q5) / x_star
    q1 = -2.0 * q4 - q3 - q2
    q6 = -q5 - 2.0 * (xr + rp) * q4 - (r2 + rp) * q3 - (r1 + rp) * q2
    log_f3 = (q1 * math.log((height + rp) / (100.0 + rp)) + q2 * math.log((height - r1) / (100.0 - r1))
              + q3 * math.log((height - r2) / (100.0 - r2))
              + q4 * math.log((height * height - 2.0 * xr * height + roots_2) / (1.0e4 - 200.0 * xr + roots_2)))
    f4 = ((height - 100.0) * q5 / ((height + rp) * (100.0 + rp))
          + q6 * math.atan(yr * (height - 100.0) / (yr * yr + (height - xr) * (100.0 - xr))) / yr)
    factor_k = -1500625.0 * G_ZERO * rp2 / (GAS_CON * CON_C[4] * (tx - TZERO))
    rho_sum = 0.0
    for i in range(5):
        rhoi = MOL_MASS[i] * NUM_DENS[i] * math.exp(MOL_MASS[i] * factor_k * (f4 + log_f3))
        if i == 2:
            rhoi *= (t_100 / temperature) ** -0.38
        rho_sum += rhoi
    return rho_sum * rho_prime * t_100 / temperature


def rho_high(state: _State, height: float, temperature: float, t_500: float, sun_dec: float,
             geo_lat: float) -> float:
    """[g/cm^3] The density between 125 and 2500 km."""
    t_inf, tx, rp = state.t_infinity, state.tx, state.polar
    rho_out = 0.0
    di = 0.0
    for i in range(6):
        if i <= 4:
            log_di = CON_DEN[i][6]
            for j in range(5, -1, -1):
                log_di = log_di * t_inf + CON_DEN[i][j]
            di = 10.0 ** log_di / AVOGADRO
        gamma = (35.0 * MOL_MASS[i] * G_ZERO * rp * rp * (t_inf - tx)
                 / (GAS_CON * state.sum * t_inf * (tx - TZERO) * (rp + 125.0)))
        exp1 = 1.0 + gamma
        f = 1.0
        if i == 2:
            exp1 -= 0.38
            sign = math.copysign(1.0, sun_dec)  # GMAT: sun_dec / |sun_dec|, 0/0 at 0 (change 3)
            f = 10.0 ** (4.9914 * abs(sun_dec) * (math.sin(0.25 * math.pi - 0.5 * geo_lat * sign) ** 3 - 0.35355)
                         / math.pi)
        if height > 500.0 and i == 5:
            rho_out += (MOL_MASS[5] * 10.0 ** (73.13 - (39.4 - 5.5 * math.log10(t_500)) * math.log10(t_500))
                        * (t_500 / temperature) ** exp1 * ((t_inf - temperature) / (t_inf - t_500)) ** gamma
                        / AVOGADRO)
        elif i <= 4:
            rho_out += f * MOL_MASS[i] * di * (tx / temperature) ** exp1 * ((t_inf - temperature) / (t_inf - tx)) ** gamma
    return rho_out


def rho_cor(state: _State, height: float, gmat_mjd_utc: float, geo_lat: float) -> float:
    """[-] The factor of the geomagnetic, semi-annual and
    seasonal-latitudinal corrections."""
    geo_cor = 0.012 * state.tkp + 0.000012 * math.exp(state.tkp) if height < 200.0 else 0.0
    f = (5.876e-7 * height ** 2.331 + 0.06328) * math.exp(-0.002868 * height)
    day_58 = (gmat_mjd_utc - 6204.5) / 365.2422  # [yr] since 1958 January 1
    tausa = day_58 + 0.09544 * ((0.5 * (1.0 + math.sin(2.0 * math.pi * day_58 + 6.035))) ** 1.65 - 0.5)
    alpha = math.sin(4.0 * math.pi * tausa + 4.259)
    g = 0.02835 + (0.3817 + 0.17829 * math.sin(2.0 * math.pi * tausa + 4.137)) * alpha
    semian_cor = f * g
    sin_lat = math.sin(geo_lat)
    eta_lat = math.sin(2.0 * math.pi * day_58 + 1.72) * sin_lat * abs(sin_lat)
    slat_cor = 0.014 * (height - 90.0) * eta_lat * math.exp(-0.0013 * (height - 90.0) * (height - 90.0))
    return 10.0 ** (geo_cor + semian_cor + slat_cor)


@dataclass
class Result:
    density_kg_m3: float  # [kg/m^3]
    temperature_k: float  # [K] at the height (0 below 90 km and above 2500 km)
    exospheric_k: float  # [K] t_infinity


def density(height_km: float, sc_xy, sun_unit, geo_lat_rad: float, gmat_mjd_utc: float, f107: float,
            f107a: float, kp: float, polar_radius_km: float = POLAR_RADIUS_KM) -> Result:
    """The Jacchia-Roberts density at geodetic ``height_km`` and latitude
    ``geo_lat_rad``. ``sc_xy``: the spacecraft's position in any frame
    whose third axis is the pole (only its direction about the pole is
    used); ``sun_unit``: the Sun's direction in that frame. ``f107``: the
    day before's F10.7 [sfu]; ``f107a``: its 81-day mean centred on the
    day; ``kp``: Kp 6.7 h earlier. GMAT's ``JacchiaRoberts`` times 1e3
    (g/cm^3 to kg/m^3)."""
    state = _State(xtemp=379.0 + 3.24 * f107a + 1.3 * (f107 - f107a), tkp=kp, polar=polar_radius_km)
    sun_dec = math.atan2(sun_unit[2], math.sqrt(sun_unit[0] * sun_unit[0] + sun_unit[1] * sun_unit[1]))
    temperature = 0.0
    if height_km <= 90.0:
        rho = RHO_ZERO
    elif height_km < 100.0:
        temperature = exotherm(state, sc_xy, sun_unit, height_km, sun_dec, geo_lat_rad)
        rho = rho_100(state, height_km, temperature)
    elif height_km <= 125.0:
        temperature = exotherm(state, sc_xy, sun_unit, height_km, sun_dec, geo_lat_rad)
        rho = rho_125(state, height_km, temperature)
    elif height_km <= TOP_KM:
        t_500 = exotherm(state, sc_xy, sun_unit, 500.0, sun_dec, geo_lat_rad)
        temperature = exotherm(state, sc_xy, sun_unit, height_km, sun_dec, geo_lat_rad)
        rho = rho_high(state, height_km, temperature, t_500, sun_dec, geo_lat_rad)
    else:
        return Result(0.0, 0.0, state.t_infinity)
    return Result(1.0e3 * rho * rho_cor(state, height_km, gmat_mjd_utc, geo_lat_rad), temperature, state.t_infinity)


def gmat_mjd(when_utc: datetime) -> float:
    """[day] GMAT's modified Julian date of ``when_utc`` (JD - 2430000)."""
    return (when_utc - datetime(1941, 1, 5, 12)).total_seconds() / 86400.0


# Ap to Kp: the standard 28 steps (0o, 0+, 1-, ..., 9o) and their ap.
_KP_STEPS = tuple(k / 3.0 for k in range(28))
_AP_OF_STEP = (0, 2, 3, 4, 5, 6, 7, 9, 12, 15, 18, 22, 27, 32, 39, 48, 56, 67, 80, 94, 111, 132, 154, 179, 207,
               236, 300, 400)


def kp_from_ap(ap: float) -> float:
    """[-] Kp for a 3-hour ap, interpolated between the standard steps."""
    if ap <= 0.0:
        return 0.0
    if ap >= _AP_OF_STEP[-1]:
        return 9.0
    k = bisect.bisect_right(_AP_OF_STEP, ap) - 1
    a0, a1 = _AP_OF_STEP[k], _AP_OF_STEP[k + 1]
    return _KP_STEPS[k] + (_KP_STEPS[k + 1] - _KP_STEPS[k]) * (ap - a0) / (a1 - a0)


@dataclass
class SpaceWeather:
    """Daily records of the space-weather CSV that
    ``engine.spaceweather.resolve_for`` writes (the file Basilisk's
    ``spaceWeatherData`` reads for NRLMSISE-00)."""

    days: dict = field(default_factory=dict)  # date -> (eight 3-hour ap, F10.7 observed, its 81-day centred mean)

    @classmethod
    def load(cls, path) -> SpaceWeather:
        days = {}
        with open(path, newline="", encoding="utf-8") as f:
            reader = csv.reader(f)
            next(reader)  # DATE, AP1..AP8, AP_AVG, F10.7_OBS, F10.7_OBS_CENTER81
            for row in reader:
                if not row:
                    continue
                day = date.fromisoformat(row[0])
                values = [float(v) for v in row[1:]]
                days[day] = (tuple(values[:8]), values[9], values[10])
        return cls(days)

    def _day(self, day: date):
        try:
            return self.days[day]
        except KeyError:
            raise ValueError(f"the space-weather file has no record for {day}") from None

    def inputs(self, when_utc: datetime) -> tuple[float, float, float]:
        """(F10.7 of the day before, its 81-day mean on the day, Kp 6.7 h
        earlier) at ``when_utc``."""
        today = self._day(when_utc.date())
        yesterday = self._day(when_utc.date() - timedelta(days=1))
        lagged = when_utc - timedelta(hours=KP_LAG_H)
        aps = self._day(lagged.date())[0]
        kp = kp_from_ap(aps[min(lagged.hour // 3, 7)])
        return yesterday[1], today[2], kp


def sun_direction_eci(when_utc: datetime) -> tuple[float, float, float]:
    """The Sun's direction in the Earth's mean equator frame, by the
    Astronomical Almanac's low-precision formulae (0.01 deg; for the
    lifetime estimate, which has no ephemeris)."""
    n = (when_utc - datetime(2000, 1, 1, 12)).total_seconds() / 86400.0
    mean_lon = math.radians((280.460 + 0.9856474 * n) % 360.0)
    anomaly = math.radians((357.528 + 0.9856003 * n) % 360.0)
    ecl_lon = mean_lon + math.radians(1.915) * math.sin(anomaly) + math.radians(0.020) * math.sin(2.0 * anomaly)
    obliquity = math.radians(23.439 - 0.0000004 * n)
    return (math.cos(ecl_lon), math.cos(obliquity) * math.sin(ecl_lon), math.sin(obliquity) * math.sin(ecl_lon))


def density_at(r_pcpf_m, sun_pcpf, when_utc: datetime, weather: SpaceWeather) -> Result:
    """The density at a planet-fixed position [m], with WGS-84 geodetic
    height and latitude, and the Sun's planet-fixed direction."""
    from .geodesy import pcpf_to_geodetic

    lat_rad, _lon, height_m = pcpf_to_geodetic(r_pcpf_m)[:3]
    f107, f107a, kp = weather.inputs(when_utc)
    norm = math.sqrt(sum(float(s) * float(s) for s in sun_pcpf))
    sun = [float(s) / norm for s in sun_pcpf]
    return density(height_m / 1e3, (float(r_pcpf_m[0]), float(r_pcpf_m[1])), sun, lat_rad, gmat_mjd(when_utc),
                   f107, f107a, kp)


#: The atmosphere module's tag (one module for every drag spacecraft, as Basilisk's models).
MODEL_TAG = "jacchiaRobertsAtmosphere"


def make_module(start_utc: datetime, weather: SpaceWeather, planet_radius_m: float):
    """The atmosphere module for a run starting at ``start_utc``: a
    Basilisk ``SysModel`` with the interface of Basilisk's atmosphere
    models (``addSpacecraftToModel``, ``envOutMsgs``, ``planetPosInMsg``,
    ``planetRadius``), plus ``sunPosInMsg``.

    The spacecraft states it is given are ``engine.geodetic_atmosphere``'s
    proxies: their altitude above ``planet_radius_m`` and their latitude on
    that sphere are the WGS-84 geodetic ones. Without a Sun message it
    takes :func:`sun_direction_eci`."""
    import numpy as np
    from Basilisk.architecture import messaging, sysModel

    from . import native_modules

    class JacchiaRobertsAtmosphere(sysModel.SysModel):
        gravity = G_ZERO  # [m/s^2]

        def __init__(self):
            super().__init__()
            self.ModelTag = MODEL_TAG
            self.planetRadius = float(planet_radius_m)  # [m] the proxies' sphere
            self.envMinReach = -1.0  # [m] as AtmosphereBase: no limit
            self.envMaxReach = -1.0
            self.planetPosInMsg = messaging.SpicePlanetStateMsgReader()
            self.sunPosInMsg = messaging.SpicePlanetStateMsgReader()
            self.envOutMsgs: list = []
            self.scStateInMsgs: list = []
            self.start_utc = start_utc
            self.weather = weather

        def addSpacecraftToModel(self, state_msg):  # noqa: N802 -- Basilisk's name
            reader = messaging.SCStatesMsgReader()
            reader.subscribeTo(state_msg)
            self.scStateInMsgs.append(reader)
            self.envOutMsgs.append(messaging.AtmoPropsMsg())

        def Reset(self, CurrentSimNanos):
            if all(reader.isWritten() for reader in self.scStateInMsgs):
                self.UpdateState(CurrentSimNanos)

        def UpdateState(self, CurrentSimNanos):
            when = self.start_utc + timedelta(seconds=CurrentSimNanos * 1e-9)
            r_planet, dcm = np.zeros(3), np.eye(3)
            if self.planetPosInMsg.isLinked() and self.planetPosInMsg.isWritten():
                planet = self.planetPosInMsg()
                r_planet = np.asarray(planet.PositionVector, dtype=float)
                orientation = np.asarray(planet.J20002Pfix, dtype=float)
                if orientation.any():
                    dcm = orientation
            if self.sunPosInMsg.isLinked() and self.sunPosInMsg.isWritten():
                sun_n = np.asarray(self.sunPosInMsg().PositionVector, dtype=float) - r_planet
            else:
                sun_n = np.asarray(sun_direction_eci(when))
            sun_p = dcm @ sun_n
            sun_p = sun_p / math.hypot(*sun_p)
            f107, f107a, kp = self.weather.inputs(when)
            mjd = gmat_mjd(when)
            for reader, out in zip(self.scStateInMsgs, self.envOutMsgs):
                r_p = dcm @ (np.asarray(reader().r_BN_N, dtype=float) - r_planet)
                radius = math.hypot(*r_p)
                height_km = (radius - self.planetRadius) / 1e3
                latitude = math.asin(max(-1.0, min(1.0, float(r_p[2]) / radius)))
                found = density(height_km, (float(r_p[0]), float(r_p[1])), sun_p, latitude, mjd, f107, f107a, kp)
                payload = messaging.AtmoPropsMsgPayload()
                payload.neutralDensity = found.density_kg_m3
                payload.localTemp = found.temperature_k
                out.write(payload, CurrentSimNanos, self.moduleID)

    return native_modules.of(JacchiaRobertsAtmosphere)()
