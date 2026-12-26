# Trapped radiation data

What `spacemissionstudio/engine/radiation_belts.py` and `spacemissionstudio/engine/magnetic_shell.py` read, and
`spacemissionstudio/engine/shielding_dose.py`.

| File | What it is | Source | Licence |
|---|---|---|---|
| `ap8min.txt` | AP8 MIN, trapped protons at solar minimum (Sawyer and Vette 1976, NSSDC/WDC-A-R&S 76-06) | NASA Space Physics Data Facility, `DC019260_EXTRACTED_TAPE-READ00003.dat` | Public domain, CC0 1.0 (SPDF data use policy) |
| `ap8max.txt` | AP8 MAX, trapped protons at solar maximum | The same, `DC019260_EXTRACTED_TAPE-READ00004.dat` | Public domain, CC0 1.0 |
| `igrf14coeffs.txt` | International Geomagnetic Reference Field, 14th generation (IAGA, 2024) | NOAA NCEI, <https://www.ngdc.noaa.gov/IAGA/vmod/coeffs/igrf14coeffs.txt>; published as <https://doi.org/10.5281/zenodo.14012303> | CC BY 4.0, IAGA Division V Working Group V-MOD |
| `protbas2.txt` | The dose of protons at each depth in aluminium, and in eleven materials (NIST SHIELDOSE-2, NISTIR 5477, 1994) | Source package of SpacePy 0.8.0, which has the numbers of NIST's file | Not subject to copyright in the USA (`NIST_TABLES.txt`) |
| `elbrbas2.txt` | The same for electrons and the X-rays they make | The same | The same |

The texts of the licences are `CC0-1.0.txt` and `CC-BY-4.0.txt`. The terms of the NIST tables are in
`NIST_TABLES.txt`.

The two proton files are written by `scripts/build_radiation_data.py` from the tape files in
<https://spdf.gsfc.nasa.gov/pub/data/aaa_special-purpose-datasets/trapped_radiation_coefficients/ap8min/DC019260/tap/>.
It puts one punch card on a line and sorts the cards by the number printed on them, because two cards of the
AP8 MIN tape are out of place. No number is changed.

The two NIST files are written by `scripts/build_shielding_data.py`. No number is changed.

**The electron maps (AE8) are not here, and must not be added.** Their only official source found is NASA's
package `radbelt`, under the NASA Open Source Agreement 1.3, which does not permit them in this package. The
user can download them (`spacemissionstudio radiation-maps --fetch`).
