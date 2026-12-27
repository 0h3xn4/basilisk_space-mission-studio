# Model power, the radio link and onboard data

Add a solar panel and a battery, a downlink to a ground station, and
instruments that fill an onboard memory.

The power budget is a group on the spacecraft's **Power** page; the
radio link and the data handling are groups on its **Communications**
page. The power budget needs
**Full attitude**, because the power depends on where the spacecraft
points. An antenna pattern other than **Fixed gain** needs it too.

## Power: panel and battery

1. Tick **Power budget (solar panel + battery)**.
2. Set the fields:

   | Field | What it sets |
   |---|---|
   | **Panel area [m^2]**, **Panel efficiency [-]** | The solar cells |
   | **Panel normal (body frame, 3 components)** | The direction in which the cells point |
   | **Bus idle power [W]** | The power that the spacecraft always uses |
   | **Battery capacity [W*hr]**, **Battery initial state of charge [-]** | The battery |

3. Run the scenario.
   The run records the battery charge and the power in and out. The
   charge decreases in eclipse.

Flexible solar arrays can supply the same budget from their own cells
(template **27**).

An [IDM-CIC import](idm-cic.md#power-from-the-model) can set these
values from the model:

- the bus idle power, from the power of the imported equipment in one
  system mode of the model, or from the duty-cycle average;
- the panel area and normal, from the panels of its solar arrays;
- the battery capacity, from a property of your team.

The file does not give the panel efficiency. Set it yourself.

The run can draw the load of the system modes of the power budget
instead of the constant **Bus idle power**
([Use the system modes in a run](budgets.md#use-the-system-modes-in-a-run)).

### Degradation of the cells

The panel efficiency is the beginning-of-life value. By default it does
not change. To see the end of life, choose a degradation model in the
project configuration file
([Change a parameter](project-configuration.md)):

```yaml
parameters:
  power.degradation: yearly_rate          # [-] or radiation_dose, none (default)
  power.degradation_per_year: 0.02        # [-] your cells' and orbit's
  power.years_in_orbit_at_start: 5.0      # [year] the run starts 5 years after launch
```

| Model | What it uses |
|---|---|
| `none` (default) | No change |
| `yearly_rate` | A loss each year (`power.degradation_per_year`) |
| `radiation_dose` | The NRL and NASA fit for triple-junction cells. It needs the yearly displacement damage dose of your orbit from SPENVIS (`power.displacement_damage_dose_per_year_mev_g`) |

The run then records `<spacecraft>.power.degradation_factor`: the
fraction of the efficiency that the cells keep. The equations, their
sources and flight data to choose a rate from are in
[the power model](../models/link-data-and-power.md#solar-array-degradation-degradation).

## Radio link to the ground

1. Add a ground station: click **Ground stations** in the scenario tree,
   then **Add**.
2. On the spacecraft's **Communications** page, tick
   **Downlink RF link budget**.
3. Set **TX power [W]**, **Carrier frequency [GHz]**,
   **Data rate [Mbit/s]** and **TX antenna gain [dBi]**.
4. Set the losses and **Required Eb/N0 [dB]**.
5. Choose an **Antenna pattern**:

   | Pattern | Use it for |
   |---|---|
   | **Fixed gain** | An antenna that follows the station, or a first estimate |
   | **Patch antenna (cos^n from the peak gain)** | A patch antenna on one face, before you have its datasheet |
   | **Gain table from the datasheet** | A real antenna: the gain against the angle from its datasheet |

6. Run the scenario.
   The run records `link_margin_db` and `link_closed` for each station.

The link closes when the station sees the spacecraft and the margin is
0 dB or more. A project configuration can ask for more margin
(`link.required_margin_db`, [the link model](../models/link-data-and-power.md)).

### Use an Eb/N0 table and an attenuation table

The page **Comms › Eb/N0 and attenuation** keeps the Eb/N0 values and the
path losses of your project, each with its source. The downlink uses one
of each.

1. Click **Comms › Eb/N0 and attenuation**.
2. Click **Add published values**.
   You should see rows for uncoded BPSK and QPSK, for the codes of
   ECSS-E-ST-50-01C and for JPL's LDPC codes. For a value of your own,
   click **Add Eb/N0 row**.
3. In **Required Eb/N0**, choose the row that the downlink uses.
   **RF link** is the number of the spacecraft's Communications page.
4. To add a loss, click the add button of **Attenuation tables**. Type
   the source, the frequency, and the loss at each elevation.
5. In **Path attenuation**, choose the table.

The run, the data downlink, the operations plan, **Comms › Link budget**
and **Results › Dashboard** then use both choices. A link between two
terminals (**Comms › Links**) keeps its own Eb/N0.

- **Data rate [Mbit/s]** must be the information rate, without the bits
  that the code adds. The Eb/N0 is per information bit.
- The published values are for an ideal decoder in white noise. Put the
  loss of the real receiver in the implementation loss.
- Between two rows, the loss is linear in the elevation. Below the first
  row, it grows as 1 / sin(elevation). Above the last row, it is the loss
  of the last row.
- If the table includes the gases, set `link.atmospheric_loss` to `none`.
- The page does not offer an entry whose number or source is TBD.

To size the link before a run:

1. Click **Comms › Link budget** (or **Tools › Link budget at a
   geometry...**).
2. Choose the spacecraft and the ground station.
3. Type the **Range**, or tick **Slant range of the orbit at the
   elevation**.
4. Type the **Elevation** and the **Pointing error**.
   You should see each value of the budget with its unit, and if the
   link closes.
5. Click **Show calculation** to see how each value was computed.

After a run, **What if...** on **Results › Dashboard** opens the page
at the geometry of the time cursor. The command
`spacemissionstudio link-budget scenario.json` gives the same values.
Add `--explain` to see how each value was computed
([Use the command line](command-line.md)).

To point the antenna at the station during the passes, use the
**Communications** page. Tick
**Comms pointing: Sun-pointing, ground station when in view** there
(template **19**).

### Find the Sun outages

1. Click **Comms › Sun outages**.
2. In **Look at**, choose **The run shown** or
   **A geostationary satellite**. For a satellite, give its
   **Longitude**, the first day and the number of days.
3. Choose what counts: a loss of C/N, or an angle to the Sun.
   You should see one row for each outage, with its start and its length.
4. Click **Save CSV...** to keep the list.

![Comms › Sun outages: the two seasons of a satellite over 19.2 deg east, at the station of template 19](../images/sun_outages.png)

The outages of a run also show on its **Timeline**. The method and its
limits are in [Sun outages](../models/sun-outages.md).

## Instruments and memory

1. Tick **Data handling: instruments, memory and downlink**.
2. Set **Memory capacity [Gbit]** and **Transmitter power draw [W]**.
3. Under **Instruments**, add one row for each instrument, with its data
   rate.
   The housekeeping data is also an instrument.
4. Run the scenario.

With the RF link on, the transmitter sends data each time that the link
closes. A full memory takes no more data, and the run counts the data
lost.

The run records `data_handling.stored`, `data_generated`,
`data_downlinked` and `data_lost`. The **Timeline** lists each downlink.
Template **26** fills a 3 Gbit memory from a camera and sends the data to
Berlin.

## Thermal sensor

A `thermal` sensor on the **Sensors and actuators** page models a
component on an outer face. It becomes warm in sunlight and cool in
eclipse (template **20**). For a full thermal model, see
[Thermal analysis](thermal.md).

## Templates to learn from

| Template | What it shows |
|---|---|
| 19 | Power and link together |
| 23 | A complete small satellite |
| 26 | Data from the instrument to the ground |
| 20 | A thermal sensor |

**More detail:** User Manual chapter 14,
[Data handling and the downlink](../../USER_MANUAL.md#data-handling-and-the-downlink).

---

**Next:** [Monte Carlo](monte-carlo.md) ·
[Read the results](read-the-results.md)
