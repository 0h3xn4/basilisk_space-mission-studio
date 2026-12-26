#
#  SpaceMissionStudio
#
#  Licensor: 0h3xn4 (https://github.com/0h3xn4)
#
#  Licensed under the EUPL
#
#  SPDX-License-Identifier: EUPL-1.2
#
#  The European Union Public Licence v. 1.2 is in the files LICENSE
#  (English) and LICENSE.de (German) of the SpaceMissionStudio folder and
#  of every package. Third-party components, each under its own licence,
#  are listed in THIRD_PARTY_NOTICES.
#
#
#
#
"""The link tables of a downlink (``budgets.link_tables``, System Budget
Studio merge phase 3, decisions B-34 to B-37): published Eb/N0 values to
start a table from, and what the checks before a run say about the entries
a downlink uses. ``engine.link_budget`` uses the entries
(:func:`.link_budget.effective_link`).

The published values (:func:`reference_rows`), each with its source in the
row:

=====================  =====================================================
Uncoded BPSK, QPSK     computed: ``BER = Q(sqrt(2 Eb/N0))``, coherent
                       detection in white noise, solved for Eb/N0
ECSS codes             ECSS-E-ST-50-01C (31 July 2008) Table D-2: the coding
                       gains over uncoded BPSK at a frame error rate of 1e-4,
                       8920-bit frames, taken from the 11.9 dB its note c
                       gives for uncoded BPSK there
LDPC codes             J. Hamkins, "Performance of Low-Density Parity-Check
                       Coded Modulation", IPN Progress Report 42-184, 2011,
                       Table 2: codeword error rate of about 1e-4, BPSK
=====================  =====================================================

They are ideal decoder performance in white noise. ``implementation_loss_db``
of the downlink holds a real receiver's loss.

``rf_link.data_rate_bps`` must be the information rate: Eb is the energy
per information bit. Basilisk-free."""

from __future__ import annotations

import math

from ..schema.budgets import EbnoRequirementConfig, SourcedValue
from . import link_budget
from .findings import Finding

FREQUENCY_TOLERANCE = 0.10  # [-] a table made for a frequency further off than this is flagged

_ECSS = "ECSS-E-ST-50-01C (2008) Table D-2: 11.9 dB uncoded less a coding gain of {gain:g} dB"
_ECSS_UNCODED_DB = 11.9  # [dB] note c: uncoded BPSK, frame error rate 1e-4, 8920-bit frames
_ECSS_GAINS_DB = (  # (name, coding, coding gain [dB] at a frame error rate of 1e-4)
    ("convolutional 1/2", "convolutional 1/2, K=7", 6.1),
    ("convolutional 3/4", "convolutional 3/4 punctured, K=7", 5.3),
    ("convolutional 7/8", "convolutional 7/8 punctured, K=7", 3.8),
    ("Reed-Solomon (255,223)", "Reed-Solomon (255,223)", 5.4),
    ("RS and convolutional 1/2", "Reed-Solomon (255,223) with I=5, convolutional 1/2, K=7", 9.4),
    ("turbo 1/2", "turbo 1/2, 8920-bit blocks", 10.8),
    ("turbo 1/4", "turbo 1/4, 8920-bit blocks", 11.7),
)
_LDPC = "J. Hamkins, IPN Progress Report 42-184 (2011) Table 2"
_LDPC_DB = (  # (rate, information bits per codeword, required Eb/N0 [dB] at a codeword error rate of about 1e-4)
    ("1/2", 1024, 1.80), ("2/3", 1024, 2.60), ("4/5", 1024, 3.70),
    ("1/2", 4096, 1.25), ("2/3", 4096, 2.00), ("4/5", 4096, 3.00),
    ("1/2", 16384, 0.95), ("2/3", 16384, 1.75), ("4/5", 16384, 2.75),
)


