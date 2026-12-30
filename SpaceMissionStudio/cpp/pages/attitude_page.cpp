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
// The spacecraft page Attitude.

#include "attitude_control.h"
#include "attitude_timeline.h"
#include "number_list.h"
#include "pages.h"

#include "choice_field.h"
#include "form.h"

#include <QLabel>

#include <memory>

namespace sms {

void
attitudePage(Form& form, const PageContext& context)
{
    form.plain();
    ChoiceField* mode = form.choice(
        "fsw_mode",
        "FSW mode",
        { { QJsonValue::Null, "(none – no attitude control)" },
          { "inertial3D", "Inertial hold" },
          { "hillPoint", "Orbit-frame (nadir) pointing" },
          { "velocityPoint", "Velocity pointing" },
          { "sunSafePoint", "Sun pointing" },
          { "attitudeTimeline", "Attitude timeline" },
          { "locationPointing", "Target pointing" },
          { "spinStabilised", "Spin-stabilised" },
          { "momentumBias", "Momentum bias (nadir)" } },
        "Which attitude-control GUIDANCE law this spacecraft runs – what direction it tries to point, computed fresh "
        "every tick from the real simulated state (never a fixed, pre-scripted attitude). 'None' means no active "
        "control: the spacecraft coasts under whatever torques are actually turned on (e.g. gravity gradient) with no"
        " corrective response. The hint text below updates with what the selected mode needs in 'FSW params' "
        "underneath.");
    for (int k = 1; k < mode->count(); ++k)
        mode->setItemData(k, "fsw_mode: " + mode->itemData(k).toString(), Qt::ToolTipRole);
    QLabel* hint = form.hint({}, "fsw_mode hint");
    const QJsonObject modes = context.offers[u"modes"].toObject();
    QGroupBox* pointing = form.group("Pointing parameters", {}, "fsw_params group");
    auto* params = new ModeParams(modes, mode);
    form.edit("fsw_params", {}, params);
    QGroupBox* timeline = form.group("Attitude timeline", {}, "attitude_timeline group");
    form.hint("The entry that started last is in force; one must start at 0 s. Each points its primary axis at its "
              "target and turns the secondary axis toward its own.");
    form.edit("attitude_timeline", {}, new RecordList(attitudeTimeline(context.groundStations, context.otherSpacecraft)));
    form.plain();
    form.slot("controller group"); // the choice of the controller, a part of the app's own (gui/controller_choice.py)
    controlGains(form, context.offers[u"gains"].toObject());

    // The mode says which of these groups counts.
    const auto byComms = std::make_shared<bool>(false);
    const auto say = [&form, hint, modes, byComms] {
        const QString now = form.record()[u"fsw_mode"].toString();
        hint->setText(*byComms && now.isEmpty()
                          ? "Attitude is controlled by Comms pointing (Communications section); the control gains still "
                            "apply."
                          : modes[now][u"hint"].toString());
    };
    form.hear("attitude by comms", [say, byComms](const QJsonValue& on) {
        *byComms = on.toBool();
        say();
    });
    form.on("fsw_mode", [=](const QJsonValue& value) {
        const QString now = value.toString();
        say();
        pointing->setVisible(!now.isEmpty() && now != "attitudeTimeline");
        // Shown in every mode, so that the page keeps its layout; it edits only in its own.
        Form::setOffReason(
            timeline, now == "attitudeTimeline", "Off: set FSW mode to Attitude timeline to edit its entries.");
    });
    QObject::connect(&form, &Form::edited, params, [&form, params](const QString& path, const QJsonValue& value) {
        if (path != "fsw_mode")
            return;
        params->changeMode();
        if (value != "attitudeTimeline" || !form.record()[u"attitude_timeline"].toArray().isEmpty())
            return;
        const QJsonArray entries{ firstTimelineEntry() };
        form.set("attitude_timeline", entries);
        emit form.edited("attitude_timeline", entries);
    });

    form.group(
        "Initial attitude / body rate",
        "The spacecraft's starting orientation and spin rate at the epoch – only matters if 'Full attitude' mode is "
        "selected (rotational dynamics aren't simulated in 'Orbit only' mode, so these fields are ignored there).",
        "attitude group");
    form.numbers(
        "sigma_bn_init",
        "Initial attitude [-] (MRP, body B relative to EME2000 N)",
        { -1, 1, 6, 0.01 },
        { 0, 0, 0 },
        "Starting attitude, as a Modified Rodrigues Parameter (MRP) set – Basilisk's own compact 3-number attitude "
        "representation (no gimbal lock, unlike Euler angles; no redundant 4th component, unlike quaternions). All "
        "zeros means the body frame starts exactly aligned with the inertial frame. A magnitude close to 1 means "
        "close to a 180° rotation; MRPs switch to an equivalent 'shadow set' past that to stay numerically well-"
        "behaved, which is why the range here is capped at +/-1.\n"
        "Basilisk: sigma_BN (sigma_bn_init in the scenario file).");
    form.numbers(
        "omega_bn_b_init_rad_s",
        "Initial body rate [deg/s] (body frame B)",
        { .minimum = -600, .maximum = 600, .decimals = 4, .step = 0.1, .scale = Scale::Degrees },
        { 0, 0, 0 },
        "Starting angular velocity about each BODY axis (not inertial) – how fast the spacecraft is tumbling/spinning"
        " at the epoch. All zeros means it starts perfectly at rest relative to inertial space. A nonzero value here "
        "is exactly how a 'detumble' scenario is set up: start fast, watch the chosen FSW mode slow it down.\n"
        "Shown in °/s, saved in the scenario in rad/s (omega_bn_b_init_rad_s); Basilisk's omega_BN_B.");

    form.optional(
        "momentum_dumping",
        "Momentum dumping (RW desaturation via thrusters)",
        "Checking this ON fires thrusters in short pulses to bleed off reaction-wheel momentum whenever it builds up "
        "too far – wheels alone can't shed momentum they've absorbed from persistent external torques (e.g. gravity "
        "gradient), so without this they'd eventually saturate and lose control authority. Thrusters here are used "
        "ONLY for desaturation, never for primary pointing (that stays on the reaction wheels). REQUIRES both "
        "'reaction_wheel' and 'thruster' actuators configured on this spacecraft's Sensors and actuators section.");
    form.number(
        "momentum_dumping.hs_max",
        "Momentum threshold [N*m*s]",
        { 1e-6, 1e6, 3, 1, 50 },
        "Total reaction-wheel angular momentum magnitude that triggers a desaturation burn. Set this somewhat BELOW "
        "the sum of the wheels' own momentum capacities (their maxMomentum params in the Sensors and actuators "
        "section), so desaturation fires before any wheel actually saturates, not after.");
    form.number(
        "momentum_dumping.thr_min_fire_time",
        "Thruster firing resolution [s]",
        { 1e-4, 100, 4, 0.01, 0.02 },
        "Shortest thruster pulse this controller will command – a real thruster valve can't open for an arbitrarily "
        "short time, so a commanded pulse shorter than this gets rounded up (or skipped).");
    form.number(
        "momentum_dumping.max_counter_value",
        "Control periods between firings [-]",
        { 1, 100000, 0, 10, 100, true },
        "Minimum number of attitude-control cycles to wait between desaturation firings, even if the momentum "
        "threshold is already crossed – avoids firing thrusters so often that they fight the reaction wheels' own "
        "control authority.");

    form.optional(
        "magnetic_momentum_management",
        "Magnetic momentum management (RW desaturation via torque rods)",
        "Checking this ON continuously (not in discrete bursts, unlike 'Momentum dumping' above) biases the reaction "
        "wheels' commanded motor torque to drive each wheel's speed toward a target bias, using whatever magnetic "
        "torque the central body's magnetic field allows at the spacecraft's current position. The alternative "
        "desaturation strategy to 'Momentum dumping' – use ONE or the other, never both. REQUIRES both "
        "'reaction_wheel' and 'magnetic_torque_rod' actuators on this spacecraft, and Earth, Mercury or Jupiter as "
        "the central body.");
    form.edit("magnetic_momentum_management.wheel_speed_biases_rad_s",
              "Wheel speed biases",
              new NumberList({ .unit = "rad/s",
                               .minimum = -1e4,
                               .maximum = 1e4,
                               .decimals = 1,
                               .nothing = "Add reaction wheels in the Sensors and actuators section first." }),
              { .tip = "The speed this controller pulls each reaction wheel toward. One row per 'reaction_wheel' "
                       "actuator in the Sensors and actuators section." });
    form.number(
        "magnetic_momentum_management.c_gain",
        "Control gain [1/s]",
        { 1e-9, 1e6, 6, 0.001, 0.003 },
        "Control gain mapping each wheel's speed error (from its bias above) to a desired magnetic torque: the torque"
        " is -cGain times the wheels' momentum error (Basilisk's mtbMomentumManagement), so the gain is in 1/s. "
        "Higher = more aggressively pulls wheel speed toward the bias, at the cost of a more aggressive torque-rod "
        "command.");

    form.optional(
        "detumble",
        "Detumble (B-dot with the torque rods)",
        "From the start of the run the torque rods take out the body rate (B-dot law) while the reaction wheels rest. "
        "When the rate stays below the limit for the hold time, the wheels and the pointing mode take over. Needs "
        "'magnetic_torque_rod' and 'reaction_wheel' actuators and Earth, Mercury or Jupiter as the central body.");
    form.number("detumble.until_rate_deg_s",
                "End below rate [deg/s]",
                { .minimum = 1e-4, .maximum = 1e3, .decimals = 3, .step = 0.1, .initial = 0.5 },
                "The body rate below which the detumble ends.");
    form.number("detumble.hold_s",
                "Hold time [s]",
                { .minimum = 0, .maximum = 1e6, .decimals = 1, .step = 10, .initial = 60 },
                "How long the rate must stay below the limit before the wheels take over.");
    form.number("detumble.gain_n_m_s",
                "Gain [N*m*s]",
                { .minimum = 0,
                  .maximum = 1e6,
                  .decimals = 6,
                  .step = 0.001,
                  .special = "Published gain",
                  .specialIsNull = true },
                "The B-dot gain k of m = -(k / |B|²) dB/dt. At its lowest, the run takes the published gain 2 n (1 + "
                "sin i) J_min (Avanzini and Giulietti, 2012) from the orbit and the inertia.");
    form.finish();
}

} // namespace sms
