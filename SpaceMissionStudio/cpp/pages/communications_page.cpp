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
// The spacecraft page Communications.

#include "pages.h"
#include "spacecraft_tables.h"

#include "form.h"

#include <QLabel>

#include <cmath>
#include <numbers>

namespace sms {

namespace {

/// Shows in each field which axis it is.
QList<NumberField*>
showAxes(const QList<NumberField*>& fields)
{
    for (qsizetype k = 0; k < fields.size(); ++k)
        fields[k]->setPrefix(QStringList{ "x  ", "y  ", "z  " }[k]);
    return fields;
}

/// Shows the rows that the antenna pattern uses, and what the pattern does.
void
showPattern(Form& form, QLabel* text, const QJsonValue& link)
{
    const QString pattern = link["antenna_pattern"].toString("fixed");
    form.setRowVisible("rf_link.antenna_front_to_back_db", pattern == "cosine");
    form.setRowVisible("rf_link.antenna_gain_table", pattern == "table");
    form.field("rf_link.tx_antenna_gain_dbi")->setEnabled(pattern != "table"); // the table's 0° row is the peak
    QString says;
    if (pattern == "cosine") {
        const double gain = link["tx_antenna_gain_dbi"].toDouble(); // [dBi]
        if (gain < 10.0 * std::log10(2.0)) {
            says = "A patch needs a peak gain of at least 3.01 dBi.";
        } else {
            // engine/link_budget.py: cosine_exponent and half_power_beamwidth_deg.
            const double n = std::max(0.0, std::pow(10.0, gain / 10.0) / 2.0 - 1.0);
            const double beamwidth =
                n == 0.0 ? 180.0 : 2.0 * std::acos(std::pow(0.5, 1.0 / n)) * (180.0 / std::numbers::pi); // [deg]
            says = QString("n = %1, half-power beamwidth %2°. The model takes the gain as the directivity, so a real "
                           "patch's beam is narrower: a datasheet table is closer. The pattern applies the pointing "
                           "loss: leave it out of the implementation loss.")
                       .arg(n, 0, 'f', 2)
                       .arg(beamwidth, 0, 'f', 0);
        }
    } else if (pattern == "table") {
        says = "The 0° row is the peak gain; TX antenna gain above is not used. The table applies the pointing loss: "
               "leave it out of the implementation loss.";
    }
    text->setText(says);
    text->setVisible(!says.isEmpty());
}

} // namespace

void
communicationsPage(Form& form, const PageContext& context)
{
    form.optional("rf_link",
                  "Downlink RF link budget",
                  "Checking this ON computes the downlink Eb/N0 margin (a free-space-path-loss budget, evaluated "
                  "against the real simulated slant range to each configured ground station). A positive margin means "
                  "the link closes with that much headroom; negative means it doesn't close at that range with these "
                  "numbers. With 'Data handling' below ON, the transmitter sends data only while the margin is at "
                  "least the required margin: 0 dB, or the project configuration's link.required_margin_db.");
    form.optionalNumber("rf_link.antenna_beamwidth_deg",
                        "Model antenna pointing loss",
                        "Antenna beamwidth [deg]",
                        { 0.001, 180, 3, 1, 10 },
                        "Half-power beamwidth of this spacecraft's downlink antenna pattern – narrower (smaller) "
                        "beamwidths need more precise pointing (via 'Comms pointing' below) to avoid a real "
                        "link-margin penalty. Only used while the checkbox above is ON.");
    form.number("rf_link.tx_power_w",
                "TX power [W]",
                { 0.001, 10000, 3, 1, 15 },
                "Downlink transmitter's RF output power. Higher = more margin, longer range.");
    form.number("rf_link.frequency_hz",
                "Carrier frequency [GHz]",
                { 0.001, 1000, 6, 0.1, 8.2, false, {}, Scale::Giga },
                "Downlink carrier frequency. Higher frequencies suffer more free-space path loss for the same "
                "distance, but typically allow a higher-gain antenna in the same physical size (common bands: ~2.2 GHz "
                "S-band, ~8.2 GHz X-band). Shown in GHz, saved in the scenario in Hz (rf_link.frequency_hz).");
    form.number("rf_link.data_rate_bps",
                "Data rate [Mbit/s]",
                { 1e-06, 1000000, 6, 1, 1, false, {}, Scale::Mega },
                "Downlink data rate. Higher data rate spreads the same received power over more bits per second, which "
                "REDUCES the margin – there's a direct trade between downlink speed and link robustness. Shown in "
                "Mbit/s, saved in the scenario in bit/s (rf_link.data_rate_bps).");
    form.number(
        "rf_link.tx_antenna_gain_dbi",
        "TX antenna gain [dBi]",
        { -50, 100, 2, 1, 0 },
        "Spacecraft downlink antenna's gain – how much it concentrates its RF power toward the ground station rather "
        "than radiating it evenly in all directions. 0 dBi is an idealized unity-gain (omnidirectional) antenna.");
    form.number(
        "rf_link.implementation_loss_db",
        "Implementation/pointing loss [dB]",
        { 0, 50, 2, 0.5, 2 },
        "A lumped catch-all loss (pointing error, polarization mismatch, hardware imperfection, etc.) subtracted from "
        "the link budget as a fixed penalty – ~2 dB is a common rough default when these aren't modeled individually.");
    form.number(
        "rf_link.required_ebno_db",
        "Required Eb/N0 [dB]",
        { -50, 50, 2, 0.5, 6 },
        "The minimum Eb/N0 (energy per bit over noise density) the ground receiver's modulation and coding scheme "
        "needs to decode the signal reliably. The reported margin is the ACTUAL computed Eb/N0 minus this number – a "
        "more robust modulation/coding scheme needs a lower number here and is easier to close.");
    form.choice(
        "rf_link.antenna_pattern",
        "Antenna pattern",
        { { "fixed", "Fixed gain" },
          { "cosine", "Patch antenna (cos^n from the peak gain)" },
          { "table", "Gain table from the datasheet" } },
        "Fixed gain: the TX antenna gain toward every station. Patch: the gain falls off as cos^n of the angle off "
        "boresight (n from the peak gain), and behind the ground plane it is the front-to-back ratio below the peak. "
        "Table: the gain against angle from the antenna's datasheet. Patch and table use the simulated attitude.");
    form.number("rf_link.antenna_front_to_back_db",
                "Front-to-back ratio [dB]",
                { 0, 60, 1, 1, 15 },
                "Patch only: how far below the peak the gain is behind the ground plane. Take it from the datasheet; "
                "15 dB is only a starting value.");
    form.edit("rf_link.antenna_gain_table",
              "Gain table",
              new TableEditor(gainTable()),
              { .initial = QJsonArray{ QJsonArray{ 0, 6 },
                             QJsonArray{ 30, 5 },
                             QJsonArray{ 60, 2 },
                             QJsonArray{ 90, -5 },
                             QJsonArray{ 180, -20 } },
                .neverEmpty = true });
    form.optionalNumbers("rf_link.antenna_boresight_b",
                         "Antenna boresight (body frame)",
                         "The body axis the antenna points along. Unticked: the comms-pointing boresight is used if "
                         "comms pointing is on. Patch and table patterns need one.",
                         true,
                         {},
                         { -1, 1, 4, 0.1 },
                         { 0, 0, 1 });
    QLabel* pattern = form.hint({}, "rf_link.antenna_pattern hint");

    form.optional(
        "data_handling",
        "Data handling: instruments, memory and downlink",
        "Instruments write data into an onboard memory (Basilisk's simpleInstrument and partitionedStorageUnit); data "
        "a full memory cannot take is lost. With the RF link above ON, a transmitter (spaceToGroundTransmitter) sends "
        "it down at the link's data rate whenever the link to a ground station closes.");
    form.number("data_handling.storage_capacity_gbit",
                "Memory capacity [Gbit]",
                { 0.001, 1000000, 3, 1, 8 },
                "Onboard memory for instrument data. 8 Gbit = 1 GB.");
    form.number("data_handling.transmitter_power_w",
                "Transmitter power draw [W]",
                { 0, 10000, 2, 1, 0 },
                "Electrical power the transmitter draws while it sends (needs the power budget). This is DC input "
                "power, not the RF output power above.");
    form.edit("data_handling.instruments",
              "Instruments",
              new TableEditor(instrumentTable()),
              { .initial = QJsonArray{ QJsonObject{ { "name", "housekeeping" },
                                          { "data_rate_bps", 4000 },
                                          { "power_w", 0 },
                                          { "initial_data_gbit", 0 } } } });
    form.hint("Rates are constant: for an instrument that does not run all the time, give its orbit-average rate. See "
              "User Manual, chapter 14, data handling.");

    form.optional("comms_pointing",
                  "Comms pointing: Sun-pointing, ground station when in view",
                  "Checking this ON makes this spacecraft automatically switch its attitude between Sun-pointing "
                  "(normal operations) and ground-station-pointing (whenever it's in real, simulated access to the "
                  "ground station below) – it builds and owns its own guidance internally, so 'FSW mode' (Attitude "
                  "section) must be left at '(none)'. If 'Extra power while pointing' below is > 0, this spacecraft's "
                  "'Power budget' (Power section) must also be configured.");
    form.name("comms_pointing.target_ground_station",
              "Ground station",
              context.groundStations,
              "(add a ground station to this scenario first)",
              "The ground station this spacecraft points its antenna at whenever it has real, simulated access to it "
              "(engine.service's own groundLocation.GroundLocation access state – never a fixed, manually-specified "
              "time window).");
    showAxes(form.numbers("comms_pointing.antenna_boresight_b",
                          "Antenna boresight (body frame B)",
                          { -1, 1, 4, 0.1, 0 },
                          { 0, 0, 1 },
                          "Unit vector (body frame) of the antenna's own pointing direction – this is the axis "
                          "actually aimed at the ground station while comms-pointing mode is active."));
    const QList<NumberField*> sunAxis = showAxes(form.optionalNumbers(
        "comms_pointing.sun_pointing_axis_b",
        "Sun axis: use the solar-panel normal",
        {},
        false,
        "Axis to point at the Sun (body frame B)",
        { -1, 1, 4, 0.1, 0 },
        { 0, 0, 1 },
        "Unit vector (body frame) aimed at the Sun during Sun-pointing mode. Only used when the checkbox above is OFF "
        "– set this to point a DIFFERENT body axis at the Sun than the power panel's own normal."));
    form.number("comms_pointing.comms_power_w",
                "Extra power while pointing [W]",
                { 0, 100000, 2, 1, 0 },
                "Additional electrical power drawn (on top of 'Power budget' bus idle power) for exactly as long as "
                "ground-station-pointing mode is actually active – a stand-in for a downlink transmitter's own power "
                "draw. Leave at 0 to model only the attitude -switching behavior with no extra power draw.");
    form.finish();

    form.on("comms_pointing.sun_pointing_axis_b", [sunAxis](const QJsonValue& value) {
        for (NumberField* field : sunAxis)
            Form::setOffReason(field,
                               value.isArray(),
                               "Off: the solar-panel normal is the Sun axis. Untick Sun axis: use the solar-panel "
                               "normal to give another axis.");
    });
    form.on("rf_link", [&form, pattern](const QJsonValue& value) { showPattern(form, pattern, value); });
}

} // namespace sms
