#
#  SpaceMissionStudio
#
#  Licensor: 0h3xn4 (https://github.com/0h3xn4)
#
#  Licensed under the EUPL
#
#  SPDX-License-Identifier: EUPL-1.2
#
#  The European Union Public Licence v. 1.2 is in the files LICENSE
#  (English) and LICENSE.de (German) of the SpaceMissionStudio folder and
#  of every package. Third-party components, each under its own licence,
#  are listed in THIRD_PARTY_NOTICES.
#
#
#
#

r"""Periodic orbits near the collinear libration points L1 and L2 of the
Sun-Earth and Earth-Moon systems (idea I42-12).

The orbit is found in the circular restricted three-body problem (CR3BP)
with published methods only:

* the libration point's distance from the smaller primary solves the
  collinear quintic (Szebehely, *Theory of Orbits*, 1967);
* the first guess of a halo orbit is Richardson's third-order analytic
  solution (D. L. Richardson, "Analytic construction of periodic orbits
  about the collinear points", Celestial Mechanics 22, 1980), and of a
  planar Lyapunov orbit the linear solution;
* a differential correction with the state transition matrix makes the
  orbit periodic (K. C. Howell, "Three-dimensional, periodic, 'halo'
  orbits", Celestial Mechanics 32, 1984): the orbit crosses the x-z plane
  at right angles twice per period;
* an outer secant iteration matches the amplitude the user typed: the
  largest out-of-plane distance from the libration point (halo) or the
  largest in-plane distance along x (Lyapunov) of the corrected orbit;
* L3 has the planar Lyapunov family only: its halo family branches off
  far from the point (in-plane amplitudes near a third of the primaries'
  distance), where Richardson's series is no guide (decision LP-15);
* around L4 and L5, the short-period planar family starts from the
  linear mode of the larger frequency (Szebehely, section 5.8) and a
  Gauss-Newton correction of the periodicity with the state transition
  matrix; the amplitude is the largest distance from the point. The
  long-period family takes centuries in the Sun-Earth system and is not
  offered (LP-16);
* a Lissajous orbit (quasi-periodic, L1 and L2) starts from the linear
  solution on the centre manifold, in-plane and out-of-plane amplitudes
  and phases chosen apart (Farquhar and Kamel, "Quasi-periodic orbits
  about the translunar libration point", Celestial Mechanics 7, 1973),
  and a minimum-norm multiple-shooting correction over four in-plane
  revolutions makes it continuous in the CR3BP (Howell and Pernicka,
  "Numerical determination of Lissajous trajectories in the restricted
  three-body problem", Celestial Mechanics 41, 1988) (LP-17).

The CR3BP state is put into the Earth-centred EME2000 frame at the
scenario epoch with the real primaries' states from the ephemeris
(:func:`to_inertial`): the instantaneous, pulsating rotating frame, so the
run starts on the orbit's real geometry. A run then propagates it with
real gravity (Earth, Sun and Moon point masses). A libration-point orbit
is unstable: without station keeping it leaves after about one revolution.

Units in the CR3BP functions are the normalised ones: the primaries'
distance is 1, their mean motion is 1, the larger primary is at
``(-mu, 0, 0)`` and the smaller one at ``(1 - mu, 0, 0)``. The Sun-Earth
system takes the Earth-Moon barycentre as its smaller primary.

This module needs only numpy; :func:`spice_states` reads the ephemeris
through Basilisk's SPICE when the caller has none.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

# GM values [m^3/s^2], as Basilisk's simIncludeGravBody gives them to the run's gravity bodies.
GM_SUN = 1.32712440018e20
GM_EARTH = 0.3986004415e15
GM_MOON = 4.902799e12

SYSTEMS = ("sun_earth", "earth_moon")
POINTS = ("L1", "L2", "L3", "L4", "L5")
COLLINEAR_POINTS = ("L1", "L2", "L3")
TRIANGULAR_POINTS = ("L4", "L5")
FAMILIES = ("halo", "lyapunov", "lissajous", "short_period")
#: The points each family exists at here (LP-15 to LP-17).
FAMILY_POINTS = {"halo": ("L1", "L2"), "lyapunov": ("L1", "L2", "L3"), "lissajous": ("L1", "L2"),
                 "short_period": ("L4", "L5")}
BRANCHES = ("north", "south")

SYSTEM_LABELS = {"sun_earth": "Sun-Earth", "earth_moon": "Earth-Moon"}
FAMILY_LABELS = {"halo": "Halo", "lyapunov": "Planar Lyapunov", "lissajous": "Lissajous",
                 "short_period": "Short-period planar"}
BRANCH_LABELS = {"north": "Northern", "south": "Southern"}
# The bodies each system's real dynamics needs as gravity bodies besides the Earth.
SYSTEM_BODIES = {"sun_earth": ("sun",), "earth_moon": ("moon",)}
# The mean primaries' distance [m], only for messages and ranges (the run uses the ephemeris).
MEAN_DISTANCE_M = {"sun_earth": 1.495978707e11, "earth_moon": 3.84400e8}


class LibrationError(ValueError):
    """No periodic orbit for these inputs (the message says why)."""


def mass_ratio(system: str) -> float:
    """CR3BP mass parameter mu = m2 / (m1 + m2)."""
    if system == "sun_earth":
        return (GM_EARTH + GM_MOON) / (GM_SUN + GM_EARTH + GM_MOON)
    if system == "earth_moon":
        return GM_MOON / (GM_EARTH + GM_MOON)
    raise LibrationError(f"unknown libration system {system!r}, use one of {SYSTEMS}")


def gamma(mu: float, point: str) -> float:
    """Distance from the smaller primary to L1 or L2, or from the larger primary to L3, in primaries'
    distances (the collinear quintics); 1 for L4 and L5 (an equilateral triangle with the primaries)."""
    if point not in POINTS:
        raise LibrationError(f"unknown libration point {point!r}, use one of {POINTS}")
    if point in TRIANGULAR_POINTS:
        return 1.0
    g = 1.0 - 7.0 * mu / 12.0 if point == "L3" else (mu / 3.0) ** (1.0 / 3.0)  # Szebehely's or Hill's guess
    for _ in range(50):
        if point == "L3":
            f = g**5 + (2 + mu) * g**4 + (1 + 2 * mu) * g**3 - (1 - mu) * g**2 - 2 * (1 - mu) * g - (1 - mu)
            df = 5 * g**4 + 4 * (2 + mu) * g**3 + 3 * (1 + 2 * mu) * g**2 - 2 * (1 - mu) * g - 2 * (1 - mu)
        elif point == "L1":
            f = g**5 - (3 - mu) * g**4 + (3 - 2 * mu) * g**3 - mu * g**2 + 2 * mu * g - mu
            df = 5 * g**4 - 4 * (3 - mu) * g**3 + 3 * (3 - 2 * mu) * g**2 - 2 * mu * g + 2 * mu
        else:
            f = g**5 + (3 - mu) * g**4 + (3 - 2 * mu) * g**3 - mu * g**2 - 2 * mu * g - mu
            df = 5 * g**4 + 4 * (3 - mu) * g**3 + 3 * (3 - 2 * mu) * g**2 - 2 * mu * g - 2 * mu
        step = f / df
        g -= step
        if abs(step) < 1e-15:
            break
    return g


def point_x(mu: float, point: str) -> float:
    """The libration point's x in the normalised barycentric rotating frame."""
    return point_position(mu, point)[0]


