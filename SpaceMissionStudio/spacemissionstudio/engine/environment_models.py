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

"""Environment constants and checks (ECSS-E-ST-10-04C 4.2.1b, 6.2.1a;
remediation R06). Basilisk-free.

* **Solar radiation:** total solar irradiance 1361 W/m^2 at 1 AU
  (ECSS-E-ST-10-04C Table 6-2), scaled by 1/r^2 with the Earth-Sun
  distance (1316 W/m^2 at aphelion, 1407 W/m^2 at perihelion).
* **Thermal sensor (Basilisk 2.12 sensorThermal):** the module uses a
  fixed 1366 W/m^2 at any Sun distance and a Stefan-Boltzmann value of
  5.76051e-8 W/m^2/K^4 (1.6 % above the CODATA value), neither of which is
  settable (both measured by ``tests/test_environment_models.py``).
  :func:`sensor_thermal_inputs` corrects for both through the module's own
  inputs: absorptivity, emissivity, power draw and mass are scaled so the
  module's heat balance equals the one with the standard constants.
* **Gravity truncation:** :func:`gravity_truncation_acceleration` is an
  order-of-magnitude estimate (Kaula's rule, 1e-5/n^2 per normalised
  coefficient, and the actual J2 for degree 2) of the acceleration a field
  truncated at a given degree leaves out, for comparison with the
  non-gravitational accelerations modelled (4.2.1b).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, UTC

from .. import constants
from ..schema.epochs import parse_epoch_utc
from .findings import Finding

TOTAL_SOLAR_IRRADIANCE_W_M2 = constants.SOLAR_FLUX_1AU_W_M2  # [W/m^2] at 1 AU, ECSS-E-ST-10-04C Table 6-2
SPACE_SINK_TEMPERATURE_K = 3.0  # [K] ECSS-E-ST-10-04C 6.2.1c
STEFAN_BOLTZMANN_W_M2_K4 = 5.670374419e-8  # [W/m^2/K^4] CODATA 2018
SPEED_OF_LIGHT_M_S = constants.SPEED_OF_LIGHT_M_S  # [m/s]
ASTRONOMICAL_UNIT_M = constants.ASTRONOMICAL_UNIT_M  # [m] Basilisk's; IAU 2012's 149597870700 m until 2026-10-30

# Basilisk 2.12 sensorThermal's built-in constants (sensorThermal.cpp).
BASILISK_SENSOR_THERMAL_FLUX_W_M2 = 1366.0  # [W/m^2] at any Sun distance
BASILISK_SENSOR_THERMAL_SIGMA_W_M2_K4 = 5.76051e-8  # [W/m^2/K^4]
# The solar flux at 1 AU compiled into bsk 2.12.0's facetSRPDynamicEffector: not astroConstants'
# SOLAR_FLUX_EARTH (1361), which the cannonball radiationPressure uses (audit SIM-14). Measured by
# tests/test_srp_flux.py: a black 1 m^2 plate facing the Sun at 1 AU feels 1368 / c N.
BASILISK_FACET_SRP_FLUX_W_M2 = 1368.0  # [W/m^2] at 1 AU, times (1 AU / r)^2

# The one set (spacemissionstudio.constants); GGM03S's GM, reference radius and J2 until 2026-10-30.
_EARTH_GM_M3_S2 = constants.EARTH_GM_M3_S2  # [m^3/s^2]
_EARTH_RADIUS_M = constants.EARTH_EQUATORIAL_RADIUS_M  # [m]
_EARTH_J2 = constants.EARTH_J2  # [-]
_KAULA_MAX_DEGREE = 2000


def _days_from_j2000(epoch_utc: str) -> float:
    epoch = parse_epoch_utc(epoch_utc)
    if epoch.tzinfo is not None:
        epoch = epoch.astimezone(UTC).replace(tzinfo=None)
    return (epoch - datetime(2000, 1, 1, 12)).total_seconds() / 86400.0  # [day]


def sun_distance_au(epoch_utc: str) -> float:
    """Earth-Sun distance [AU]: the Astronomical Almanac's low-precision
    formula (about 1e-4 AU; checked against DE430 in the tests)."""
    g = math.radians(357.528 + 0.9856003 * _days_from_j2000(epoch_utc))  # [rad] mean anomaly
    return 1.00014 - 0.01671 * math.cos(g) - 0.00014 * math.cos(2.0 * g)


def solar_flux_w_m2(epoch_utc: str) -> float:
    """Solar flux at Earth's distance on ``epoch_utc`` [W/m^2]."""
    return TOTAL_SOLAR_IRRADIANCE_W_M2 / sun_distance_au(epoch_utc) ** 2


def solar_flux_at_distance_w_m2(sun_distance_m: float) -> float:
    """Solar flux [W/m^2] at ``sun_distance_m`` from the Sun."""
    return TOTAL_SOLAR_IRRADIANCE_W_M2 * (ASTRONOMICAL_UNIT_M / sun_distance_m) ** 2


@dataclass(frozen=True)
class SensorThermalInputs:
    """Values to give Basilisk's sensorThermal so its heat balance is the
    standard one; ``scale`` is the common factor applied (<= 1)."""

    absorptivity: float  # [-]
    emissivity: float  # [-]
    power_draw_w: float  # [W]
    mass_kg: float  # [kg]
    scale: float  # [-]


