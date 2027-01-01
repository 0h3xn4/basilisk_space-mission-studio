# Known limitations

What SpaceMissionStudio does not do, or does only in part, and why. Each
item was checked against Basilisk's own source.

## Dynamics, central bodies and navigation

* **Five integrators.** The app offers Basilisk's `svIntegratorEuler`,
  `svIntegratorRK2`, `svIntegratorRKF45` and `svIntegratorRKF78`
  (`schema.scenario.SimSettings`, `engine.service._INTEGRATORS`). It
  also offers Prince-Dormand 8(7) (`"dp87"`), for orbit-only runs.
  `"rkf78"` is the default. Basilisk 2.13.0 has more (RK4 and other
  Runge-Kutta variants). The app does not offer them.
* **A run with thrusters that fire in pulses does not use `"rkf78"`.**
  It uses `"rkf45"` in its place, because rkf78 gives a short pulse the
  wrong strength (decision TPI-1).
* **Spherical-harmonics gravity has a field for each central body but
  the Sun and Eros** (`engine.gravity_field`). Eros can use its shape
  model instead. The GM of the field is Basilisk's GM for the body, not
  the file's (1.4e-8 apart for Earth, 1.4e-6 for Mars; deviation D-07).
  Mean elements are for Earth only: they need the elements on the equator
  of the body, and the frame of the run is Earth's. What each field
  leaves out:
  * **Moon** (GRGM900C): degree 180 of 900, which is about 30 km on the
    surface. Very low orbits feel finer terms. The app turns the field
    to the principal axes of the Moon. But SPICE's `IAU_MOON` leaves out
    a part of the Moon's librations, up to 137 m on the surface between
    2000 and 2050. For this reason, a polar orbit at 100 km is 4 m off
    after one day. That is with degree 60, against the lunar orientation
    of DE421.
  * **Venus** (MGNP180U): degree 70 of 180.
  * **Mercury** (HgM008): degree 100, all that the field has. The app
    turns the field by 0.216 deg about the pole, because SPICE's
    `IAU_MERCURY` follows a crater and not the long axis of the planet.
    The turn is right for the years of MESSENGER. The spin rate of the
    field is not the one of SPICE, so the difference grows. In 2026, it
    moves a polar orbit at 200 km by 23 m in one day, and in 2050 by 61 m.
  * **Jupiter** (JUP365): the zonal terms J2 to J10. The planet's field
    is centred on the Jupiter barycentre (see below).
* **No relativity and no tides.** The orbit feels no relativistic
  correction, no solid tide and no ocean tide. An estimate of what is
  left out, from a two-body orbit with J2 to which each force was added:

  | Orbit | Relativity, 1 day and 7 days | Solid tides, 1 day and 7 days |
  |---|---|---|
  | 500 km, 97.4 deg | 2.5 m and 18 m | 22 m and 61 m |
  | 20 200 km, 55 deg | 0.3 m and 2.3 m | 1.1 m and 6.8 m |
  | Geostationary | 0.2 m and 1.2 m | 0.3 m and 2.1 m |

  In low orbits, the uncertainty of the drag is much larger. The
  difference is important for a comparison with a precise orbit tool. The
  ocean tides were not estimated.
* **Arms, booms, docking and contact (`engine.arms`, `engine.docking`,
  `engine.approach`, `engine.contact`).** The model pages list every limit:
  [Arms and booms](../models/arms-and-booms.md),
  [Docking and separation](../models/docking-and-separation.md) and
  [Contact studies](../models/contact.md). The important ones:
  * The segments are rigid. Drag, solar pressure and shadows do not see
    them.
  * A run has no contact. Spacecraft that miss the port go through each
    other. A contact study is beside the run.
  * The guided approach has an ideal force and exact navigation, and no
    abort.
  * The control gains do not change when two spacecraft join.
* **Ground link (`ground_link`).** [The ground link](../models/ground-link.md)
  lists every limit. The important ones:
  * It uses only this computer (127.0.0.1), because it has no password and
    no encryption. It is for a simulation, not for a real spacecraft.
  * A ground tool cannot change the pointing mode. AIT-Core cannot send
    commands.
  * Over UDP the run cannot see whether a packet arrived.
  * An installation from source does not have it.
* **Payloads (`payloads`).** [Payloads](../models/payloads.md) and the page
  of each kind list every limit. The important ones:
  * A payload is beside the run. A run counts with its data, power and heat
    only after you pass them on, as the mean of an orbit.
  * The camera has perfect optics, a clear sky and the radiance that you
    type. A real camera is less sharp.
  * The infrared camera has a clear sky and a black ground, and no sunlight
    in a band near 4 µm.
  * The radar has one beam and an ideal antenna and processing. It has no
    wide mode with several beams, and the app does not make an image.
  * The signal receiver has the same gain in its whole beam. Its
    transmitters are all alike, and there are no other radio users. The app
    has no map of ships or aircraft.
  * The weather profiles use the nominal slots of the navigation satellites.
    The number and the spread of the profiles are right, but the time and the
    place of a single one are an example.
  * The altimeter has no delay-Doppler (SAR) mode. Its repeat has only J2,
    without drag, and you give the errors of the orbit and the corrections.
  * The camera for other satellites and debris takes each target as a sphere
    without shine. The app has no catalogue of satellites. It is not for
    collision warnings.
  * The beams of the broadband antenna are fixed to it, and all send at the
    same time. Rain is only a margin. The limits of the radio rules are not
    checked.
