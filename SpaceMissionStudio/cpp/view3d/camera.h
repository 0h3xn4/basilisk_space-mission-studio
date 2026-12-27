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
//
// The camera of the 3D views, moved with the mouse around a point: drag to turn, right-drag (or Ctrl, Shift) to
// move, scroll to zoom. The same rules as in the web page it replaces.

#pragma once

#include "maths.h"

#include <limits>

namespace sms {

struct Camera
{
    Vec3 position{0.0, 0.0, 1.0}; ///< from the view's origin
    Vec3 target;
    Vec3 up{0.0, 0.0, 1.0};
    double fieldOfView = 45.0; ///< [deg] from the lower to the upper edge
    double farthest = 1.0e9;
    double nearestZoom = 0.0;
    double farthestZoom = std::numeric_limits<double>::infinity();
    bool parallel = false; ///< parallel lines stay parallel: what is at the target keeps its size
    bool held = false; ///< the mouse does not move it (the view from an instrument)

    /// The camera's axes as columns: right, up, and away from what it looks at.
    Turn axes() const;
    /// The pointer went `dx`, `dy` in a view `height` high (the same units).
    void turn(double dx, double dy, double height);
    void move(double dx, double dy, double height);
    /// `steps` of the mouse wheel towards the target (negative: away).
    void zoom(double steps);

  private:
    void hold(double distance);
};

} // namespace sms