def point_position(mu: float, point: str) -> tuple[float, float]:
    """The libration point's (x, y) in the normalised barycentric rotating frame: L4 leads the smaller
    primary by 60 deg, L5 trails it."""
    if point in TRIANGULAR_POINTS:
        return 0.5 - mu, (1.0 if point == "L4" else -1.0) * math.sqrt(3.0) / 2.0
    g = gamma(mu, point)
    return {"L1": 1.0 - mu - g, "L2": 1.0 - mu + g, "L3": -mu - g}[point], 0.0


# ---------------------------------------------------------------- CR3BP dynamics

def _accel(x: float, y: float, z: float, vx: float, vy: float, mu: float):
    r1 = math.sqrt((x + mu) ** 2 + y * y + z * z)
    r2 = math.sqrt((x - 1 + mu) ** 2 + y * y + z * z)
    c1 = (1 - mu) / r1**3
    c2 = mu / r2**3
    ax = 2 * vy + x - c1 * (x + mu) - c2 * (x - 1 + mu)
    ay = -2 * vx + y - c1 * y - c2 * y
    az = -c1 * z - c2 * z
    return ax, ay, az, r1, r2


def _rhs(state: np.ndarray, mu: float, with_stm: bool) -> np.ndarray:
    x, y, z, vx, vy, vz = state[:6]
    ax, ay, az, r1, r2 = _accel(x, y, z, vx, vy, mu)
    if not with_stm:
        return np.array([vx, vy, vz, ax, ay, az])
    # The pseudo-potential's second derivatives for the variational equations.
    r1_3, r2_3 = r1**3, r2**3
    r1_5, r2_5 = r1_3 * r1 * r1, r2_3 * r2 * r2
    dx1, dx2 = x + mu, x - 1 + mu
    a = 1 - mu
    uxx = 1 - a / r1_3 - mu / r2_3 + 3 * a * dx1**2 / r1_5 + 3 * mu * dx2**2 / r2_5
    uyy = 1 - a / r1_3 - mu / r2_3 + 3 * a * y * y / r1_5 + 3 * mu * y * y / r2_5
    uzz = -a / r1_3 - mu / r2_3 + 3 * a * z * z / r1_5 + 3 * mu * z * z / r2_5
    uxy = 3 * a * dx1 * y / r1_5 + 3 * mu * dx2 * y / r2_5
    uxz = 3 * a * dx1 * z / r1_5 + 3 * mu * dx2 * z / r2_5
    uyz = 3 * a * y * z / r1_5 + 3 * mu * y * z / r2_5
    phi = state[6:].reshape(6, 6)
    out = np.empty(42)
    out[:6] = (vx, vy, vz, ax, ay, az)
    d = np.empty((6, 6))
    d[0:3] = phi[3:6]
    d[3] = uxx * phi[0] + uxy * phi[1] + uxz * phi[2] + 2 * phi[4]
    d[4] = uxy * phi[0] + uyy * phi[1] + uyz * phi[2] - 2 * phi[3]
    d[5] = uxz * phi[0] + uyz * phi[1] + uzz * phi[2]
    out[6:] = d.ravel()
    return out


# Dormand-Prince 5(4) coefficients (Dormand and Prince, 1980).
_C = (0.0, 1 / 5, 3 / 10, 4 / 5, 8 / 9, 1.0, 1.0)
_A = (
    (),
    (1 / 5,),
    (3 / 40, 9 / 40),
    (44 / 45, -56 / 15, 32 / 9),
    (19372 / 6561, -25360 / 2187, 64448 / 6561, -212 / 729),
    (9017 / 3168, -355 / 33, 46732 / 5247, 49 / 176, -5103 / 18656),
    (35 / 384, 0.0, 500 / 1113, 125 / 192, -2187 / 6784, 11 / 84),
)
_B = np.array((35 / 384, 0.0, 500 / 1113, 125 / 192, -2187 / 6784, 11 / 84, 0.0))
_E = _B - np.array((5179 / 57600, 0.0, 7571 / 16695, 393 / 640, -92097 / 339200, 187 / 2100, 1 / 40))


def _step(state, h, mu, with_stm, k1):
    ks = [k1]
    for i in range(1, 7):
        y = state + h * sum(a * k for a, k in zip(_A[i], ks) if a != 0.0)
        ks.append(_rhs(y, mu, with_stm))
    new = state + h * sum(b * k for b, k in zip(_B, ks) if b != 0.0)
    err_vec = h * sum(e * k for e, k in zip(_E, ks) if e != 0.0)
    return new, err_vec, ks[6]


def propagate(state0, t_end: float, mu: float, *, with_stm: bool = False, stop_at_y_crossing: bool = False,
              extremes_of: int | None = None, rtol: float = 1e-12, atol: float = 1e-13, max_steps: int = 200_000):
    """Propagate a CR3BP state (6 values, or 42 with the flattened STM) over ``t_end`` (> 0).

    With ``stop_at_y_crossing`` it stops at the first crossing of y = 0
    after the start (Newton refinement on the crossing time). Returns
    ``(t, state)``. With ``extremes_of`` (a position index 0-2) it returns
    ``(t, state, values)`` instead, ``values`` that coordinate at each of
    its extremes on the way (where its rate changes sign).
    """
    extremes: list = []
    state = np.array(state0, dtype=float)
    if with_stm and state.size == 6:
        state = np.concatenate([state, np.eye(6).ravel()])
    t = 0.0
    h = min(1e-3, t_end)
    k1 = _rhs(state, mu, with_stm)
    for _ in range(max_steps):
        if t >= t_end:
            return (t, state) if extremes_of is None else (t, state, extremes)
        h = min(h, t_end - t)
        new, err_vec, k7 = _step(state, h, mu, with_stm, k1)
        scale = atol + rtol * np.maximum(np.abs(state[:6]), np.abs(new[:6]))
        err = float(np.sqrt(np.mean((err_vec[:6] / scale) ** 2)))
        if err <= 1.0:
            if stop_at_y_crossing and state[1] * new[1] < 0.0:
                return _refine_crossing(t, state, new, h, mu, with_stm)
            if extremes_of is not None and state[extremes_of + 3] * new[extremes_of + 3] < 0.0:
                extremes.append(_refine_crossing(t, state, new, h, mu, with_stm, extremes_of + 3)[1][extremes_of])
            t += h
            state, k1 = new, k7
        h *= min(5.0, max(0.2, 0.9 * (1.0 / max(err, 1e-30)) ** 0.2))
    raise LibrationError("the propagation took too many steps")