* **Small bodies and landmark navigation (`engine.small_bodies`,
  `engine.polyhedron`, `engine.landmarks`, `engine.landmark_navigation`).**
  * 433 Eros only, and only as the central body. One run of at most 100
    days (segmented runs around it are not verified), in the 1900 to 2100
    of the ephemeris kernel.
  * The gravity of the shape is at constant density.
  * The shadow of Eros is a sphere of its 8.42 km mean radius (the
    eclipse model of Basilisk takes only spheres).
  * Basilisk's `pinholeCamera` does not check if other terrain hides a
    landmark. No image is rendered.
  * The filter knows the shape, GM, spin, attitude and landmark positions
    exactly. It leaves out the pull of the Sun and the light pressure
    (its process noise covers them). Thus the results are optimistic.
* **Optical navigation (`engine.opnav`, `engine.optical_navigation`).**
  * No image is rendered or processed. The centre and the size of the
    disk come from the true geometry with Gaussian pixel noise.
  * Real image processing finds the centre of a crescent offset from the
    centre of the planet. Here the two are the same, so the results near
    90 deg phase are optimistic.
  * Attitude knowledge is perfect (the converter reads the true
    attitude).
  * Earth, the Mars barycentre and the Jupiter barycentre only (the
    bodies that Basilisk's `pixelLineConverter` and `relativeODuKF`
    know). One run of at most 100 days.
  * The model of the filter is two-body. The Sun and the higher gravity
    terms act in the run but not in the filter. Its 3-sigma bounds held
    94-95 % of the axis errors in the measured runs, which is a little
    optimistic.
* **Mars and Jupiter are their system barycentres** (`"mars barycenter"`,
  `"jupiter barycenter"`). The planetary ephemeris (DE430 or DE440) gives no
  state for the planets themselves. Basilisk gives each barycentre the radius
  of the planet, and Mars its mass. Jupiter gets the mass of its whole system
  (see the next item).
  * The Mars barycentre is about 0.2 m from the centre of Mars (Phobos
    and Deimos).
  * The Galilean moons move the Jupiter barycentre by up to about 230 km
    (the sum of their mass ratios times their orbit radii). This is
    important for close Jupiter orbits.
* **The gravity of Jupiter is 0.02 % too strong** (known fault, found on
  2027-01-01, SRelD K-79). With Jupiter as the central body, a run uses
  Basilisk's gravity constant, 1.26712768e17 m³/s². That is the one of the
  whole Jupiter system. The constant of the planet alone is 1.26686532e17
  m³/s² (JPL, `gm_de440.tpc`). In an orbit at a height of 3500 km, the
  position is about 1480 km off after one day. Two other planets have much
  smaller differences:
  * Mercury is 9.6e-6 too strong. That is 4.6 km in one day in an orbit
    at 400 km.
  * Mars is 1.4e-6 too weak. That is 0.8 km in one day in such an orbit.

  Orbits around the Earth are not affected.

## Sensors, actuators and attitude control

* **A magnetic field for the Earth, Mercury and Jupiter only.** The
  Earth's is the World Magnetic Model. Mercury's and Jupiter's are a
  dipole at the centre of the planet (`engine.magnetic_dipole`). Basilisk
  has no field for the Moon, Venus, Mars or the Sun. There, the app
  refuses a magnetometer, magnetic momentum management, a residual dipole
  and momentum-bias torque rods. What a dipole leaves out:
  * Mercury's dipole is in truth 479 km north of the planet's centre.
    400 km above the north pole the real field is about 1.7 times the
    app's.
  * The field at Jupiter's surface goes from about 2 to 22 gauss, the
    dipole's from 4.2 to 8.4. The higher terms fall off faster than the
    dipole, so the difference shrinks with the distance.
  * The currents of the magnetosphere. At Jupiter they add about 100 nT,
    as much as the dipole gives at the equator 16 radii out.
* **Each actuator kind other than `"reaction_wheel"` has a specific
  role.**
  * `"thruster"` is either the primary attitude control (real
    `thrusterDynamicEffector` + `thrForceMapping` + `thrFiringSchmitt`),
    or the desaturation hardware of `MomentumDumpingConfig`, together
    with `"reaction_wheel"`. A spacecraft uses `"reaction_wheel"` or
    `"thruster"` for control, not both.
  * `"magnetic_torque_rod"` is only the desaturation hardware of
    `MagneticMomentumManagementConfig`: continuous RW momentum biasing
    through the real geomagnetic field, not a discrete burst.
  * The rods can also stop a tumbling spacecraft at the start of a run
    (`detumble`, schema 37). Reaction wheels then take over.
  * The rods also steer a momentum-bias spacecraft (`fsw_mode:
    momentumBias`), together with its pitch wheel.
  * There is no attitude control with magnetic torque rods only. Thus the
    validation refuses a `"magnetic_torque_rod"` actuator without one of
    these three roles, with a specific error.
  * `"control_moment_gyro"` comes at least in pairs, and is then the only
    control hardware of the spacecraft (schema 19).
* **By default, the attitude control loop closes on the true state.**
  * `simpleNav` is in the loop (not the raw `scStateOutMsg`). Its error
    is zero, except when you turn on **Navigation error** (User Manual
    section 6, "Navigation error"). That adds a bounded random-walk error
    to the attitude, rate, Sun heading, position and velocity.
  * The one exception is `fsw_params['use_css_estimation']` of
    `fsw_mode: sunSafePoint`. It drives the controller from a real
    `cssWlsEst` weighted-least-squares estimate. The estimate comes from
    a dedicated `coarse_sun_sensor` cluster, not from the truth (see
    `14_css_sun_heading_estimation.json`).
  * Albedo (the sunlight that the planet reflects) reaches only the
    coarse sun sensors, from Earth or Mars. Basilisk's `simpleSolarPanel`
    takes no albedo. Thus the solar arrays and the power budget see the
    Sun only, and the thermal sensors see no albedo or planet infrared.
  * The albedo map is a 2018 annual mean (CERES) or a TES mean, not the
    clouds of the day.
  * The app does not build a full attitude determination filter (star
    tracker + rate gyro + reaction-wheel speeds through Basilisk's
    `inertialUKF`), on purpose. No clean Basilisk example was found to
    verify one against.
