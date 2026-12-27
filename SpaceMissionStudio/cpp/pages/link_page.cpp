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
// The page of a radio link between two terminals.

#include "pages.h"

#include "check_list.h"
#include "choice_field.h"
#include "form.h"
#include "json_path.h"

#include <QLabel>

using namespace Qt::Literals::StringLiterals;

namespace sms {

namespace {

/// An antenna that is fixed to the body at one end of the link (decision XL-7).
void
antenna(Form& form, const QString& end, const QString& word)
{
    const QString path = end + "_antenna_";
    const QList<NumberField*> boresight = form.optionalNumbers(
        path + "boresight_b",
        word + " antenna fixed to the body",
        "Off: the antenna points at the other end (no pointing loss). On: it is fixed to its spacecraft, and the gain "
        "falls with the angle between its boresight and the other end, read from the run's attitude. Only for a "
        "spacecraft end, with attitude.",
        true,
        "Boresight (body)",
        { -1, 1, 3, 0.1 },
        { 0, 0, 1 });
    const QString axes = "xyz";
    for (int k = 0; k < boresight.size(); ++k)
        boresight[k]->setToolTip(
            QString("The boresight's %1 component in the body frame (normalized when used).").arg(axes[k]));
    form.numberWhile(qobject_cast<QCheckBox*>(form.field(path + "boresight_b?")),
                     path + "beamwidth_deg",
                     "Beamwidth [deg]",
                     { 0.1, 180, 1, 1, 30 },
                     "The antenna's half-power (3 dB) beamwidth; the gain falls by 12 (angle / beamwidth)² dB.");
}

} // namespace

/// Offers {"thirdBodies": [{"name", "label"}], "otherLinks": [...]} beside the names of the terminals.
void
linkPage(Form& form, const PageContext& context)
{
    QList<Choice> terminals;
    for (const QString& name : context.otherSpacecraft)
        terminals << Choice{ name, name + " (spacecraft)" };
    for (const QString& name : context.groundStations)
        terminals << Choice{ name, name + " (ground station)" };
    // Three columns, so the form fits a small screen.
    form.column();
    form.text("name", "Name", "The link's name: its plots and series are link.<name>.range, .doppler, ...");
    form.name("transmitter", "Transmitter", terminals, "The spacecraft or ground station that sends.");
    form.name("receiver",
              "Receiver",
              terminals,
              "The spacecraft or ground station that receives. Two spacecraft make a crosslink; a ground station at one "
              "end makes a downlink or an uplink.");
    QLabel* kind = form.fact("Kind", {}, {}, "kind");
    kind->setProperty("role", "caption");
    const auto showKind = [&form, kind, spacecraft = context.otherSpacecraft](const QJsonValue&) {
        const bool sends = spacecraft.contains(form.record()["transmitter"_L1].toString());
        const bool receives = spacecraft.contains(form.record()["receiver"_L1].toString());
        kind->setText(sends && receives ? "Crosslink" : sends ? "Downlink" : "Uplink");
    };
    form.on("transmitter", showKind);
    form.on("receiver", showKind);
    form.number("frequency_hz",
                "Frequency [GHz]",
                { .minimum = 0.001, .maximum = 1000, .decimals = 6, .step = 0.1, .scale = Scale::Giga },
                "Carrier frequency as transmitted; the Doppler shift is relative to it. Shown in GHz, saved in Hz "
                "(frequency_hz).");
    form.number("tx_power_w", "Transmit power [W]", { 0.001, 1e4, 3 }, "Transmitter RF output power.");
    form.number("tx_antenna_gain_dbi",
                "Transmit antenna gain [dBi]",
                { -50, 100, 2 },
                "Transmit antenna gain toward the receiver: its peak gain with a body-fixed antenna, else the antennas "
                "are taken as pointed at each other (no pointing loss).");
    form.number("rx_antenna_gain_dbi",
                "Receive antenna gain [dBi]",
                { -50, 100, 2 },
                "Receive antenna gain toward the transmitter.");

    form.column();
    form.number("system_noise_temp_k",
                "System noise temperature [K]",
                { 0.1, 1e5, 2, 10 },
                "Receiver system noise temperature. Lower is a quieter receiver.");
    form.number("data_rate_bps",
                "Data rate [Mbit/s]",
                { .minimum = 1e-6, .maximum = 1e6, .decimals = 6, .scale = Scale::Mega },
                "Data rate while the link closes; the data volume counts it. Shown in Mbit/s, saved in bit/s "
                "(data_rate_bps).");
    form.number("implementation_loss_db",
                "Implementation loss [dB]",
                { 0, 50, 2, 0.5 },
                "A fixed allowance for polarization, cable and implementation losses.");
    form.number("required_ebno_db",
                "Required Eb/N0 [dB]",
                { -50, 50, 2, 0.5 },
                "The Eb/N0 the receiver's modulation and coding need. The margin is the computed Eb/N0 minus this "
                "value.");
    form.check("light_time",
               "Correct for the light time",
               "The receiver at each sample's time, the transmitter where it was when the signal left it. Off: both at "
               "the same time.");
    form.number("grazing_altitude_km",
                "Grazing altitude [km]",
                { 0, 1000, 1, 10 },
                "Between two spacecraft, the central body blocks a line of sight that passes lower than this above its "
                "equatorial radius (an allowance for the atmosphere). A ground end uses its station's elevation mask.");
    auto* bodies =
        new CheckList("None: add the Moon or another third body in Environment first.", "%1 (not a third body)");
    QList<Choice> offered;
    for (const QJsonValue& body : context.offers["thirdBodies"_L1].toArray())
        offered << Choice{ body["name"_L1], body["label"_L1].toString() };
    form.edit("occulting_bodies",
              "Also blocked by",
              bodies,
              { .tip = "Third bodies that also block the line of sight (the central body always does). The list offers "
                       "the third bodies of Environment." });
    bodies->setChoices(offered);

    form.column();
    antenna(form, "tx", "Transmit");
    antenna(form, "rx", "Receive");
    QList<Choice> forwards{ { QJsonValue::Null, "Nothing: sends at its data rate" } };
    for (const QJsonValue& name : context.offers["otherLinks"_L1].toArray())
        forwards << Choice{ name, "Data received over " + name.toString() };
    form.name("forward_from",
              "Forwards",
              forwards,
              "Store and forward: the link sends only the data its transmitter received over the chosen link and has "
              "not sent yet (that link's receiver must be this link's transmitter).");
}

} // namespace sms