def _refine_crossing(t, state, new, h, mu, with_stm, index: int = 1):
    """The state where component ``index`` (default y) is 0 between ``state`` and ``new`` (one step
    ``h`` apart): Newton on the time."""
    dt = h * state[index] / (state[index] - new[index])
    for _ in range(20):
        y_state = _fixed(state, dt, mu, with_stm)
        rate = _rhs(y_state[:6], mu, False)[index]
        correction = y_state[index] / rate
        dt -= correction
        if abs(correction) < 1e-15:
            break
    return t + dt, _fixed(state, dt, mu, with_stm)


def _fixed(state, dt, mu, with_stm, steps: int = 4):
    """A short propagation over ``dt`` (less than one accepted step) in fixed Dormand-Prince steps."""
    s = np.array(state, dtype=float)
    h = dt / steps
    for _ in range(steps):
        s = _step(s, h, mu, with_stm, _rhs(s, mu, with_stm))[0]
    return s


def jacobi_constant(state, mu: float) -> float:
    x, y, z, vx, vy, vz = state[:6]
    r1 = math.sqrt((x + mu) ** 2 + y * y + z * z)
    r2 = math.sqrt((x - 1 + mu) ** 2 + y * y + z * z)
    return x * x + y * y + 2 * (1 - mu) / r1 + 2 * mu / r2 - (vx * vx + vy * vy + vz * vz)


# ---------------------------------------------------------------- first guesses

def _richardson_coefficients(mu: float, point: str) -> dict:
    """Richardson's (1980) third-order coefficients, in the frame centred on the point, unit gamma."""
    g = gamma(mu, point)

    def c(n):
        if point == "L1":
            return (mu + (-1) ** n * (1 - mu) * g ** (n + 1) / (1 - g) ** (n + 1)) / g**3
        if point == "L3":
            return (1 - mu + mu * g ** (n + 1) / (1 + g) ** (n + 1)) / g**3
        return ((-1) ** n * (mu + (1 - mu) * g ** (n + 1) / (1 + g) ** (n + 1))) / g**3

    c2, c3, c4 = c(2), c(3), c(4)
    lam = math.sqrt((2 - c2 + math.sqrt((c2 - 2) ** 2 + 4 * (c2 - 1) * (1 + 2 * c2))) / 2)
    k = (lam**2 + 1 + 2 * c2) / (2 * lam)
    delta = lam**2 - c2
    d1 = 3 * lam**2 / k * (k * (6 * lam**2 - 1) - 2 * lam)
    d2 = 8 * lam**2 / k * (k * (11 * lam**2 - 1) - 2 * lam)
    a21 = 3 * c3 * (k**2 - 2) / (4 * (1 + 2 * c2))
    a22 = 3 * c3 / (4 * (1 + 2 * c2))
    a23 = -3 * c3 * lam / (4 * k * d1) * (3 * k**3 * lam - 6 * k * (k - lam) + 4)
    a24 = -3 * c3 * lam / (4 * k * d1) * (2 + 3 * k * lam)
    b21 = -3 * c3 * lam / (2 * d1) * (3 * k * lam - 4)
    b22 = 3 * c3 * lam / d1
    d21 = -c3 / (2 * lam**2)
    a31 = (-9 * lam / (4 * d2) * (4 * c3 * (k * a23 - b21) + k * c4 * (4 + k**2))
           + (9 * lam**2 + 1 - c2) / (2 * d2) * (3 * c3 * (2 * a23 - k * b21) + c4 * (2 + 3 * k**2)))
    a32 = -1 / d2 * (9 * lam / 4 * (4 * c3 * (k * a24 - b22) + k * c4)
                     + 1.5 * (9 * lam**2 + 1 - c2) * (c3 * (k * b22 + d21 - 2 * a24) - c4))
    b31 = 3 / (8 * d2) * (8 * lam * (3 * c3 * (k * b21 - 2 * a23) - c4 * (2 + 3 * k**2))
                          + (9 * lam**2 + 1 + 2 * c2) * (4 * c3 * (k * a23 - b21) + k * c4 * (4 + k**2)))
    b32 = 1 / d2 * (9 * lam * (c3 * (k * b22 + d21 - 2 * a24) - c4)
                    + 3 / 8 * (9 * lam**2 + 1 + 2 * c2) * (4 * c3 * (k * a24 - b22) + k * c4))
    d31 = 3 / (64 * lam**2) * (4 * c3 * a24 + c4)
    d32 = 3 / (64 * lam**2) * (4 * c3 * (a23 - d21) + c4 * (4 + k**2))
    s_den = 2 * lam * (lam * (1 + k**2) - 2 * k)
    s1 = (1.5 * c3 * (2 * a21 * (k**2 - 2) - a23 * (k**2 + 2) - 2 * k * b21)
          - 3 / 8 * c4 * (3 * k**4 - 8 * k**2 + 8)) / s_den
    s2 = (1.5 * c3 * (2 * a22 * (k**2 - 2) + a24 * (k**2 + 2) + 2 * k * b22 + 5 * d21)
          + 3 / 8 * c4 * (12 - k**2)) / s_den
    a1 = -1.5 * c3 * (2 * a21 + a23 + 5 * d21) - 3 / 8 * c4 * (12 - k**2)
    a2 = 1.5 * c3 * (a24 - 2 * a22) + 9 / 8 * c4
    l1 = a1 + 2 * lam**2 * s1
    l2 = a2 + 2 * lam**2 * s2
    return dict(gamma=g, c2=c2, lam=lam, k=k, delta=delta, a21=a21, a22=a22, a23=a23, a24=a24, b21=b21,
                b22=b22, d21=d21, a31=a31, a32=a32, b31=b31, b32=b32, d31=d31, d32=d32, s1=s1, s2=s2, l1=l1, l2=l2)


def _series_state(mu, point, ax_n, az_n, north, tau1=0.0):
    """Richardson's third-order series for in-plane amplitude ``ax_n`` and out-of-plane ``az_n`` (unit
    gamma): the halo when they meet his amplitude constraint, the planar Lyapunov orbit when ``az_n`` is 0."""
    q = _richardson_coefficients(mu, point)
    lam, k = q["lam"], q["k"]
    nu = 1 + q["s1"] * ax_n**2 + q["s2"] * az_n**2
    dm = 1.0 if north else -1.0
    a23_t = q["a23"] * ax_n**2 - q["a24"] * az_n**2
    a3_t = q["a31"] * ax_n**3 - q["a32"] * ax_n * az_n**2
    b2_t = q["b21"] * ax_n**2 - q["b22"] * az_n**2
    b3_t = q["b31"] * ax_n**3 - q["b32"] * ax_n * az_n**2
    d3_t = q["d32"] * az_n * ax_n**2 - q["d31"] * az_n**3
    c1, c2, c3 = math.cos(tau1), math.cos(2 * tau1), math.cos(3 * tau1)
    s1, s2, s3 = math.sin(tau1), math.sin(2 * tau1), math.sin(3 * tau1)
    x = q["a21"] * ax_n**2 + q["a22"] * az_n**2 - ax_n * c1 + a23_t * c2 + a3_t * c3
    y = k * ax_n * s1 + b2_t * s2 + b3_t * s3
    z = dm * (az_n * c1 + q["d21"] * ax_n * az_n * (c2 - 3) + d3_t * c3)
    w = lam * nu
    vx = w * (ax_n * s1 - 2 * a23_t * s2 - 3 * a3_t * s3)
    vy = w * (k * ax_n * c1 + 2 * b2_t * c2 + 3 * b3_t * c3)
    vz = -w * dm * (az_n * s1 + 2 * q["d21"] * ax_n * az_n * s2 + 3 * d3_t * s3)
    return _from_point_frame(mu, point, q["gamma"], (x, y, z, vx, vy, vz)), 2 * math.pi / w