* **A controller of your own** (`designedController`, or a law in C).
  [The page of its model](../models/flight-software-and-navigation.md#a-controller-of-your-own)
  says what is calculated. The margins are those of a linear model of the
  loop. The controller test flies one scenario from one attitude. Neither
  qualifies a controller for flight.
* **The reference gains of `engine.fsw.DEFAULT_MRP_GAINS` (`K=3.5`,
  `P=30.0`) are for a 900 kg*m^2 spacecraft.** They come from Basilisk's
  own `examples/BskSim` reference, with its FSW task at a 0.1s rate.
  * On a much smaller spacecraft without scaling (the default inertia of
    this schema is 10 kg*m^2), the discrete-time control update diverges
    to NaN in seconds.
  * Thus `engine.fsw.build_mrp_feedback` scales K and P by the
    `inertia_kg_m2` of the spacecraft relative to the 900 kg*m^2
    reference (`_default_mrp_gains_for_inertia`). It does this when
    `SpacecraftConfig.control_params` does not set `K` and `P`.
  * A real Basilisk build confirms that the scaled gains converge, also
    at the coarse default `dynamics_task_rate_s` of the schema, where the
    reference gains diverge (`tests/test_default_mrp_gain_scaling.py`).
  * Explicit `control_params={"K": ..., "P": ...}` override the scaling,
    without a change. That choice is yours.
  * Some templates set their own gains or task rate
    (`07_attitude_pointing_with_adcs_hardware.json`, the scaled
    `control_params` of `14_css_sun_heading_estimation.json`, the finer
    task rate of `06_attitude_pointing_basic.json`). These settings are
    not necessary now, but they do no harm.
  * The attitude form shows the gains that the run applies, not the
    reference values.

## Monte Carlo

* **Monte Carlo dispersions** (User Manual chapter 11) cover the dry
  mass, starting attitude, orbital elements, inertia and body rate. They
  also cover the drag and SRP coefficients, the propellant mass and the
  centre of mass. Further, they cover a scale on the atmospheric density
  and the errors of the burns, thrusters and wheels.
  * The density scale is one number for each run. It is constant for the
    whole run and the same for each spacecraft with drag.
  * Thus a density model's error that changes with time, place or solar
    activity is not modelled. F10.7 and Ap are not dispersed (decision
    MC-37).
  * The app does not offer raw Cartesian position and velocity
    dispersion, on purpose. Basilisk's Cartesian dispersion classes
    replace each component with an absolute random value, not a
    perturbation around the nominal orbit. The orbit varies as orbital
    elements instead.
  * The Monte Carlo view keeps only the position and velocity of each run
    (not the attitude, wheel speeds or other series). With a pointing
    budget, it also keeps the angle of the attitude error. To see each
    series of one case, run it again (**Run this case**,
    `monte-carlo --case N`).
  * **Run this case** needs the batch's own scenario, without changes.
    It also needs the reference data files that the case used in the
    batch. It refuses, for example, a newer space-weather download. It does not
    work with the live 3D View.
  * The window checks the data files only when it builds the case, after
    it clears the run that it showed before. It does not check the data
    files of a case that crashed, or of a batch of 2.13.1 or earlier.
    Their batch did not keep them.
* **`monte_carlo.thread_count > 1`** was run in the Linux environment of
  this project (template 25 and three-run batches with 3 threads,
  Basilisk 2.13.0). The schema default stays `1`. A batch uses at most
  one process for each CPU. The validation refuses more than 256
  processes or 100 000 runs.
* **Without a batch seed, two Monte Carlo batches of the same scenario
  draw the same samples.** The Monte Carlo controller of Basilisk seeds
  each run from its number (SRelD K-24).
  * For an independent batch, set **Scenario › Monte Carlo › Batch seed**
    (`monte_carlo.seed`). Each run then draws from the seed and its
    number, and the same seed gives the same batch again.
  * The seed relies on the order in which Basilisk 2.13.0 seeds, builds
    and draws a run. With a Basilisk that uses a different order, each
    run of a seeded batch fails with a message (SRelD K-49).
* **The node limits of a thermal Monte Carlo** count the runs in which
  a node leaves its operating or survival range at a time step.
  * The bound is one-sided and assumes independent runs. The app gives
    it only with the `confidence` of the thermal Monte Carlo.
  * A run whose draw the model refuses counts as outside every range.
  * A thermal batch of 2.14.2 or earlier has no node limits: run it
    again.
* **The sensitivity of a Monte Carlo batch is one drawn value against
  one outcome at a time** (Spearman's rank correlation, or Pearson's).
  * There is no partial correlation and no variance-based index. Thus it
    does not separate the effects of several drawn values. It says "goes
    with", not "causes".
  * A pair needs 3 runs and a value that varies.
  * The percentiles describe the runs, not the distribution that the
    runs come from, and they have no confidence. The default set (1, 5,
    50, 95 and 99 %) is the one that the owner confirmed (decision MC-27;
    `monte_carlo.percentiles`).
  * For these statistics, the final offsets are read to the millimetre.
  * The command line prints the statistics and the ten strongest
    correlations. The batch report has every pair.
  * For a thermal or operations batch, the band around the mean is the
    mean plus and minus 3 standard deviations, labelled "not a
    probability bound".
* **The batch report** (**Export report...**, `monte-carlo --report`)
  takes the processes and the dispersions from the
  `archive.provenance.json` of the batch.
  * A batch of 2.14.2 or earlier did not record them, and its report
    says so.
  * The Runs table of the command line (`--csv`, `--summarize`) is the
    table of the first spacecraft. **Export table CSV...** in the window
    exports the table that it shows.
  * `--summarize` reads only the batch folder. It does not compare the
    batch with a scenario.
  * You can add cases to an orbit batch only (**Add cases...**,
    `--add-cases`), not to a thermal or operations batch.
* **The check that a dispersion contains the value of its spacecraft**
  works only while Monte Carlo is on. It covers only the dry mass and
  the drag and SRP coefficients. It does not check the starting attitude. The
  warning that a batch was run with a different scenario needs the
  `archive.provenance.json` of the batch. Thermal and operations batches
  have none, so the app does not compare them.
* **Monte Carlo keeps a fixed set of data for each run.** These are the
  position and velocity of each spacecraft, and the Overview figures of
  the run as its outcomes. A pointing budget adds the angle of the
  attitude error. The schema has no selection of the series to
  keep for each run. A custom outcome (`monte_carlo.outcomes`, decision
  MC-48) keeps one number of another recorded series (for example the
  largest wheel speed), not the series.
* **A Monte Carlo requirement limits one outcome** (at least or at most
  a value). Its bound is one-sided: an upper bound on the probability of
  not meeting it. It assumes independent runs, each with one probability
  of failure. There is no requirement on a combination of outcomes. A
  crashed run counts as not meeting every requirement.

## Environment models

* **The Earth's albedo and infrared pressure is simple.** Since schema
  34 a spacecraft can feel the Earth's albedo and infrared
  (`earth_radiation_pressure`; see
  [Environment data](../models/environment-and-data.md#earth-albedo-and-infrared-pressure)).
  * Basilisk's `earthRadiationModel` gives the fluxes at its defaults: a
    constant albedo of 0.3 and infrared of 237 W/m^2, with no albedo map,
    clouds or seasons.
  * The infrared pushes with the visible-light coefficients of the
    surfaces. Facets see each source from one direction, not from the
    whole visible cap.
  * The force module is the app's own: the effector that Basilisk's
    documentation names, `facetERPDynamicEffector`, is not in this
    Basilisk build. An exported script does not rebuild that module (the
    check lists it as not shown). It costs about 0.7 ms per dynamics step.
* **The tabular atmosphere depends on the altitude only**
  (`space_weather.atmosphere_model: tabular`). This is so for the three
  published profiles and for your own table. It has no latitude, local
  time or solar activity, and a density of 0 beyond the ends of the
  table
  ([Environment data](../models/environment-and-data.md#the-atmosphere)).

## 3D models and the IDM-CIC import

* **3D models (`spacemissionstudio.model3d`).**
  * The facet effectors of Basilisk treat every facet as exposed when it
    faces the flow or the Sun. One part shades another only when you turn
    on [facet shadowing](../user-manual/3d-model.md#facet-shadowing).
    You can leave out the faces where parts touch, for each part.
  * Cylinders, cones and spheres give flat facets that share the true
    curved area (16 by default). Their mass properties are exact.
  * An imported mesh gives one facet for each flat plane. A curved mesh
    gives many, and over 200 facets the app does not apply the facets of
    the model.
  * A *solid* mass distribution needs a closed mesh. An open mesh can
    only be a *shell*.
  * The center of mass is fixed: propellant that drains does not move
    it.
  * Facets apply only in full-attitude runs. An orbit-only run keeps
    `drag_area_m2` and `srp_area_m2`.

* **IDM-CIC import (`spacemissionstudio.idm`, `idm_import`).**
  * The import is checked against hand calculations on a synthetic
    model, not against IDM-CIC's own mass report: no example model
    stores the totals of IDM-CIC.
  * Some conventions are assumed, and the import reports them as such:
    * the corner of extruded triangles and quadrangles;
    * sphere and torus centres;
    * inward thicknesses;
    * the straight part of the tank between z = 0 and its height.
  * Not modelled, with the mass kept as a point: STEP and Collada shapes,
    pipes, paths, labels, Boolean intersections and section planes. The
    import ignores rounded box edges and the stretch factor.
  * The import reports a typed-in inertia matrix, mass margins and
    maturity levels, but does not apply them. It does not import thermal
    data and the dissipation of the power modes.
  * The power budget has one constant load. The import sets it to the
    total of one system mode (or the duty-cycle average), not to a
    timeline of modes. An equipment that a system mode does not set
    counts as 0 W.
  * The panel area is the largest flat face of each solar array panel
    along one normal line. The import does not read panels along other
    lines, or the side that carries the cells. A power budget that the
    import makes has the panel efficiency and battery of the editor
    until you set them.
  * The import finds devices by their names only. A sensor without a
    catalog product runs with the defaults of Basilisk until you set its
    values (the pre-run checks say so). The import adds wheels and
    magnetorquers only with a product or properties that give their
    values.
  * A thruster goes to the equipment of the 3D model for the design
    checks, not to the simulated actuators. By default, the import adds
    it only when a plume cone shows its direction. It does not read the
    specific impulse.
  * The import lists batteries, but does not add them. Solar arrays can
    set the panel of the power budget, and the capacity property of a
    battery can set its battery.
  * The import reads a team's properties only when they are mapped, in
    the unit that the user gives. The file states no unit for an untyped
    value, and the description of the format states none for a typed
    one.
  * Ten values can be mapped:
    * the wheel torque, inertia, speed and momentum;
    * the magnetorquer dipole;
    * the star tracker and gyro noise;
    * the sun sensor field of view;
    * the thruster thrust;
    * the battery capacity.
  * The file has no boresight field. The import reads the axis of a
    device from its shapes: a field-of-view cone, or the cylinder of a
    wheel or magnetorquer. Without such a shape, the axis is +z of its
    equipment frame.
  * The angle of a cone is the field of view of the mount, shown in the
    3D view. It does not set the simulated field of view of a sun sensor,
    because a drawn cone can be a margin and not the specification.
  * The import reads the cone of a thruster as its plume: the thruster is
    at the tip of the cone and pushes against it. A nozzle drawn as a
    cone larger than the plume becomes the plume, with its throat as the
    start.
  * The origin of the body frame is that of the body element. The user
    can put it at the centre of gravity of the model as imported (to the
    micrometre). A position typed in a form that shows
    fewer decimals (the fuel tank's, to the millimetre) moves to that
    precision.
  * The import reads model versions 3.4 and 3.5, and others with a note.
    The IDM-CIC licence was not available to review. The reader uses only
    the published description of the format.

## ROE formations

* **ROE formations (`engine.roe`, `engine.roe_formation`).**
  * The chief must be near-circular (eccentricity up to 0.01) and
    inclined. The guidance is the near-circular one (D'Amico), and the
    inclination vector needs a node.
  * Earth only, with J2 in the gravity model: the mean elements and the
    J2 state transition matrix are Earth's J2 theory. Higher harmonics,
    the Sun and the Moon act in the run but not in the guidance.
  * Differential drag: the impulsive law compensates the steady decay of
    the relative semi-major axis that it measures. The changes of the
    decay in a day (day and night, solar activity) are corrected as
    errors, after they occur. All of the decay during a drift is also
    corrected in this way.
  * The estimate needs four orbits of data first. The continuous law has
    no compensation: its feedback corrects the decay.
  * One run of at most 100 days. ROE formations are not split into
    segments.
  * A follower cannot have both an ROE formation and phasing keeping.
  * The impulsive law fires only in sunlight. A burn whose location is in
    eclipse waits for a different burn. The formation can move in that
    time (template 29's along-track offset slips 2 km this way).

## Lambert transfers of the Mission Sequence

* **With one or more whole turns, the app takes one of two solutions and does
  not say so** (known fault, found on 2027-01-01, SRelD K-80). This is a
  `lambert_transfer` with a **Number of revolutions** above 0. Two transfers
  then reach the target in the same time, and the app always flies the first
  one of Basilisk's solver. It can need much more fuel than the other: 3.78
  km/s in place of 1.05 km/s in the tested case. The transfer does reach its
  target.
  * Compare the delta-V with that of other times of flight.
  * With 0 revolutions there is one solution, and the fault does not occur.

## Finite burns of the Mission Sequence

* **A finite burn has a constant thrust and does not use the attitude or a
  tank.** The propellant leaves the mass of the body only. A burn shorter
  than a dynamics step is spread over that step. The gravity loss is
  against an instant burn in two-body gravity. See
  [Finite burns and stop events](../models/finite-burns.md).

## Orbit design

* **The orbits on Orbit › Orbit design are for the zonal field of the
  Earth.** The Sun, the Moon, drag and the tesseral terms move a run away
  from them. The check runs had the Sun and the Moon and no drag. Their
  ground track closed within 2 km after a cycle of up to ten days, and
  within 4 km for a Tundra orbit. See [Orbit design](../models/orbit-design.md).

## Coverage

* **The numbers on Orbit › Coverage are those of the run.** A short run
  gives gaps that are too short. Clouds, terrain and the limits of the
  spacecraft do not count. See [Coverage and revisit](../models/coverage.md).

## Orbit knowledge

* **Orbit › Orbit knowledge is an estimate of what is possible, not an
  orbit determination.** It has the noise, the passes, a range bias and
  the error of the drag. It leaves out errors of the stations, the clocks,
  the air and the burns. It is for orbits around the Earth. See
  [Orbit knowledge](../models/orbit-knowledge.md).

## A TLE from a run

* **A TLE follows a run within some kilometres for some days.** SGP4 does
  not have the forces of the run, and it cannot follow a burn. The page
  **Orbit › TLE from a run** shows the distance. It is for orbits around
  the Earth. See [A TLE from a run](../models/tle-from-a-run.md).

## Sun outages

* **The noise is that of the quiet Sun, through a Gaussian main lobe.** An
  active Sun is several times brighter. For a dish of more than about 1 m,
  the loss is an upper estimate. A geostationary satellite stands still on
  the equator. See [Sun outages](../models/sun-outages.md).

## Trapped radiation belts

* **The flux on Orbit › Radiation belts is a long-term average.** It
  is good to about a factor of 2. At the edges of the belts and in low
  orbits, the error can be larger.
  * There are no storms, no solar particles and no cosmic rays.
  * The electron maps (AE8) are not in the app. The user downloads them,
    because their licence does not let the app contain them.
  * The maps are read in the magnetic field that they were made with. So
    the South Atlantic Anomaly shows where it was in 1960 or 1970.
  * For the Earth only.
    See [Trapped radiation belts](../models/trapped-radiation.md).
* **The dose on Orbit › Radiation belts › Dose is of the trapped
  particles only.** It has the accuracy of the flux.
  * Solar particle events and cosmic rays are not in it. In high and
    polar orbits they can add a large part.
  * Without the electron maps, it is the dose of the protons only. The
    app then shows no total.
  * The shield is aluminium, with one thickness on all sides. The other
    parts of the spacecraft are not counted.
  * The nuclear reactions of the protons are left out. That is a few
    percent up to 40 mm, and more than 10 % behind 100 mm.
    See [Radiation dose behind a shield](../models/radiation-dose.md).

## Analyses built on the 3D model

* **Analyses built on the 3D model (`analyses/`, `model3d/raycast.py`).**
  Out of scope, by design:
  * Any change to Basilisk. Self-shadowing in drag and solar radiation
    pressure (facet shadowing, schema 22) is the app's own module in place
    of Basilisk's facet effectors. It holds the force over each dynamics
    step and keeps moving parts in their deployed state. It leaves out
    light reflected from part to part and the flow's thermal spread.
  * Radiation effects, and a dose with the shielding of the 3D model.
    **Orbit › Radiation belts › Dose** gives the dose behind aluminium
    of one thickness
    ([Radiation dose behind a shield](../models/radiation-dose.md)).
  * Structural analysis (the stiffness and the fundamental frequencies
    are not checked against a launcher).
  * Plume physics (the plume check is a cone of the user's half-angle).
  * Reaction-control (RCS) sizing, high-fidelity break-up, and CubeSat
    checks (the target is 100 kg and above).

  Limits of what is done:
  * Model parts do not move during a run. A joint of the model gives only
    its stowed and its deployed angle. The checks use both
    configurations, and the run analyses use the deployed one. Only the
    3D View and the ray-traced thermal model turn the solar arrays that
    a drive turns. The analyses do not follow the deflection of a flexible array (decision
    D-04). There is no mass-property switch at a deployment in the
    Mission Sequence (D-05).
  * Ray-cast results are sampled, and each has its standard error. To
    make it smaller, increase `model_analyses.samples`.
  * The atomic-oxygen density counts all the neutral density as oxygen,
    an upper bound (D-08). Brightness is diffuse only (D-10). "Dark" is
    the Sun below a depression angle, by default geometric sunset (D-17).
  * The disturbance torques use the centre of mass and the inertia of
    the hub. Moving propellant and flexible arrays do not change them.
  * The launcher envelope library is empty: the envelope and its limits
    are the user's, with their source (D-11). The 3D model editor's
    Budget and launcher tab takes the user's own envelope.
  * No margin is necessary on the wheels and magnetorquers. The app flags
    only a shortfall (D-18).
  * The re-entry estimate is preliminary and simplified: one lumped mass
    for each part, a planar descent, the emissivity bracketed. It is not
    a substitute for DAS, DRAMA or SESAM. Its population density is the
    user's (D-16).
  * The descent of the re-entry estimate takes a fixed 0.05 s step to
    the ground. Thus a very light part with a large surface (one that
    falls at under 1 m/s) can take minutes to estimate (D-23). See
    [the method](../models/reentry.md).
  * Star-tracker Sun, Earth and Moon exclusion angles have no default,
    because no datasheet could be read (D-12).

## The JSON page and the 3D View

* **The JSON page (`gui/code_editor.py`, `gui/json_assist.py`,
  `gui/json_refactor.py`).**
  * It is Qt's own text editor (decision JE-01): no code folding, no
    multiple cursors, no minimap.
  * Completion offers what the records of the scenario and the choices of
    the validation allow. The `params` of a device offer what its form
    offers for its kind, and the JSON page does not check them. The
    `params` of a mission step that its kind does not read are a warning
    (the run ignores them).
  * Rename (F2) covers spacecraft, ground stations and 3D model parts, as
    their forms do. You rename devices and materials in their forms.

* **The 3D View (`engine/scene3d.py`, `gui/mission_view_widget.py`,
  `gui/assets/mission_view/`).**
  * The view draws the series of the run, after the run. It has at most
    1,500 frames spread over the run (playback picks the nearest). The
    attitude of each spacecraft is the nearest recorded one: an MRP that
    switches to its shadow set cannot be interpolated.
  * The ground track, the map, the stations and their line of sight use
    the Earth-fixed frame of the run (`operations.geometry.earth_dcm`;
    audit 2026-12 SIM-12). With the Earth orientation files, it is
    ITRF93's rotation from ERFA (IAU 2006/2000A, UT1 taken as UTC, no
    polar motion; within 0.4 km). Without them, it is IAU_EARTH. Before, the
    Earth turned by the Earth rotation angle about J2000's pole: up to
    21 km off in 2030.
  * The globe itself turns about J2000's pole by the same frame's angle;
    the Earth's pole is about 0.17 degrees from it in 2030.
  * Only for Earth-centred runs, the view draws these:
    * the direction of the Sun (ERFA's `epv00`, in J2000);
    * the Moon (its low-precision formula: about 0.3 degrees, 0.3 % in
      distance).
  * The C++ view of the installers draws Mars, Mercury, Venus, the Moon,
    Jupiter and Eros with their maps or shape. An installation from
    source draws them as plain spheres.
  * The stars are fixed in the inertial frame (no
    precession, no aberration).
  * The picture of the Earth has 0.6 km a pixel at the equator. Seen
    from below about 600 km, it is a little soft. An installation
    from source, without the C++ view, has 10 km a pixel. It shows July
    2004: no clouds, no night lights, no other season. The blue of the
    sea shows the depth of its floor, not how the sea looks.
  * A spacecraft goes dark in an eclipse only in the C++ view. No part
    casts a shadow on another one.
  * The card with the values of a spacecraft needs the C++ view. An
    installation from source shows no body rate, battery, data and
    propellant while a run goes on (decision VAL-12).
  * The card has no temperatures and no time to the next contact.
  * Frame time of the web view (an installation from source) at 1296 x
    720 pixels in software rendering (SwiftShader, no graphics card,
    2026-11-10):
    * full quality: 67 ms (15 frames a second);
    * reduced quality: 40 ms (25 frames a second; 27 ms when the view
      follows a spacecraft).
  * When a frame takes longer than 50 ms, the view selects reduced
    quality. The full-quality target of 20 frames a second is not met
    in software rendering. With a graphics card it was not measured.
  * In an installation from source, the first run in the view holds the
    window for about 0.12 s, because Qt WebEngine starts then.
  * No video file.
    **Show › Export frames…** writes numbered pictures for a video tool.
  * **Live** (Show in 3D View while running; `engine/live_view.py`):
    the probe samples each spacecraft about 200 times an orbit, in whole
    dynamics steps (never more often than the step). It samples at most
    20,000 times a run (100,000 with a pace).
  * Between samples the view shows the last one. With a large dynamics
    step and a slow pace, the spacecraft moves in jumps. The page is up
    to one tick (50 ms) behind the run.
  * Live shows the position, the velocity, the attitude, the solar array
    drives, the joints, the eclipses and the values on the card. The
    equipment, the stations and the ground track come from the scenario.
  * Live does not work in SIL mode (the SIL runner builds its run) or in
    a Monte Carlo batch (separate processes).
  * Pacing only waits. A run slower than its pace runs at its own speed.
    A run more than 1 s behind does not catch up.
  * The wait is in slices of 50 ms, so Cancel has an immediate effect.
    The run then finishes its chunk (1/60 of the run) without pace before
    it stops.
  * The measured cost of the probe is the run time without and with it.
    The conditions: 2026-11-10, this development computer, best of 3,
    three other runs on the other cores.

    | Template | Run | Without | With | Increase |
    |---|---|---|---|---|
    | 01 | 1 day, 30 s step, 2,881 samples | 0.81 s | 0.96 s | +19 % |
    | 04 | six spacecraft, 2,881 samples | 6.80 s | 7.41 s | +9 % |
    | 06 | 0.1 s step, 43,200 steps, 151 samples | 21.25 s | 22.13 s | +4 % |
    | 08 | Mission Sequence | 2.76 s | 2.85 s | +3 % |
    | 10 | | 2.42 s | 2.54 s | +5 % |
    | 22 | | 2.22 s | 2.30 s | +4 % |
    | 28 | | 9.28 s | 9.45 s | +2 % |

  * The probe costs about 50 µs a sample for one spacecraft, and about
    1 µs a dynamics step. Without the live view, the app does not add
    the probe, and it costs nothing.
  * The GUI thread uses at most about 20 ms a tick on a live run: up to
    400 samples a tick (2,400 spacecraft states). The measured time is
    4 ms for 400 samples of one spacecraft and 15 ms for 400 samples of
    six. When a run is sampled faster than that, the view is behind it
    and then catches up.
  * Frame time during a live run is 40 to 65 frames a second. The
    conditions: 1264 x 689 pixels in software rendering (llvmpipe, no
    graphics card, reduced quality). The run is in the same process, and
    the value is the median of 20 frames (2026-11-10).
    * Whole orbit: 25 ms (template 19 at 100× real time; template 04,
      six spacecraft, as fast as possible).
    * Follow: 20 ms (template 28 at 100×) and 15 ms (template 06 as fast
      as possible).

## Planned, not yet built

The project's [backlog](../../BACKLOG.md) lists the planned work.
Examples from the lists above: solar protons in the radiation dose, and
more data of each Monte Carlo run.

## Known limits of this version

* **The packages carry no space weather** (audit 2026-12 Q-02). On the
  first start, the app asks to download it. Before a drag study,
  download the current file again. Use the **Fetch or update reference
  data?** card on **Home**, **Settings › Reference data**, or
  `spacemissionstudio spaceweather-download`. The copy in a source
  checkout has observations to 2026-12-07.
* **Firmware in the loop runs on your computer, not on your board.**
  **Software › Firmware** builds your C code for this computer and runs
  it against the app's models. It shows errors in the code's logic. It
  does not show the timing, the registers or the drivers of the target
  processor. `fil size` gives the code size on a microcontroller, and a
  32-bit build shows a type that wraps there.
* **A Monte Carlo batch has no signature.** `--case`, `--summarize` and
  `--add-cases` read only the pickle-free summary of a batch, never its
  `.data` pickle files (audit 2026-12 BLD-01). The app reads only the
  run files that a batch wrote itself. On Linux and macOS your account
  must also own them (decision AR-7). But the
  app cannot tell if someone changed the numbers in the summary of a
  batch that you received. A key of your own (HMAC) would not show that
  either, because the sender's key is not yours; it would need signed
  batches with keys you exchange, which the app does not have.
* **The element plane of the central body is its equator at the
  epoch, not of date** (SIM-07, decision EF-1). With **Element plane**
  set to the body's equator, the pole is read once, at the scenario
  epoch, and kept for the whole run. The Moon's pole moves by a few
  degrees over the years. In a long Moon run the elements drift a
  little from the equator of the day.
* **The coarse sun sensors and the thermal sensor read the eclipse a
  little behind their own time** (decisions SIM6-1, AR-8). With rkf78
  and dp87 the eclipse they read is the one of the middle of the last
  step, half a step behind; with the other integrators it is a whole
  step behind. Their output differs only in the one step at a shadow
  entry or exit. At a 10 s step in low Earth orbit, a shadow edge
  reaches them about 5 s late (10 s with rk4).
* **Some actions hold the window for longer than the 50 ms that the
  interface aims at** (SRelD K-19, K-23). A change of the theme
  takes about 1 s with a scenario open. The first visit to a spacecraft
  page takes about 0.6 s, in blocks of up to 0.25 s. Opening a template
  takes up to 0.5 s. These were measured on one Linux computer on
  2026-12-25 (audit LIM-2).
* **The installers ship pillow 13.0.0, which has one published
  advisory.** It is about a calculation on crafted images, which
  SpaceMissionStudio does not do (SRelD K-25). The qualified
  Basilisk (2.13.0) allows no later version.
* **The last check of the definition of done is the team's.** An
  engineer who did not build the tool traces each number to its
  calculation, and the team measures the time
  ([the definition of done](../definition-of-done.md)).
* **Python 3.14 only:** the app does not support 3.11 to 3.13. Basilisk
  2.13.0 and PySide6 6.11 do not install on 3.15 yet.

## Operations planning

The operations planner ([docs/models/operations.md](../models/operations.md))
is a planning tool for preliminary mission and operations design. Its
models are simpler than the simulation that it flies in:

* **Slews** come from a one-axis model of the attitude controller (the
  largest principal inertia). They settle to half the convergence
  threshold, as a margin. The three-axis motion, the stored momentum of
  the wheels and a moving target are not modelled. Fly and verify shows
  the effect.
* **Power and memory** are calculated at the step of the geometry (10 s
  unless set), with the angle of the panel from the planned attitude.
  What occurs in a step is averaged.
* **The orientation of the Earth** in the planning geometry is the
  run's. That is ITRF93 with the Earth orientation files, and IAU_EARTH
  without them, about 10 km apart on the ground. A window at the edge of
  an off-nadir limit can be sufficient with one frame and too short with
  the other. An example is template 35's window over the Alps.
* **The analytic geometry** (mean elements with J2) is within about 7 km
  of a propagation over a day, and drifts after that. Use it for a first
  look.
* **The scheduler** is a heuristic (a priority-driven constructive pass
  and a seeded large-neighbourhood search). It is not proven optimal. On
  small instances it is within one acquisition of a brute-force optimum.
  A week of one spacecraft takes seconds to half a minute. Many
  spacecraft over long horizons take longer.
* **To fly a long plan** takes the time of the full simulation (about
  ten minutes for template 35's week).

Out of scope:

* **Changes to Basilisk.** The planner uses Basilisk as it is and adds
  its own `SysModel`s. It does not change the framework.
* **The network.** The planner works offline. It downloads nothing.
* **Real commanding**: no telecommands to a real spacecraft, and no SCOS
  databases. The command schedule uses the terms of the Packet
  Utilization Standard, but it is a planning product. NASA cFS can fly the
  plan in a simulation ([How](../user-manual/cfs.md#fly-a-plan-from-cfs)).
* **Weather and clouds** at targets or stations.
* **Conjunction assessment** and collision avoidance.
* **Exact optimal scheduling** (integer programming, constraint solvers).
* **The costs and booking of ground networks**: the availability of a
  station is only its outages and capacity.

## Links to ground tools and to cFS

* **This computer only.** The [ground link](../models/ground-link.md) and
  the link to [NASA cFS](../models/cfs.md) use 127.0.0.1. They have no
  password.
* **One of them in a run.** A run with cFS can send a copy of its messages
  to a ground tool.
* **One spacecraft with cFS.** A run with cFS takes as long as its
  simulated time.
* **Windows.** cFS has no version for Windows. We did not test it in WSL.
* **The how-to of cFS.** No person has tried it yet. Automatic tests run its
  steps on Linux with the real cFS, for less than one hour.

[The limits of the link to cFS](../models/cfs.md#limits) has the rest.

## Thermal analysis

The thermal model ([docs/models/thermal.md](../models/thermal.md)) is a
lumped-parameter network for preliminary design. It does not do these
items:

* **Ray tracing and self-shadowing, by default.** Without
  `thermal.radiation`, radiation between the surfaces of the spacecraft
  is only what radiative links give. One part does not shade another: a
  face that can be shaded gets its full sunlight. The
  analysis gives a warning that names those faces and the parts that
  can shade them. The opt-in ray-traced shading and exchange (section
  version 4) trace only the outer faces of the 3D model and only the
  direct sunlight. The view factors carry Monte Carlo noise (a fixed
  seed).

  Section versions 11 and 12 add these options:
  * **Planet shading** also lowers the albedo and the planetary infrared.
  * **Arrays** traces the solar arrays without a drive.
    **Driven arrays** (version 12) traces the Sun-tracking ones too.
  * **Inner ε** adds the exchange inside a bus.
* **Specular and spectral radiation.** Surfaces are diffuse and grey
  (one solar absorptance, one infrared emissivity).
* **Fluid loops**, **phase-change materials** and **thermoelectric
  coolers**.
* **Through-thickness gradients.** A meshed node's elements are thin
  shells: a wall has one temperature across its thickness. A lumped node
  has one temperature for all its parts. Ray-traced exchange works on
  lumped models only.
* **Power feedback.** The analysis reports and sizes the heater power
  for the power budget. The run does not take it from the battery.
* **STEP-TAS** exchange with other thermal tools.
* **Central bodies other than Earth and Mars.** The planetary infrared
  of Mars is an estimate from its radiative balance.
* **End-of-life optics.** The library has no sourced end-of-life values
  for the duration of a mission. Three coatings have the values measured
  after ultraviolet exposure (NASA RP-1121). A case can override the
  optics of each face, and your own material library can hold end-of-life
  values with a mission age.
* **Library conductivities and honeycomb properties.** No readable source
  gave them. A conductor takes its conductance, a conductivity or a
  conductivity table in the thermal model.
* **Flexible arrays.** Their faces turn with the hinge angle that the run
  records. But their albedo is taken at the initial angle. Without the
  option **Arrays**, they do not shade and are not shaded. The analysis does not subtract the
  electrical power that the cells take from the sunlight.
* **Arrays that a drive turns.** They turn only in the ray-traced model
  with the option **Driven arrays**. Their exchange with other faces is
  an average over the pass.
* **Thermostat cycles longer than an orbit** have no orbit-periodic
  state. The start then reports that it did not converge.

---

**Next:** [Capabilities and verification](capabilities.md) ·
[FAQ](../faq.md) ·
[Documentation index](../README.md)
