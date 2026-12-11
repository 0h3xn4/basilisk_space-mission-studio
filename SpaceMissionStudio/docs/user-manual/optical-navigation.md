# Navigate from camera images of a planet

Give a spacecraft a camera that sees the central body, and let a
navigation filter estimate the orbit from the images.

Template **30** does this around Mars. The filter starts 68 km off and
is within 2 km by day 1.

## What the app models

The app does not draw an image. It computes what an image-processing
step finds in an image: the centre of the planet's disk on the detector,
and the size of the disk. It computes them from the true geometry and
adds pixel noise. Then two Basilisk modules do the navigation, not
changed:

| Module | What it does |
|---|---|
| `pixelLineConverter` | Changes the disk into a position relative to the planet: the direction from the place of the disk in the image, the range from its size |
| `relativeODuKF` | An unscented Kalman filter with two-body dynamics around the planet. It combines the positions into a position and velocity estimate |

The range comes from the size of the disk, so it is the weak part. An
example: the radius noise is 0.5 px and Mars is 110 to 150 px in radius.
Then one image gives the position to about 50 km at 15 000 to 22 000 km. The filter
combines many images and is much more accurate.

## Set it up

1. On the **Environment** page, set the **Central body** to **Earth**,
   **Mars barycentre** or **Jupiter barycentre**.
   These are the bodies that the two Basilisk modules know.
2. Tick **Sun** under **Third-body perturbers**.
3. On the spacecraft's **Power / propulsion / link budget** page, tick
   **Optical navigation (camera on the central body)**.
4. Set the camera:

   | Field | What it sets |
   |---|---|
   | **Field of view [deg]** | The angle from edge to edge along the height of the image |
   | **Resolution [px] (width, height)** | The detector |
   | **Camera mounting [-] (MRP, camera from body)** | The camera's orientation. All zero: the camera looks along the body's +z axis |

5. Set the measurement:

   | Field | What it sets |
   |---|---|
   | **Image every [s]** | One image and one filter update at this interval |
   | **Disk centre noise [px] (1 sigma)**, **Disk radius noise [px] (1 sigma)** | The noise of the image processing |
   | **Smallest usable disk [px] (radius)** | A smaller disk is not used |
   | **Largest phase angle [deg]** | The Sun-planet-camera angle above which the image is not used. Above 90 deg the camera sees mostly the night side |

6. Set the start of the filter:

   | Field | What it sets |
   |---|---|
   | **Initial position uncertainty [m] (1 sigma)**, **Initial velocity uncertainty [m/s] (1 sigma)** | The filter starts one random draw of these off, with this uncertainty |
   | **Process noise, position [m] (1 sigma)**, **Process noise, velocity [m/s] (1 sigma)** | What the filter adds to its uncertainty at each update |
   | **Random seed** | The draws of the noise and of the start |

7. Point the camera at the planet:
   - in **Orbit only**, the camera points at the planet perfectly;
   - in **Full attitude**, set the **FSW mode** to **Target pointing**
     (`locationPointing`) on the central body. Set the pointing axis
     (`pHat_B`) along the boresight of the camera.
8. Click **Overview** in the scenario tree.
   You should see the size of the disk at periapsis and at apoapsis. A
   warning tells you when the pointing or its axis is missing.

## Read the results

The series are under `{spacecraft}.optical_navigation.`, in the plot
group **Sensors**:

| Series | What it is |
|---|---|
| `.position_error`, `.velocity_error` | The filter's estimate minus the truth |
| `.position_3sigma`, `.velocity_3sigma` | The filter's own 3-sigma bounds |
| `.measurement_error` | What one image gives, minus the truth |
| `.measurement` | The centre and the radius of the disk on the detector [px] |
| `.measurement_state` | 0 used; 1 behind the camera; 2 not fully in the image; 3 too small; 4 night side; 5 inside the body |
| `.range`, `.phase_angle` | The distance to the planet and the phase angle |

In template 30, the filter uses 62 % of the images. One image gives the
position to 56 km (median). The filter error is 1.6 km (median) after
day 1, and up to 12 km after each part of the orbit over the night side.
The error is inside the filter's own 3-sigma for 94 % of the samples.

## Limits

- The app does not draw or process an image. In a real image of a
  crescent, the centre of the light is not the centre of the planet. The
  app does not model this, so the results on the lit side near 90 deg
  phase are optimistic.
- The converter uses the true attitude (perfect attitude knowledge).
- Earth, Mars and Jupiter only; Mars and Jupiter as the barycentres of
  their systems. One run of at most 100 days.
- The filter has two-body dynamics around the planet. The pull of the
  Sun, and for the Earth the higher gravity terms, act in the run but
  not in the filter. Its process noise must cover them.
- Basilisk's filter adds the process noise at each time update: two for
  each image that it uses.

**More detail:** User Manual chapter 13,
[Optical navigation](../../USER_MANUAL.md#optical-navigation).

---

**Next:** [ROE formations](roe-formation.md) ·
[How-to guides](README.md)
