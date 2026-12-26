# Gravity fields of the Moon, Venus, Mercury and Jupiter

What `spacemissionstudio/engine/gravity_field.py` reads for these four central bodies. The fields of the Earth
(GGM03S) and Mars (GGM2B) are Basilisk's support data and are not here.

| File | What it is | Source | Terms |
|---|---|---|---|
| `grgm900c.txt` | The Moon, GRGM900C (Lemoine et al. 2014, NASA GSFC, from GRAIL), degree and order 180 of 900 | GMAT, `application/data/gravity/luna/grgm900c.cof` | Apache-2.0 (GMAT) |
| `mgnp180u.txt` | Venus, MGNP180U (Konopliv, Banerdt and Sjogren 1999, JPL, from Magellan), degree and order 70 of 180 | GMAT, `application/data/gravity/venus/MGNP180U.cof` | Apache-2.0 (GMAT) |
| `hgm008.txt` | Mercury, HgM008 (Genova et al. 2019, NASA GSFC, from MESSENGER), degree and order 100 of 100 | NASA's Planetary Data System, Geosciences Node, [`ggmes_100v08_sha.tab`](https://pds-geosciences.wustl.edu/messenger/mess-h-rss_mla-5-sdp-v1/messrs_1001/data/shadr/) | Public domain |
| `jup365.txt` | Jupiter, the zonal terms J2 to J10 of the satellite ephemeris JUP365 (JPL, 2021) | The kernel's comments, <https://naif.jpl.nasa.gov/pub/naif/generic_kernels/spk/satellites/jup365.cmt> | NAIF's rules: redistribution permitted |

The Apache License 2.0 of GMAT is in `spacemissionstudio/engine/GMAT_LICENSE.txt`. GMAT is NASA's General Mission
Analysis Tool, copyright 2002-2026 United States Government as represented by the Administrator of the National
Aeronautics and Space Administration.

`scripts/build_gravity_data.py` writes the four files. **Changes to the sources:** the format is the
comma-separated one of Basilisk's loader; the terms above the degrees given are left out, and the uncertainties
of Mercury's terms; its radius and GM are written in m and m³/s²; Jupiter's terms are
normalised (divided by `-sqrt(2n + 1)`). No other number is changed.

Each file starts with the reference radius [m], the GM [m³/s²], 0, the degree, the order, 1 (normalised
coefficients), 0 and 0. Then each line has the degree, the order, C and S.
