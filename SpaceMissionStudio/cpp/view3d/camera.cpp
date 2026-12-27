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

#include "camera.h"

#include <numbers>

namespace sms {

namespace {

constexpr double kPi = std::numbers::pi;
constexpr double kLeastPolar = 1.0e-6; // [rad] kept from the poles, where the camera would have no up
constexpr double kZoomStep = 0.92;     // [-] of the distance, for one step of the wheel

} // namespace

Turn
Camera::axes() const
{
    const Vec3 back = unit(position - target, {0.0, 0.0, 1.0});
    Vec3 right = cross(up, back);
    if (length(right) < 1.0e-12) {
        right = cross(std::abs(back.x) < 0.9 ? Vec3{1.0, 0.0, 0.0} : Vec3{0.0, 1.0, 0.0}, back);
    }
    right = unit(right);
    return Turn::columns(right, cross(back, right), back);
}

void
Camera::turn(double dx, double dy, double height)
{
    if (held || height <= 0.0) {
        return;
    }
    const Vec3 pole = unit(up, {0.0, 0.0, 1.0});
    const Vec3 offset = Turn::about(pole, -2.0 * kPi * dx / height) * (position - target);
    const double distance = length(offset);
    const Vec3 level = unit(offset - pole * dot(offset, pole), axes() * Vec3{0.0, 1.0, 0.0});
    double polar = std::acos(std::clamp(dot(offset, pole) / std::max(distance, 1.0e-300), -1.0, 1.0));
    polar = std::clamp(polar - 2.0 * kPi * dy / height, kLeastPolar, kPi - kLeastPolar);
    position = target + (pole * std::cos(polar) + level * std::sin(polar)) * distance;
}

void
Camera::move(double dx, double dy, double height)
{
    if (held || height <= 0.0) {
        return;
    }
    const double reach = 2.0 * length(position - target) * std::tan(fieldOfView * kPi / 360.0) / height;
    const Vec3 way = axes() * Vec3{-dx * reach, dy * reach, 0.0};
    position = position + way;
    target = target + way;
}

void
Camera::zoom(double steps)
{
    if (!held) {
        hold(length(position - target) * std::pow(kZoomStep, steps));
    }
}

void
Camera::hold(double distance)
{
    const double kept = std::clamp(distance, nearestZoom, std::max(nearestZoom, farthestZoom));
    position = target + unit(position - target, {0.0, 0.0, 1.0}) * kept;
}

} // namespace sms
