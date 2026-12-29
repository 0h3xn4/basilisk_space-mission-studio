## TSP-1 to TSP-3: why template 33's thermal solve got slower, and what changed (2026-12-29)

- **TSP-1: the contact search clips its triangle pairs in plain floats.** Each detailed 3D model gives some
  8,000 pairs of touching triangles to clip. Before, each pair took a set of small numpy arrays, about 240 µs.
  Now one box test drops the pairs that cannot meet, all at once, and the rest are clipped with plain floats.
  The mesh contacts of a meshed model use the same code (`geometry.polygon_overlap`).
  - **Measured** on the 54 templates: 68 s of contact search before, 9 s after. Template 26: 4.7 s to 0.2 s.
  - **Results stay the same.** The pairs are the same on every template. The areas differ by at most 2e-12 of
    their value, because the sums run in another order.
  - **Not a time-critical feature** (decision NP-1): it is set-up before a solve, so Python stays.
- **TSP-2: template 33 keeps its 5 s time step.** After the detailed satellites (PR 626), its solve took about
  twice as long: 44,000 Newton steps became 97,000. The network is not stiffer: its fastest node went from 18 s
  to 31 s. The cause is the time step of the template, which PR 626 halved from 10 s to 5 s. The lighter
  wings warm faster at the eclipse exit, and with 10 s the half-step check gives 0.59 K, over its limit of
  0.5 K.
  - **Against a 0.6 s reference** the wings are 1.0 K off with 10 s and 0.36 K off with 5 s.
  - **A longer step changes results**, so it goes to the owner first. More steps after each jump of the loads
    made the wings more exact with 10 s, but the start found another orbit: the cold case's battery moved by
    up to 3 K, through the heater's timing.
- **TSP-3: the orbit-periodic start stays as it is.** It stops while its real distance to the periodic state is
  3 to 15 times its estimate. Measured with the C++ solver on 0.15-day runs, each case solved again with 1e-4 K
  and up to 400 orbits: 0.05 to 0.11 K on 26, 35 and 36, 0.03 to 0.11 K on 33 and 34, 0.16 to 0.20 K on 48.
  A fix would change these results and take about twice the orbits. The owner, 2026-12-29: "Yes, as per your
  recommendations" (keep it, the difference is at most 0.2 K).