def uncoded_ber(ebno_db: float) -> float:
    """[-] The bit error rate of uncoded, coherently detected BPSK (and
    Gray-coded QPSK) in white noise: ``Q(sqrt(2 Eb/N0))``."""
    return 0.5 * math.erfc(math.sqrt(10.0 ** (ebno_db / 10.0)))


def uncoded_ebno_db(ber: float) -> float:
    """[dB] The Eb/N0 at which :func:`uncoded_ber` is ``ber`` (0 to 0.07)."""
    low, high = 0.0, 20.0  # [dB]
    if not uncoded_ber(high) < ber < uncoded_ber(low):
        raise ValueError(f"no uncoded Eb/N0 between {low:g} and {high:g} dB for a bit error rate of {ber:g}")
    for _ in range(60):
        middle = 0.5 * (low + high)
        if uncoded_ber(middle) > ber:
            low = middle
        else:
            high = middle
    return 0.5 * (low + high)


def reference_rows() -> list:
    """The published Eb/N0 values (module docstring) as rows for
    ``budgets.link_tables.ebn0``."""
    rows = [EbnoRequirementConfig(f"uncoded, BER 1e-{n}", "BPSK or QPSK", "none", 10.0 ** -n,
                                  SourcedValue(round(uncoded_ebno_db(10.0 ** -n), 2),
                                               "computed: BER = Q(sqrt(2 Eb/N0)), coherent detection"))
            for n in (5, 6)]
    rows += [EbnoRequirementConfig(name, "BPSK or QPSK", coding, 1.0e-4,
                                   SourcedValue(round(_ECSS_UNCODED_DB - gain, 2), _ECSS.format(gain=gain)), "fer")
             for name, coding, gain in _ECSS_GAINS_DB]
    rows += [EbnoRequirementConfig(f"LDPC {rate}, k={k}", "BPSK or QPSK", f"LDPC {rate} (AR4JA), k={k}", 1.0e-4,
                                   SourcedValue(value, _LDPC), "fer")
             for rate, k, value in _LDPC_DB]
    return rows


def findings(scenario) -> list:
    """What the checks say about the attenuation table each downlink uses:
    made for another frequency, gases counted twice, a station that works
    below its lowest row."""
    found = []
    for sc in scenario.spacecraft:
        table = getattr(link_budget.effective_link(sc), "path_table", None)
        if table is None:
            continue
        where = f"{sc.name}: budgets.link_tables.attenuation[{table.name}]"
        if table.frequency_hz is not None \
                and abs(table.frequency_hz - sc.rf_link.frequency_hz) > FREQUENCY_TOLERANCE * sc.rf_link.frequency_hz:
            found.append(Finding(f"{where} is for {table.frequency_hz / 1e9:g} GHz, the downlink is at "
                                 f"{sc.rf_link.frequency_hz / 1e9:g} GHz: attenuation changes with the frequency",
                                 "budget.link_table_frequency", actual=f"{table.frequency_hz / 1e9:g} GHz",
                                 limit=f"{sc.rf_link.frequency_hz / 1e9:g} GHz +- {FREQUENCY_TOLERANCE * 100:g} %"))
        model = link_budget.atmospheric_model(scenario)
        if table.includes_gases and model != "none":
            found.append(Finding(f"{where} includes the gases' loss, and link.atmospheric_loss {model} takes it too: "
                                 "it counts twice", "budget.link_table_gases", actual=f"the table and {model}",
                                 limit="the gases' loss once"))
        lowest_deg = table.rows[0][0]
        low = [f"{gs.name} ({gs.min_elevation_deg:g} deg)" for gs in scenario.ground_stations
               if gs.min_elevation_deg < lowest_deg]
        if low:
            found.append(Finding(f"{where} starts at {lowest_deg:g} deg, above the lowest elevation of "
                                 f"{', '.join(low)}: below its first row its loss grows as 1 / sin(elevation)",
                                 "budget.link_table_range", actual=f"first row at {lowest_deg:g} deg",
                                 limit="a row at each station's lowest elevation"))
    return found