def richardson_halo(mu: float, point: str, az: float, north: bool, tau1: float = 0.0):
    """Richardson's third-order halo state (normalised barycentric rotating frame) and period.

    ``az`` is the out-of-plane amplitude in primaries' distances. Raises
    :class:`LibrationError` when no halo of that amplitude exists at third order.
    """
    q = _richardson_coefficients(mu, point)
    az_n = az / q["gamma"]
    ax2 = -(q["l2"] * az_n**2 + q["delta"]) / q["l1"]
    if ax2 <= 0:
        raise LibrationError("no halo orbit of this amplitude near the point")
    return _series_state(mu, point, math.sqrt(ax2), az_n, north, tau1)


def linear_lyapunov(mu: float, point: str, ax: float):
    """The series' planar Lyapunov state at the x-axis crossing nearer the larger primary, and its period
    (``ax`` in primaries' distances)."""
    return _series_state(mu, point, ax / gamma(mu, point), 0.0, True)


def _from_point_frame(mu, point, g, s):
    """Richardson's frame (origin at the point, unit gamma, axes parallel to the barycentric ones; the
    tests check this against the dynamics) to the barycentric rotating frame."""
    x, y, z, vx, vy, vz = s
    return np.array([point_x(mu, point) + g * x, g * y, g * z, g * vx, g * vy, g * vz])


# ---------------------------------------------------------------- differential correction

_TOLERANCE = 1e-11  # [-] crossing velocity components, normalised
_MAX_ITERATIONS = 40


def _half_orbit(s0, mu):
    t_half, sf = propagate(s0, 20.0, mu, with_stm=True, stop_at_y_crossing=True)
    return t_half, sf[:6], sf[6:].reshape(6, 6)


def correct(s0, mu: float, planar: bool):
    """Howell's differential correction: the start state on the x-z plane (y = vx = vz = 0) that crosses
    the plane again at right angles. A halo keeps z0 and changes x0 and vy0; a planar orbit keeps x0 and
    changes vy0. Returns ``(state0, half period)``."""
    s = np.array(s0[:6], dtype=float)
    s[1] = s[3] = s[5] = 0.0
    if planar:
        s[2] = 0.0
    for _ in range(_MAX_ITERATIONS):
        t_half, sf, phi = _half_orbit(s, mu)
        ax, ay, az, _, _ = _accel(sf[0], sf[1], sf[2], sf[3], sf[4], mu)
        vy = sf[4]
        if planar:
            if abs(sf[3]) < _TOLERANCE:
                return s, t_half
            m = phi[3, 4] - ax / vy * phi[1, 4]
            s[4] -= sf[3] / m
        else:
            if max(abs(sf[3]), abs(sf[5])) < _TOLERANCE:
                return s, t_half
            m = np.array([[phi[3, 0], phi[3, 4]], [phi[5, 0], phi[5, 4]]]) \
                - np.outer([ax, az], [phi[1, 0], phi[1, 4]]) / vy
            dx0, dvy0 = np.linalg.solve(m, [-sf[3], -sf[5]])
            s[0] += dx0
            s[4] += dvy0
        if not np.all(np.isfinite(s)):
            break
    raise LibrationError("the differential correction did not converge: no periodic orbit found for this "
                         "amplitude; try a smaller one")


def _amplitude(s0, sh, t_half, mu, planar, xl):
    """Largest |x - x_L| (planar) or |z| (halo) on the orbit: at the two plane crossings or at an extreme
    between them (the orbit is symmetric about the x-z plane, so half of it is enough)."""
    index = 0 if planar else 2
    offset = xl if planar else 0.0
    _, _, values = propagate(s0, t_half, mu, extremes_of=index)
    return max(abs(v - offset) for v in [s0[index], sh[index], *values])


def _half_state(s0, mu):
    return propagate(s0, 20.0, mu, stop_at_y_crossing=True)


@dataclass(frozen=True)
class PeriodicOrbit:
    """A periodic libration-point orbit of the CR3BP (normalised units)."""

    system: str
    point: str
    family: str
    branch: str
    mu: float
    state0: tuple  # phase 0: the x-z plane crossing farther from the smaller primary
    period: float
    x_amplitude: float  # largest |x - x_L| on the orbit
    y_amplitude: float  # largest |y|
    z_amplitude: float  # largest |z|
    jacobi: float
    stability_index: float  # (|lambda_max| + 1/|lambda_max|) / 2 of the monodromy matrix; 1 = stable

    def state_at(self, phase_deg: float) -> np.ndarray:
        """Normalised rotating state at ``phase_deg`` of one period after phase 0."""
        fraction = (phase_deg % 360.0) / 360.0
        if fraction == 0.0:
            return np.array(self.state0)
        return propagate(self.state0, fraction * self.period, self.mu)[1][:6]

    def sample(self, n: int = 361) -> np.ndarray:
        """``n`` states over one period (n x 6), for plots."""
        out = [np.array(self.state0)]
        state = np.array(self.state0)
        dt = self.period / (n - 1)
        for _ in range(n - 1):
            state = propagate(state, dt, self.mu)[1][:6]
            out.append(state)
        return np.array(out)

    def length_unit_m(self) -> float:
        return MEAN_DISTANCE_M[self.system]

    def time_unit_s(self) -> float:
        """1 / mean motion of the primaries at their mean distance [s]."""
        gm = (GM_SUN + GM_EARTH + GM_MOON) if self.system == "sun_earth" else (GM_EARTH + GM_MOON)
        return math.sqrt(MEAN_DISTANCE_M[self.system] ** 3 / gm)


def periodic_orbit(system: str, point: str, family: str, amplitude_km: float, branch: str = "north") \
        -> PeriodicOrbit:
    """The periodic orbit whose largest out-of-plane (halo) or in-plane x (Lyapunov) distance from the
    libration point is ``amplitude_km``, at the primaries' mean distance. Cached: the same inputs give
    the same orbit without a new computation."""
    return _periodic_orbit(system, point, family, float(amplitude_km), branch if family == "halo" else "north")


_CACHE: dict = {}


def _periodic_orbit(system, point, family, amplitude_km, branch):
    key = (system, point, family, round(amplitude_km, 6), branch)
    if key not in _CACHE:
        if len(_CACHE) > 64:
            _CACHE.clear()
        _check_family(point, family)
        if family == "lissajous":
            raise LibrationError("a Lissajous orbit is not periodic: use lissajous_orbit()")
        maker = _Triangular(system, point) if family == "short_period" else _Family(system, point, family)
        _CACHE[key] = maker.orbit(amplitude_km, branch)
    return _CACHE[key]


