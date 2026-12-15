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
"""Readable names of SIL signals (review FSW-UX-11, slice SW-05): words
for the fields the ICD knows, the raw name for the others; display only."""

from spacemissionstudio.sil import names


def test_known_fields_read_as_words_with_their_element():
    """A 3-vector gets x, y, z; MRPs sigma 1 to 3; an actuator array its
    element's noun, counted from 1."""
    readable = names.signal_names(["c_cmdTorqueOutMsg.torqueRequestBody[0]", "c_cmdTorqueOutMsg.torqueRequestBody[1]",
                                   "c_cmdTorqueOutMsg.torqueRequestBody[2]", "g_attGuidOutMsg.sigma_BR[0]",
                                   "g_attGuidOutMsg.sigma_BR[1]", "g_attGuidOutMsg.sigma_BR[2]",
                                   "rw_motorTorqueOutMsg.motorTorque[0]", "rw_motorTorqueOutMsg.motorTorque[35]"])
    assert readable["c_cmdTorqueOutMsg.torqueRequestBody[1]"] == "Commanded torque, body y"
    assert readable["g_attGuidOutMsg.sigma_BR[2]"] == "Attitude error (MRP, B to R) σ3"
    assert readable["rw_motorTorqueOutMsg.motorTorque[35]"] == "Wheel motor torque, wheel 36"


def test_an_unknown_field_keeps_its_raw_name_unless_the_header_describes_it():
    """No guess: without the table or the header's description, the raw
    name; with the description (the export's message type known), the
    description's first words."""
    raw = "m_someOutMsg.mysteryField[1]"
    assert names.signal_names([raw]) == {raw: raw}
    readable = names.signal_names([raw], {"m_someOutMsg": "Some"},
                                  {"Some": {"mysteryField": "- the current estimate of something. More text"}})
    assert readable[raw] == "The current estimate of something [1]"


def test_one_field_on_two_ports_names_the_port():
    """Two signals that would read the same get their port in brackets."""
    readable = names.signal_names(["a_cmdTorqueOutMsg.torqueRequestBody[0]", "b_cmdTorqueOutMsg.torqueRequestBody[0]"])
    assert readable["a_cmdTorqueOutMsg.torqueRequestBody[0]"] == "Commanded torque, body [0] (a_cmdTorqueOutMsg)"


def test_a_port_is_named_by_the_field_it_carries():
    """The plot title: the field's words with the raw port name; the raw
    port name when its fields differ or are not known."""
    assert names.port_name("c_cmdTorqueOutMsg", ["torqueRequestBody[0]", "torqueRequestBody[1]"]) == \
        "Commanded torque, body (c_cmdTorqueOutMsg)"
    assert names.port_name("g_attGuidOutMsg", ["sigma_BR[0]", "omega_BR_B[0]"]) == "g_attGuidOutMsg"
    assert names.port_name("m_someOutMsg", ["mysteryField"]) == "m_someOutMsg"


def test_a_port_has_a_unit_only_when_its_fields_share_a_known_one():
    """The residual plot's axis unit: the fields' shared unit, else none."""
    assert names.port_unit("c_cmdTorqueOutMsg", ["torqueRequestBody[0]", "torqueRequestBody[2]"]) == "N*m"
    assert names.port_unit("g_attGuidOutMsg", ["sigma_BR[0]", "omega_BR_B[0]"]) == ""
    assert names.port_unit("m_someOutMsg", ["mysteryField"]) == ""