def sensor_thermal_inputs(absorptivity: float, emissivity: float, power_draw_w: float, mass_kg: float,
                          solar_flux: float) -> SensorThermalInputs:
    """Inputs for sensorThermal that reproduce

        m c dT/dt = alpha F A_proj + P - eps sigma A T^4

    with the real solar flux ``F`` and the CODATA ``sigma``. The module
    computes alpha' 1366 A_proj + P' - eps' 5.76051e-8 A T^4 over m' c, so
    alpha' = k alpha F / 1366, eps' = k eps sigma / 5.76051e-8, P' = k P and
    m' = k m reproduce it exactly for any k > 0; k is the largest value
    <= 1 that keeps alpha' and eps' within the module's (0, 1] limit.
    """
    alpha = absorptivity * solar_flux / BASILISK_SENSOR_THERMAL_FLUX_W_M2
    eps = emissivity * STEFAN_BOLTZMANN_W_M2_K4 / BASILISK_SENSOR_THERMAL_SIGMA_W_M2_K4
    scale = min(1.0, 1.0 / alpha if alpha > 0.0 else 1.0, 1.0 / eps if eps > 0.0 else 1.0)
    return SensorThermalInputs(alpha * scale, eps * scale, power_draw_w * scale, mass_kg * scale, scale)


def gravity_truncation_acceleration(degree: int, radius_m: float) -> float:
    """Estimated acceleration [m/s^2] left out by an Earth gravity field
    truncated at ``degree`` (0 = point mass) at ``radius_m``."""
    total = 0.0
    surface = _EARTH_GM_M3_S2 / radius_m ** 2  # [m/s^2]
    ratio = _EARTH_RADIUS_M / radius_m
    for n in range(max(degree, 1) + 1, _KAULA_MAX_DEGREE + 1):
        if n == 2:
            term = 3.0 * _EARTH_J2 * surface * ratio ** 2
        else:
            term = surface * (n + 1) * ratio ** n * (1e-5 / n ** 2) * math.sqrt(2 * n + 1)
        total += term * term
        if n > 2 and term < 1e-20:
            break
    return math.sqrt(total)


def srp_acceleration(srp_coeff: float, area_m2: float, mass_kg: float, solar_flux: float) -> float:
    """Cannonball solar radiation pressure acceleration [m/s^2]."""
    return solar_flux / SPEED_OF_LIGHT_M_S * srp_coeff * area_m2 / mass_kg


def degree_for(radius_m: float, acceleration_m_s2: float, max_degree: int = 180) -> int:
    """Smallest degree whose estimated truncation acceleration is at or below
    ``acceleration_m_s2`` (``max_degree`` if none is)."""
    for degree in range(0, max_degree + 1):
        if gravity_truncation_acceleration(degree, radius_m) <= acceleration_m_s2:
            return degree
    return max_degree


WMM_VALIDITY_YEARS = 5.0  # [yr] each World Magnetic Model release is valid for five years from its epoch


def _decimal_year(moment: datetime) -> float:
    start = datetime(moment.year, 1, 1)
    return moment.year + (moment - start).total_seconds() / (datetime(moment.year + 1, 1, 1) - start).total_seconds()


def wmm_model_epoch(cof_path) -> float | None:
    """[yr] The epoch of the World Magnetic Model coefficient file: its
    first value, e.g. 2025.0 in WMM2025.COF. None when the file cannot be
    read. The build journal gives it with the file."""
    try:
        with open(cof_path, encoding="ascii", errors="replace") as handle:
            return float(handle.readline().split()[0])  # [yr]
    except (OSError, ValueError, IndexError):
        return None


def wmm_validity_warnings(epoch_utc: str, duration_days: float, cof_path) -> list:
    """A warning when the run falls outside the World Magnetic Model's
    validity: the coefficient file's epoch (:func:`wmm_model_epoch`) to
    five years later. Outside it the field is an extrapolation (audit
    M1). An unreadable file gives no warning; the model itself reports
    that."""
    model_epoch = wmm_model_epoch(cof_path)  # [yr]
    if model_epoch is None:
        return []
    start = parse_epoch_utc(epoch_utc)
    if start.tzinfo is not None:
        start = start.astimezone(UTC).replace(tzinfo=None)
    first = _decimal_year(start)
    last = first + duration_days / 365.25  # [yr]
    valid_until = model_epoch + WMM_VALIDITY_YEARS
    if first >= model_epoch and last <= valid_until:
        return []
    # No run dates in the text: the segments of a long run then share one
    # warning (engine.long_run merges identical warnings).
    return [Finding(f"the magnetic field model (WMM, epoch {model_epoch:.1f}) is valid from {model_epoch:.1f} to "
                    f"{valid_until:.1f}; outside those years magnetometer readings and torque-rod control use an "
                    "extrapolated field", "magnetic_field.wmm_validity", actual=f"run {first:.1f} to {last:.1f}",
                    limit=f"{model_epoch:.1f} to {valid_until:.1f}")]