def _check_family(point: str, family: str) -> None:
    if family not in FAMILIES:
        raise LibrationError(f"unknown orbit family {family!r}, use one of {FAMILIES}")
    if point not in POINTS:
        raise LibrationError(f"unknown libration point {point!r}, use one of {POINTS}")
    if point not in FAMILY_POINTS[family]:
        raise LibrationError(f"{point} has no {FAMILY_LABELS[family].lower()} orbits here; use "
                             f"{' or '.join(f for f in FAMILIES if point in FAMILY_POINTS[f])}")


class _Family:
    """The halo or planar Lyapunov family of one point: corrects orbits along it (LP-3)."""

    def __init__(self, system: str, point: str, family: str):
        if family not in FAMILIES:
            raise LibrationError(f"unknown orbit family {family!r}, use one of {FAMILIES}")
        self.system, self.point, self.family = system, point, family
        self.mu = mass_ratio(system)
        self.g = gamma(self.mu, point)
        self.xl = point_x(self.mu, point)
        self.planar = family == "lyapunov"

    def orbit(self, amplitude_km: float, branch: str) -> PeriodicOrbit:
        if branch not in BRANCHES:
            raise LibrationError(f"unknown halo branch {branch!r}, use one of {BRANCHES}")
        if not (math.isfinite(amplitude_km) and amplitude_km > 0.0):
            raise LibrationError("the amplitude must be a number greater than 0 km")
        target = amplitude_km * 1000.0 / MEAN_DISTANCE_M[self.system]  # [-]
        if target > 0.9 * self.g:
            smaller = "Earth" if self.system == "sun_earth" else "Moon"
            raise LibrationError(f"the amplitude must be less than {0.9 * self.g * MEAN_DISTANCE_M[self.system] / 1e3:,.0f}"
                                 f" km (0.9 x the distance from the {smaller} to {self.point})")
        s0, t_half, sh = self._continue_to(target)
        return self._finish(s0, t_half, sh, branch)

    def _solve(self, parameter, guess, t_guess):
        """The corrected orbit whose free start coordinate (x0 - x_L, or z0) is ``parameter``."""
        s = np.array(guess, dtype=float)
        s[0 if self.planar else 2] = (self.xl if self.planar else 0.0) + parameter
        s0, t_half = correct(s, self.mu, self.planar)
        if abs(t_half - t_guess) > 0.2 * t_guess:
            raise LibrationError("the correction jumped to another family of orbits")
        sh = _half_state(s0, self.mu)[1]
        return s0, t_half, sh, _amplitude(s0, sh, t_half, self.mu, self.planar, self.xl)

    @staticmethod
    def _between(p, known):
        """The start state and half period for parameter ``p``, linear in the two latest solutions."""
        if len(known) == 1:
            return known[0][1], known[0][2]
        (p1, s1, t1), (p2, s2, t2) = known[-2], known[-1]
        w = (p - p2) / (p1 - p2) if p1 != p2 else 0.0
        return s2 + w * (s1 - s2), t2 + w * (t1 - t2)

    def _match(self, amplitude, known, p_first):
        """Secant iteration on the start parameter for one amplitude. ``known``: solved (parameter,
        state, half period), the latest last. Returns ((parameter, state, half period), half state, amp)."""
        known = list(known)
        p_a = p_first
        s0, t_half, sh, last_amp = self._solve(p_a, *self._between(p_a, known))
        known.append((p_a, s0, t_half))
        p_b = p_a * amplitude / last_amp
        for _ in range(30):
            if abs(last_amp - amplitude) <= 1e-9 * self.g:
                return known[-1], sh, last_amp
            s0_b, t_half_b, sh, amp_b = self._solve(p_b, *self._between(p_b, known))
            known.append((p_b, s0_b, t_half_b))
            if amp_b == last_amp:
                break
            p_a, p_b, last_amp = p_b, p_b + (amplitude - amp_b) * (p_b - p_a) / (amp_b - last_amp), amp_b
        raise LibrationError("no periodic orbit found for this amplitude")

    def _first(self, amplitude):
        """The series' guess for a small orbit and its free start coordinate."""
        if self.planar:
            guess, period = linear_lyapunov(self.mu, self.point, amplitude)
            return guess, period, guess[0] - self.xl
        try:
            guess, period = richardson_halo(self.mu, self.point, amplitude, True)
        except LibrationError:
            raise LibrationError("no halo orbit of this amplitude near the point") from None
        return guess, period, guess[2]

    def _continue_to(self, target):
        """Natural-parameter continuation from a small orbit, where the series is a good guess, up to the
        amplitude asked for. Returns (start state, half period, half-period state)."""
        amplitude = min(target, 0.1 * self.g)
        guess, period, parameter = self._first(amplitude)
        (p, s0, t_half), sh, amp = self._match(amplitude, [(parameter, np.array(guess), period / 2)], parameter)
        solved, amps = [(p, s0, t_half)], [amp]
        step = 0.05 * self.g
        while amp < target - 1e-9 * self.g:
            next_amplitude = min(target, amp + step)
            slope = (p - solved[-2][0]) / (amp - amps[-2]) if len(solved) > 1 else p / amp
            try:
                (p, s0, t_half), sh, amp = self._match(next_amplitude, solved[-2:], p + (next_amplitude - amp) * slope)
            except (LibrationError, np.linalg.LinAlgError):
                step /= 2.0
                if step < 1e-4 * self.g:
                    raise LibrationError("no periodic orbit found for this amplitude; try a smaller one") from None
                continue
            solved.append((p, s0, t_half))
            amps.append(amp)
        return s0, t_half, sh

    def _finish(self, s0, t_half, sh, branch) -> PeriodicOrbit:
        """Phase 0 at the crossing farther from the smaller primary, on the branch asked for, with the
        orbit's period, extents, Jacobi constant and stability index."""
        mu = self.mu

        def distance(state):
            return math.dist(state[:3], (1 - mu, 0.0, 0.0))

        start = np.array((s0 if distance(s0) >= distance(sh) else sh)[:6])
        start[1] = start[3] = start[5] = 0.0  # on the x-z plane, crossing it at right angles (to the tolerance)
        largest_z = s0[2] if abs(s0[2]) >= abs(sh[2]) else sh[2]
        if not self.planar and (largest_z > 0) != (branch == "north"):  # northern: the largest |z| has z > 0
            start[2], start[5] = -start[2], -start[5]
        period = 2.0 * t_half
        _, end = propagate(start, period, mu, with_stm=True)
        largest = float(np.max(np.abs(np.linalg.eigvals(end[6:].reshape(6, 6)))))
        extents = []
        for index, offset in ((0, self.xl), (1, 0.0), (2, 0.0)):
            values = propagate(start, period, mu, extremes_of=index)[2]
            extents.append(float(max(abs(v - offset) for v in [start[index], *values])))
        return PeriodicOrbit(
            system=self.system, point=self.point, family=self.family, branch=branch, mu=mu,
            state0=tuple(float(v) for v in start), period=period, x_amplitude=extents[0], y_amplitude=extents[1],
            z_amplitude=extents[2], jacobi=jacobi_constant(start, mu), stability_index=0.5 * (largest + 1.0 / largest))


