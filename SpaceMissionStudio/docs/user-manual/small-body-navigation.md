# Fly around an asteroid and navigate from its landmarks

Put a spacecraft in orbit around the asteroid 433 Eros, with the gravity
of its real shape. Then let a navigation filter estimate the orbit from
landmarks that a camera sees on the surface.

Template **31** does this. It flies a 35 km orbit over the poles of
Eros. The filter starts 100 m off and is within 0.35 m (median) for two
days.

## Get the Eros files first

A run around Eros needs two files that the app does not include:

| File | What it is |
|---|---|
| The ephemeris `eros_1900_2100.bsp` (4.6 MB) | Where Eros is from 1900 to 2100: a JPL Horizons n-body solution from the generic kernels of NAIF. The app checks its SHA-256 before it uses it |
| The shape model `eros007790.tab` (0.5 MB) | Gaskell's NEAR shape, 3897 vertices and 7790 facets, from the support data of Basilisk |

1. Open the **Reference data** window (**Tools › Reference Data...**).
2. Click **Download...**, then **Small bodies**.
   The app asks first and names the sources.
3. Click **Yes**.

On the command line: `spacemissionstudio small-bodies --fetch`.

Without internet, copy `eros_1900_2100.bsp` from another computer. Then
use **Import file...** in the **Reference data** window, or
`spacemissionstudio small-bodies --import FILE`. **Scenario › Overview**
names each file that is missing.

## What the app models

| Item | How |
|---|---|
| The position and rotation of Eros | Eros is a SPICE body, as the planets are, and the centre of the frame of the run. It turns once each 5.27 h about its pole (the rotation model of pck00010, frame `IAU_EROS`) |
| Its gravity | With **Gravity from the shape model (small bodies)** on the **Environment** page, Basilisk's `polyhedralGravityModel` calculates the pull of the shape at constant density. The GM of Eros is 4.463e-4 km³/s² (from the Horizons header of the kernel). Without the check box, Eros is a point mass |
| Impacts | The app reports a position in the shape as a hit, with its time. The run continues through the body, so the later results are not physical |
| The landmarks | The app puts them on facets of the shape, spread evenly by area |
| The camera | Basilisk's `pinholeCamera` gives the full pixel of each landmark that it sees: in front of the camera, facing it, on the detector, and with the Sun at least **Lowest Sun elevation [deg]** above the horizon of the landmark |
| The filter | The app's own Kalman filter estimates the position and the velocity from the pixels. It predicts with the gravity of the shape and the spin of Eros. It measures each pixel from its centre |

Close to an elongated body, the gravity of the shape is different from a
point mass by tens of percent. In template 31, the shape alone moves the
probe between 35.0 and 38.0 km from the centre.

The rounding to full pixels alone gives 0.29 px (1 sigma). The
**Added pixel noise [px] (1 sigma)** comes in addition.

## Set it up

1. On the **Environment** page, set the **Central body** to
   **433 Eros**.
2. Tick **Gravity from the shape model (small bodies)**.
3. Tick **Sun** under **Third-body perturbers**.
   The camera needs the light.
4. Give the spacecraft an orbit around Eros: classical elements with a
   semi-major axis of some tens of kilometres.
   The pole of Eros is at RA 11.35 deg, Dec 17.22 deg. So inclination
   90 deg and RAAN 11.35 deg give an orbit over its poles (template 31).
5. On the spacecraft's **Power / propulsion / link budget** page, tick
   **Landmark navigation (camera on a small body's surface)**.
6. Set the number of **Landmarks**.
7. Set the camera: **Field of view [deg]** (across the width of the
   image) and **Resolution [px] (width, height)**.
8. Set **Camera mounting [-] (MRP, camera from body)**.
9. Set **Image every [s]**, the noise and the start of the filter.
10. Point the camera at Eros:
    - in **Orbit only**, the camera points at the centre of Eros;
    - in **Full attitude**, set the **FSW mode** to **Target pointing**
      (`locationPointing`) on Eros. Set the **Pointing axis** along the
      boresight of the camera.
11. Click **Overview** in the scenario tree.
    You should see the orbit period in turns of Eros and the metres per
    pixel on the surface. A warning tells you when the pointing is
    missing.

## Read the results

| Series | What it is |
|---|---|
| `{spacecraft}.position_P` | The position in the frame of Eros |
| `{spacecraft}.small_body.distance` | The distance from the centre of Eros |
| `.position_error`, `.velocity_error` | The estimate minus the truth |
| `.position_3sigma`, `.velocity_3sigma` | The filter's own bounds |
| `.landmarks_seen` | The landmarks in each image |
| `.residual_rms` | The pixel residuals before each update |

The last four are under `{spacecraft}.landmark_navigation.`, in the plot
group **Sensors**.

In template 31, the error is 5.5 m after the first image, and then
0.35 m (median). It goes up to 4.8 m after the parts of the orbit over
the night side: 22 of the 289 images see no landmark. The error stays in
the filter's 3-sigma. Each image sees about 18 landmarks, with residuals
of 0.28 px. With 1 px of added noise, the residuals are about 1 px and
the error is about 5 m (median over the first half day).

## Limits

- 433 Eros only, and only as the central body. One run of at most 100
  days, between 1900 and 2100.
- The gravity is that of the shape at constant density. The tracking of
  NEAR found that the interior of Eros is almost uniform (Miller et al.
  2002, *Icarus* 155), but not exactly.
- Basilisk's camera does not check whether other terrain hides a
  landmark. The app draws no image: the pixels come from the geometry.
- The filter knows exactly the shape, the GM and spin of Eros, the
  attitude of the spacecraft and the landmark positions. The pull of the
  Sun and the light pressure act in the run but not in the filter. Its
  process noise covers them. Real navigation has errors in all of these,
  so the results are optimistic.
- The shadow of Eros is a sphere of its mean radius (8.42 km). The
  eclipse model of Basilisk takes only spheres.
- One simulated day takes about 2 minutes of computing.

**More detail:** User Manual chapter 13,
[Small bodies and landmark navigation](../../USER_MANUAL.md#small-bodies-and-landmark-navigation).

---

**Next:** [Optical navigation](optical-navigation.md) ·
[How-to guides](README.md)
