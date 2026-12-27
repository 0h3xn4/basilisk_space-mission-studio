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
// The spacecraft page Navigation.

#include "pages.h"

#include "form.h"

#include <QGridLayout>
#include <QLabel>

namespace sms {

namespace {

/// The names that a screen reader says for numbers side by side.
QList<NumberField*>
named(const QList<NumberField*>& fields, const QStringList& names)
{
    for (qsizetype k = 0; k < fields.size(); ++k)
        fields[k]->setAccessibleName(names[k]);
    return fields;
}

/// Shows in each field which of the modified Rodrigues parameters it is.
void
showParameters(const QList<NumberField*>& fields)
{
    for (qsizetype k = 0; k < fields.size(); ++k)
        fields[k]->setPrefix(QString("σ%1 ").arg(k + 1));
}

/// The error of each value that the flight software is told: a step and a bound side by side.
void
addErrors(Form& form)
{
    struct Channel
    {
        const char* name;
        const char* label;
        const char* unit;
        double maximum;
    };
    auto* table = new QWidget;
    auto* grid = new QGridLayout(table);
    grid->setContentsMargins(0, 0, 0, 0);
    grid->addWidget(Form::quiet(new QLabel("Step per update (1-sigma)")), 0, 1);
    grid->addWidget(Form::quiet(new QLabel("Bound")), 0, 2);
    const auto add = [&form, grid](int row,
                                   int column,
                                   const QString& path,
                                   const QString& name,
                                   const QString& unit,
                                   const Number& takes,
                                   const QString& tip = {}) {
        NumberField* field = form.loose(path, name, unit, takes, tip);
        grid->addWidget(field, row, column);
    };
    int row = 1;
    for (const Channel& one : { Channel{ "attitude", "Attitude", "deg", 90.0 },
                                Channel{ "rate", "Body rate", "deg/s", 10.0 },
                                Channel{ "sun", "Sun heading", "deg", 90.0 },
                                Channel{ "position", "Position", "m", 1.0e5 },
                                Channel{ "velocity", "Velocity", "m/s", 1.0e2 } }) {
        const QString path =
            QString("navigation_error.%1_%2_%3").arg(one.name, "%1", QString(one.unit).replace('/', '_'));
        grid->addWidget(new QLabel(one.label), row, 0);
        add(row, 1, path.arg("step"), QString(one.label) + " step per update", one.unit, { 0, one.maximum, 6, 0.001 });
        add(row, 2, path.arg("bound"), QString(one.label) + " bound", one.unit, { 0, one.maximum, 6, 0.01 });
        ++row;
    }
    grid->addWidget(new QLabel("Random seed"), row, 0);
    add(row++,
        1,
        "navigation_error.seed",
        "Random seed",
        {},
        { -1, 2147483647, 0, 1, -1, true, "Basilisk default", Scale::One, true },
        "The same seed gives the same errors in every run.");
    grid->addWidget(new QLabel("Drift while blinded"), row, 0);
    add(row,
        1,
        "navigation_error.blinded_drift_deg_h",
        "Drift while blinded",
        "deg/h",
        { 0, 3600, 3, 0.1, 0, false, "Off" },
        "While every star tracker with exclusion angles is blinded, the attitude the flight software reads turns away "
        "from the truth at this rate (the gyros' drift); it is corrected when a tracker sees stars again. Off (0): "
        "blinding does not change the navigation.");
    form.row(table);
}

} // namespace

void
navigationPage(Form& form, const PageContext&)
{
    form.optional(
        "navigation_error",
        "Navigation error (what the flight software is told)",
        "Off: the flight software sees the true state. On: Basilisk's navigation model adds a random walk to each "
        "value, held within its bound. Plots then show the true attitude, and the navigation errors separately.");
    addErrors(form);

    form.optional(
        "optical_navigation",
        "Optical navigation (camera on the central body)",
        "Checking this ON gives the spacecraft a camera that sees the central body's disk. Each image's disk position "
        "and size give a position relative to the body (Basilisk's pixelLineConverter), and a Kalman filter "
        "(Basilisk's relativeODuKF) estimates position and velocity from them. The images are computed from the true "
        "geometry with pixel noise, not rendered. Needs Earth, the Mars barycentre or the Jupiter barycentre as the "
        "central body and the Sun in the run. In an orbit-only run the camera points at the body perfectly; with "
        "attitude, point the camera with 'locationPointing' at the central body.");
    form.number("optical_navigation.field_of_view_deg",
                "Field of view [deg]",
                { 0.1, 179, 2, 1, 40 },
                "Edge to edge along the image's height (Basilisk's convention).");
    named(form.numbers("optical_navigation.resolution_px",
                       "Resolution [px] (width, height)",
                       { 16, 16384, 0, 1, 512, true },
                       { 512, 512 }),
          { "Resolution width", "Resolution height" });
    showParameters(named(form.numbers("optical_navigation.camera_mrp_cb",
                                      "Camera mounting [-] (MRP, camera from body)",
                                      { -1, 1, 4, 0.05, 0 },
                                      { 0, 0, 0 },
                                      "The camera frame's orientation in the body frame as an MRP; the camera looks "
                                      "along its own +z. All zero: the camera looks along the body's +z axis."),
                         { "Camera mounting MRP 1", "Camera mounting MRP 2", "Camera mounting MRP 3" }));
    form.number("optical_navigation.measurement_interval_s",
                "Image every [s]",
                { 1, 100000, 1, 10, 60 },
                "One image, and one filter update, this often.");
    form.number("optical_navigation.center_noise_px",
                "Disk centre noise [px] (1 sigma)",
                { 0, 100, 3, 0.1, 0.5 },
                "Noise on where the disk's centre is found, each axis.");
    form.number("optical_navigation.radius_noise_px",
                "Disk radius noise [px] (1 sigma)",
                { 0, 100, 3, 0.1, 0.5 },
                "Noise on the disk's radius; it sets the range error, the largest part.");
    form.number("optical_navigation.min_radius_px",
                "Smallest usable disk [px] (radius)",
                { 0.1, 10000, 2, 1, 5 },
                "A disk smaller than this, far away, is not used.");
    form.number("optical_navigation.max_phase_angle_deg",
                "Largest phase angle [deg]",
                { 0.1, 180, 1, 5, 90 },
                "Sun-body-camera angle above which the image is not used: 90° leaves out the night side.");
    form.number("optical_navigation.initial_position_sigma_m",
                "Initial position uncertainty [m] (1 sigma)",
                { 0.001, 1000000000, 3, 100, 1000 },
                "The filter starts this far off (one random draw) and with this uncertainty, each axis.");
    form.number("optical_navigation.initial_velocity_sigma_mps",
                "Initial velocity uncertainty [m/s] (1 sigma)",
                { 1e-06, 10000, 4, 0.1, 1 },
                "As above, for velocity.");
    form.number("optical_navigation.process_noise_position_m",
                "Process noise, position [m] (1 sigma)",
                { 0, 1000000, 4, 0.1, 0.1 },
                "What the filter adds to its uncertainty at each of its updates (Basilisk's relativeODuKF makes two "
                "per image).");
    form.number("optical_navigation.process_noise_velocity_mps",
                "Process noise, velocity [m/s] (1 sigma)",
                { 0, 1000, 6, 0.0001, 0.001 },
                "As above, for velocity.");
    form.number("optical_navigation.seed",
                "Random seed",
                { 0, 2147483647, 0, 1, 1, true },
                "The same seed gives the same pixel noise and starting error in every run.");

    form.optional("landmark_navigation",
                  "Landmark navigation (camera on a small body's surface)",
                  "Checking this ON places landmarks on the small body's shape model and gives the spacecraft a camera "
                  "that sees them (Basilisk's pinholeCamera: whole pixels, only lit landmarks that face the camera; it "
                  "does not check whether other terrain hides one). A Kalman filter (the tool's own) estimates "
                  "position and velocity from the pixels, predicting with the shape's gravity. Needs 433 Eros with "
                  "'Gravity from the shape model' and the Sun in the run. In an orbit-only run the camera points at "
                  "the body's centre; with attitude, point the camera with 'locationPointing' at the central body.");
    form.number("landmark_navigation.landmark_count",
                "Landmarks",
                { 1, 1000, 0, 1, 100, true },
                "Landmarks on the surface, spread evenly by area.");
    form.number("landmark_navigation.field_of_view_deg",
                "Field of view [deg]",
                { 0.1, 179, 2, 1, 30 },
                "Edge to edge along the image's width.");
    named(form.numbers("landmark_navigation.resolution_px",
                       "Resolution [px] (width, height)",
                       { 16, 16384, 0, 1, 1024, true },
                       { 1024, 1024 }),
          { "Landmark camera resolution width", "Landmark camera resolution height" });
    showParameters(named(
        form.numbers("landmark_navigation.camera_mrp_cb",
                     "Camera mounting [-] (MRP, camera from body)",
                     { -1, 1, 4, 0.05, 0 },
                     { 0, 0, 0 },
                     "The camera frame's orientation in the body frame as an MRP; the camera looks along its own +z. "
                     "All zero: the camera looks along the body's +z axis."),
        { "Landmark camera mounting MRP 1", "Landmark camera mounting MRP 2", "Landmark camera mounting MRP 3" }));
    form.number("landmark_navigation.measurement_interval_s",
                "Image every [s]",
                { 1, 100000, 1, 60, 600 },
                "One image, and one filter update, this often.");
    form.number("landmark_navigation.pixel_noise_px",
                "Added pixel noise [px] (1 sigma)",
                { 0, 100, 3, 0.1, 0 },
                "Noise on each landmark's pixel, each axis, on top of the rounding to whole pixels (0.29 px).");
    form.number("landmark_navigation.min_sun_elevation_deg",
                "Lowest Sun elevation [deg]",
                { -90, 89.9, 1, 5, 10 },
                "A landmark with the Sun lower above its horizon than this is not seen.");
    form.number("landmark_navigation.initial_position_sigma_m",
                "Initial position uncertainty [m] (1 sigma)",
                { 0.001, 1000000, 3, 10, 100 },
                "The filter starts this far off (one random draw) and with this uncertainty, each axis.");
    form.number("landmark_navigation.initial_velocity_sigma_mps",
                "Initial velocity uncertainty [m/s] (1 sigma)",
                { 1e-06, 1000, 4, 0.01, 0.05 },
                "As above, for velocity.");
    form.number("landmark_navigation.process_noise_mps2_per_sqrt_hz",
                "Process noise [m/s^1.5]",
                { 0, 0.01, 10, 1e-09, 1e-08 },
                "The filter's white acceleration noise, each axis: what its gravity model and the Sun's light pressure "
                "leave out.");
    form.number("landmark_navigation.seed",
                "Random seed",
                { 0, 2147483647, 0, 1, 1, true },
                "The same seed gives the same landmarks, pixel noise and starting error in every run.");
    form.finish();
}

} // namespace sms