class _Triangular:
    """The short-period planar family around L4 or L5 (LP-16): the linear mode of the larger frequency,
    then a Gauss-Newton correction of the periodicity; a secant iteration on the mode's size matches
    the amplitude, the largest distance from the point."""

    def __init__(self, system: str, point: str):
        self.system, self.point = system, point
        self.mu = mass_ratio(system)
        self.xl, self.yl = point_position(self.mu, point)
        sign = 1.0 if point == "L4" else -1.0
        uxy = sign * 3.0 * math.sqrt(3.0) / 4.0 * (1.0 - 2.0 * self.mu)
        linear = np.array([[0, 0, 1, 0], [0, 0, 0, 1], [0.75, uxy, 0, 2], [uxy, 2.25, -2, 0]], dtype=float)
        values, vectors = np.linalg.eig(linear)
        index = max((i for i in range(4) if values[i].imag > 0), key=lambda i: values[i].imag)
        mode = vectors[:, index]
        mode = mode * np.exp(-1j * np.angle(mode[0]))  # x real: the start is the mode's real part
        self.mode = (mode / np.linalg.norm(mode[:2])).real
        self.frequency = float(values[index].imag)

    def _start(self, size: float) -> np.ndarray:
        m = self.mode
        return np.array([self.xl + size * m[0], self.yl + size * m[1], 0.0, size * m[2], size * m[3], 0.0])

    def _correct(self, state, period):
        """(state, period) with the start position kept and its velocity and the period changed so that
        the orbit closes (least squares: the Jacobi constant makes one condition redundant)."""
        s = np.array(state, dtype=float)
        rows = [0, 1, 3, 4]
        for _ in range(_MAX_ITERATIONS):
            _, end = propagate(s, period, self.mu, with_stm=True)
            sf, phi = end[:6], end[6:].reshape(6, 6)
            miss = sf[rows] - s[rows]
            if np.max(np.abs(miss)) < _TOLERANCE:
                return s, period
            ax, ay, _, _, _ = _accel(sf[0], sf[1], sf[2], sf[3], sf[4], self.mu)
            jac = np.column_stack([phi[rows, 3] - (0, 0, 1, 0), phi[rows, 4] - (0, 0, 0, 1),
                                   (sf[3], sf[4], ax, ay)])
            d_vx, d_vy, d_t = np.linalg.lstsq(jac, -miss, rcond=None)[0]
            s[3] += d_vx
            s[4] += d_vy
            period += d_t
            if not (np.all(np.isfinite(s)) and 0.5 < period * self.frequency / (2 * math.pi) < 2.0):
                break
        raise LibrationError("the correction did not converge: no short-period orbit found for this amplitude; "
                             "try a smaller one")

    def _solve(self, size, period_guess):
        s0, period = self._correct(self._start(size), period_guess)
        samples = _samples(s0, period, self.mu, 181)
        distance = np.hypot(samples[:, 0] - self.xl, samples[:, 1] - self.yl)
        return s0, period, samples, float(distance.max())

    def orbit(self, amplitude_km: float, branch: str = "north") -> PeriodicOrbit:
        if not (math.isfinite(amplitude_km) and amplitude_km > 0.0):
            raise LibrationError("the amplitude must be a number greater than 0 km")
        target = amplitude_km * 1000.0 / MEAN_DISTANCE_M[self.system]  # [-]
        if target > TRIANGULAR_MAX_AMPLITUDE:
            raise LibrationError(f"the amplitude must be at most "
                                 f"{TRIANGULAR_MAX_AMPLITUDE * MEAN_DISTANCE_M[self.system] / 1e3:,.0f} km")
        period = 2.0 * math.pi / self.frequency
        size, (s0, period, samples, amplitude) = target, self._solve(target, period)
        previous = None
        for _ in range(30):
            if abs(amplitude - target) <= 1e-9:
                break
            new_size = size * target / amplitude if previous is None else \
                size + (target - amplitude) * (size - previous[0]) / (amplitude - previous[1])
            previous = (size, amplitude)
            size = new_size
            s0, period, samples, amplitude = self._solve(size, period)
        else:
            raise LibrationError("no short-period orbit found for this amplitude")
        far = int(np.argmax(np.hypot(samples[:, 0] - self.xl, samples[:, 1] - self.yl)))
        start = propagate(s0, far * period / (len(samples) - 1), self.mu)[1][:6] if far else s0
        _, end = propagate(start, period, self.mu, with_stm=True)
        largest = float(np.max(np.abs(np.linalg.eigvals(end[6:].reshape(6, 6)))))
        return PeriodicOrbit(
            system=self.system, point=self.point, family="short_period", branch="north", mu=self.mu,
            state0=tuple(float(v) for v in start), period=period,
            x_amplitude=float(np.max(np.abs(samples[:, 0] - self.xl))),
            y_amplitude=float(np.max(np.abs(samples[:, 1] - self.yl))), z_amplitude=0.0,
            jacobi=jacobi_constant(start, self.mu), stability_index=0.5 * (largest + 1.0 / largest))


#: [-] the largest short-period amplitude around L4 and L5, in primaries' distances (LP-16).
TRIANGULAR_MAX_AMPLITUDE = 0.05


def _samples(s0, duration, mu, n):
    """``n`` states over ``duration`` from ``s0`` (n x 6)."""
    out = [np.array(s0[:6], dtype=float)]
    state = out[0]
    dt = duration / (n - 1)
    for _ in range(n - 1):
        state = propagate(state, dt, mu)[1][:6]
        out.append(state)
    return np.array(out)


LISSAJOUS_REVOLUTIONS = 4  # in-plane revolutions the multiple shooting makes continuous (LP-17)
_PATCHES_PER_REVOLUTION = 4


@dataclass(frozen=True)
class LissajousOrbit:
    """A Lissajous orbit of the CR3BP (normalised units), continuous over :data:`LISSAJOUS_REVOLUTIONS`
    in-plane revolutions (LP-17)."""

    system: str
    point: str
    mu: float
    state0: tuple  # at the phases asked for
    period: float  # the in-plane period of the linear solution
    vertical_period: float  # the out-of-plane period of the linear solution
    span: float  # the corrected duration
    x_amplitude: float  # largest |x - x_L| over the span
    y_amplitude: float  # largest |y|
    z_amplitude: float  # largest |z|
    patches: tuple = ()  # the corrected states, one every quarter in-plane period
    family: str = "lissajous"

    def sample(self, per_patch: int = 9) -> np.ndarray:
        """States over the corrected span (n x 6), for plots."""
        step = self.period / _PATCHES_PER_REVOLUTION
        rows = [_samples(np.array(state), step, self.mu, per_patch)[:-1] for state in self.patches[:-1]]
        return np.vstack([*rows, np.array(self.patches[-1:])])

    def length_unit_m(self) -> float:
        return MEAN_DISTANCE_M[self.system]

    def time_unit_s(self) -> float:
        gm = (GM_SUN + GM_EARTH + GM_MOON) if self.system == "sun_earth" else (GM_EARTH + GM_MOON)
        return math.sqrt(MEAN_DISTANCE_M[self.system] ** 3 / gm)

    def state_at(self, phase_deg: float = 0.0) -> np.ndarray:
        """The start state (the phases are the orbit's own: ``phase_deg`` is not used)."""
        return np.array(self.state0)


