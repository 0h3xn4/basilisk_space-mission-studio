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
// What edits one value of the record that is more than a number or a text: a list, a target.
// The page of a ground station.

#include "pages.h"

#include "form.h"

namespace sms {

void
groundStationPage(Form& form, const PageContext&)
{
    form.text("name", "Name");
    form.number("latitude_deg",
                "Geodetic latitude [deg] (WGS-84)",
                { -90, 90, 6 },
                "Geodetic latitude on the WGS-84 ellipsoid, north positive.\n"
                "Other central bodies: planetocentric, on a sphere.");
    form.number("longitude_deg",
                "Longitude [deg] (WGS-84, east positive)",
                { -180, 180, 6 },
                "Longitude, east positive from the prime meridian of the body-fixed frame.");
    form.number("altitude_m",
                "Height [km] (above the WGS-84 ellipsoid)",
                { .minimum = -0.5, .maximum = 9, .decimals = 3, .step = 0.01, .scale = Scale::Kilo },
                "Height above the WGS-84 ellipsoid (not above sea level: they differ by up to ~100 m). Shown in km, "
                "saved in the scenario in m (altitude_m).");
    form.number("min_elevation_deg",
                "Minimum elevation mask [deg]",
                { 0, 89.9, 2 },
                "The lowest elevation angle above the local horizon counted as real, usable access – real "
                "terrain/buildings/RF-noise near the horizon mean a satellite just above the geometric horizon usually "
                "isn't actually usable. Lower = longer, more frequent access windows but at progressively worse link "
                "quality near the edges; higher = shorter, higher-quality windows only. 5-10° is a common real-world "
                "default.");
    form.number("rx_antenna_gain_dbi",
                "RX antenna gain [dBi] (for a link budget)",
                { -50, 100, 2 },
                "This ground station's receive antenna gain – only used if a spacecraft also has an RF link budget "
                "configured (Scenario › Spacecraft › (name) › Communications). Higher gain improves the reported link "
                "margin for any spacecraft downlinking to this station.");
    form.number("system_noise_temp_k",
                "System noise temperature [K] (for a link budget)",
                { 0.1, 1e5, 2, 10 },
                "This ground station's receiver system noise temperature – same link-budget-only scope as the antenna "
                "gain above. Lower (a quieter, better receiver) improves the reported link margin.");
}

} // namespace sms