_LISSAJOUS_CACHE: dict = {}


def lissajous_orbit(system: str, point: str, y_amplitude_km: float, z_amplitude_km: float,
                    phase_deg: float = 0.0, z_phase_deg: float = 0.0) -> LissajousOrbit:
    """The Lissajous orbit around ``point`` with in-plane amplitude ``y_amplitude_km`` (along y) and
    out-of-plane amplitude ``z_amplitude_km``, at in-plane phase ``phase_deg`` and out-of-plane phase
    ``z_phase_deg`` of the linear solution at the start (LP-17). Cached."""
    key = (system, point, round(float(y_amplitude_km), 6), round(float(z_amplitude_km), 6),
           round(float(phase_deg) % 360.0, 9), round(float(z_phase_deg) % 360.0, 9))
    if key not in _LISSAJOUS_CACHE:
        if len(_LISSAJOUS_CACHE) > 32:
            _LISSAJOUS_CACHE.clear()
        _LISSAJOUS_CACHE[key] = _lissajous(system, point, *key[2:])
    return _LISSAJOUS_CACHE[key]


def _lissajous(system, point, ay_km, az_km, phase_deg, z_phase_deg) -> LissajousOrbit:
    _check_family(point, "lissajous")
    mu = mass_ratio(system)
    q = _richardson_coefficients(mu, point)
    xl, unit = point_x(mu, point), MEAN_DISTANCE_M[system]
    for name, value in (("in-plane", ay_km), ("out-of-plane", az_km)):
        if not (math.isfinite(value) and value > 0.0):
            raise LibrationError(f"the {name} amplitude must be a number greater than 0 km")
        if value * 1000.0 / unit > 0.9 * q["gamma"]:
            raise LibrationError(f"the {name} amplitude must be less than {0.9 * q['gamma'] * unit / 1e3:,.0f} km")
    lam, k, nu = q["lam"], q["k"], math.sqrt(q["c2"])
    ay, az = ay_km * 1000.0 / unit, az_km * 1000.0 / unit
    ax = ay / k
    phi, psi = math.radians(phase_deg), math.radians(z_phase_deg)

    def linear(t):
        a, b = lam * t + phi, nu * t + psi
        return np.array([xl - ax * math.cos(a), k * ax * math.sin(a), az * math.cos(b),
                         ax * lam * math.sin(a), k * ax * lam * math.cos(a), -az * nu * math.sin(b)])

    period = 2.0 * math.pi / lam
    step = period / _PATCHES_PER_REVOLUTION
    count = LISSAJOUS_REVOLUTIONS * _PATCHES_PER_REVOLUTION + 1
    patches = np.array([linear(i * step) for i in range(count)])
    converged = False
    for _ in range(_MAX_ITERATIONS):
        misses, blocks = [], []
        for i in range(count - 1):
            _, end = propagate(patches[i], step, mu, with_stm=True)
            misses.append(end[:6] - patches[i + 1])
            blocks.append(end[6:].reshape(6, 6))
        miss = np.concatenate(misses)
        if np.max(np.abs(miss)) < 1e-10:
            converged = True
            break
        jac = np.zeros((6 * (count - 1), 6 * count))
        for i, block in enumerate(blocks):
            jac[6 * i:6 * i + 6, 6 * i:6 * i + 6] = block
            jac[6 * i:6 * i + 6, 6 * i + 6:6 * i + 12] = -np.eye(6)
        patches = patches + np.linalg.lstsq(jac, -miss, rcond=None)[0].reshape(count, 6)
        if not np.all(np.isfinite(patches)):
            break
    if not converged:
        raise LibrationError("the multiple shooting did not converge: no Lissajous orbit found for these "
                             "amplitudes; try smaller ones")
    samples = np.vstack([_samples(patches[i], step, mu, 9) for i in range(count - 1)])
    return LissajousOrbit(system=system, point=point, mu=mu, state0=tuple(float(v) for v in patches[0]),
                          period=period, vertical_period=2.0 * math.pi / nu, span=step * (count - 1),
                          x_amplitude=float(np.max(np.abs(samples[:, 0] - xl))),
                          y_amplitude=float(np.max(np.abs(samples[:, 1]))),
                          z_amplitude=float(np.max(np.abs(samples[:, 2]))),
                          patches=tuple(tuple(float(v) for v in row) for row in patches))


def orbit_of(orbit_ic):
    """The CR3BP orbit of an OrbitIC of type libration_point: a :class:`PeriodicOrbit`, or a
    :class:`LissajousOrbit` (whose ``libration_amplitude_km`` is the out-of-plane amplitude)."""
    if orbit_ic.libration_family == "lissajous":
        return lissajous_orbit(str(orbit_ic.libration_system), str(orbit_ic.libration_point),
                               float(orbit_ic.libration_y_amplitude_km or 0.0),
                               float(orbit_ic.libration_amplitude_km or 0.0), orbit_ic.libration_phase_deg,
                               orbit_ic.libration_z_phase_deg)
    return periodic_orbit(str(orbit_ic.libration_system), str(orbit_ic.libration_point),
                          str(orbit_ic.libration_family), float(orbit_ic.libration_amplitude_km or 0.0),
                          orbit_ic.libration_branch)


# ---------------------------------------------------------------- the real ephemeris

def system_primaries(system: str, sun_state, moon_state):
    """(larger, smaller) primary states [m, m/s] relative to the Earth from the Sun's and the Moon's
    states relative to the Earth (6 values or n x 6). The Sun-Earth system's smaller primary is the
    Earth-Moon barycentre."""
    moon = np.asarray(moon_state, dtype=float)
    if system == "sun_earth":
        return np.asarray(sun_state, dtype=float), moon * (GM_MOON / (GM_EARTH + GM_MOON))
    if system == "earth_moon":
        return np.zeros_like(moon), moon
    raise LibrationError(f"unknown libration system {system!r}, use one of {SYSTEMS}")


def _frame(larger, smaller):
    """The instantaneous rotating frame: axes (rows of C^T as columns of C), distance, its rate, angular
    rate and the barycentre's state."""
    r = smaller[..., :3] - larger[..., :3]
    v = smaller[..., 3:] - larger[..., 3:]
    dist = np.linalg.norm(r, axis=-1)
    x_hat = r / dist[..., None]
    h = np.cross(r, v)
    z_hat = h / np.linalg.norm(h, axis=-1)[..., None]
    y_hat = np.cross(z_hat, x_hat)
    omega = np.linalg.norm(h, axis=-1) / dist**2
    dist_rate = np.sum(r * v, axis=-1) / dist
    return np.stack([x_hat, y_hat, z_hat], axis=-1), dist, dist_rate, omega


def to_inertial(state_rot, mu: float, larger, smaller) -> tuple[np.ndarray, np.ndarray]:
    """A normalised rotating state to (r, v) [m, m/s] relative to the Earth in the inertial frame of the
    primaries' states (EME2000), in the instantaneous pulsating rotating frame."""
    larger = np.asarray(larger, dtype=float)
    smaller = np.asarray(smaller, dtype=float)
    c, dist, dist_rate, omega = _frame(larger, smaller)
    rho = np.asarray(state_rot[:3], dtype=float)
    rho_dot = np.asarray(state_rot[3:6], dtype=float)
    bary = larger + mu * (smaller - larger)
    r = bary[:3] + dist * (c @ rho)
    v = bary[3:] + dist_rate * (c @ rho) + dist * omega * (c @ (rho_dot + np.cross([0.0, 0.0, 1.0], rho)))
    return r, v


def to_rotating(r_m, v_mps, mu: float, larger, smaller) -> np.ndarray:
    """The inverse of :func:`to_inertial`: (r, v) [m, m/s] relative to the Earth in EME2000 to the
    normalised rotating state (6 values) in the instantaneous pulsating rotating frame of the primaries'
    states ``larger`` and ``smaller`` (6 values each, relative to the Earth)."""
    larger = np.asarray(larger, dtype=float)
    smaller = np.asarray(smaller, dtype=float)
    c, dist, dist_rate, omega = _frame(larger, smaller)
    bary = larger + mu * (smaller - larger)
    rho = c.T @ (np.asarray(r_m, dtype=float) - bary[:3]) / dist
    rho_dot = c.T @ (np.asarray(v_mps, dtype=float) - bary[3:] - dist_rate * (c @ rho)) / (dist * omega) \
        - np.cross([0.0, 0.0, 1.0], rho)
    return np.concatenate([rho, rho_dot])


def frame_scales(larger, smaller) -> tuple[np.ndarray, float, float]:
    """(the rotating axes in EME2000 as the columns of a 3 x 3 matrix, the length unit [m], the velocity unit
    [m/s]) of the instantaneous rotating frame: a normalised velocity change ``dv`` at a fixed position is
    ``velocity_unit * axes @ dv`` in m/s in EME2000."""
    c, dist, _, omega = _frame(np.asarray(larger, dtype=float), np.asarray(smaller, dtype=float))
    return c, float(dist), float(dist * omega)


def rotating_offset_m(r_m, mu: float, point: str, larger, smaller) -> np.ndarray:
    """Positions relative to the Earth (n x 3, EME2000) [m] to positions relative to the libration point
    along the instantaneous rotating axes (x from the larger primary to the smaller, z along their orbit's
    angular momentum) [m]."""
    r_m = np.atleast_2d(np.asarray(r_m, dtype=float))
    larger = np.atleast_2d(np.asarray(larger, dtype=float))
    smaller = np.atleast_2d(np.asarray(smaller, dtype=float))
    c, dist, _, _ = _frame(larger, smaller)
    bary = larger[:, :3] + mu * (smaller[:, :3] - larger[:, :3])
    rho = np.einsum("nji,nj->ni", c, r_m - bary)  # C^T (r - B), still in metres
    xl, yl = point_position(mu, point)
    rho[:, 0] -= xl * dist
    rho[:, 1] -= yl * dist
    return rho


def spice_states(epoch_utc: str, offsets_s, bodies=("sun", "moon")) -> dict:
    """States [m, m/s] relative to the Earth in J2000 of ``bodies`` at the scenario epoch plus each offset
    (TDB seconds, as a run's ``time_s``), from the bundled planetary ephemeris (DE430) through Basilisk's
    SPICE. Returns ``{body: n x 6 array}``."""
    import Basilisk  # noqa: F401 -- the package before its parts (K44-18)
    from Basilisk.topLevelModules import pyswice

    from . import kernels
    from .time_system import utc_iso_to_spice_string

    paths = [kernels.cached_path(kernel) for kernel in (kernels.DEFAULT_KERNELS[0], kernels.DEFAULT_KERNELS[1])]
    for path in paths:
        pyswice.furnsh_c(str(path))
    try:
        et0 = _str2et(pyswice, utc_iso_to_spice_string(epoch_utc))
        out = {}
        state = pyswice.new_doubleArray(6)
        light_time = pyswice.new_doubleArray(1)
        try:
            for body in bodies:
                rows = []
                for offset in np.atleast_1d(np.asarray(offsets_s, dtype=float)):
                    pyswice.spkezr_c(body.upper(), et0 + float(offset), "J2000", "NONE", "EARTH", state, light_time)
                    rows.append([pyswice.doubleArray_getitem(state, i) for i in range(6)])
                out[body] = np.array(rows) * 1000.0  # [km, km/s] -> [m, m/s]
        finally:
            pyswice.delete_doubleArray(state)
            pyswice.delete_doubleArray(light_time)
        return out
    finally:
        for path in reversed(paths):
            pyswice.unload_c(str(path))


def _str2et(pyswice, text: str) -> float:
    et = pyswice.new_doubleArray(1)
    try:
        pyswice.str2et_c(text, et)
        return float(pyswice.doubleArray_getitem(et, 0))
    finally:
        pyswice.delete_doubleArray(et)


def initial_state(system: str, point: str, family: str, amplitude_km: float, branch: str, phase_deg: float,
                  epoch_utc: str, states: dict | None = None, y_amplitude_km: float | None = None,
                  z_phase_deg: float = 0.0) -> tuple[np.ndarray, np.ndarray]:
    """The start state (r, v) [m, m/s] relative to the Earth in EME2000 at ``epoch_utc`` on the periodic
    orbit, ``phase_deg`` after phase 0 (a Lissajous orbit: in-plane amplitude ``y_amplitude_km``,
    out-of-plane ``amplitude_km``, phases ``phase_deg`` and ``z_phase_deg``). ``states``: the Sun's and
    the Moon's states at the epoch (``{"sun": 6 values, "moon": 6 values}``); read from the ephemeris
    when not given. The orbit is sized at the primaries' mean distance and scales with their real
    distance at the epoch."""
    orbit: PeriodicOrbit | LissajousOrbit
    if family == "lissajous":
        orbit = lissajous_orbit(system, point, float(y_amplitude_km or 0.0), amplitude_km, phase_deg, z_phase_deg)
    else:
        orbit = periodic_orbit(system, point, family, amplitude_km, branch)
    rotating = orbit.state_at(phase_deg)
    if states is None:
        read = spice_states(epoch_utc, [0.0], ("sun", "moon"))
        states = {body: rows[0] for body, rows in read.items()}
    larger, smaller = system_primaries(system, states["sun"], states["moon"])
    return to_inertial(rotating, orbit.mu, larger, smaller)
