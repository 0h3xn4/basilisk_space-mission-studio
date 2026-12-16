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
"""The Dim theme, the dark plot colours and the extra contrast pairs
(audit 2026-12 VC-07, VC-09 and VC-10, docs/DECISIONS.md "Visual comfort
and layout")."""

import pytest

pytestmark = pytest.mark.requires_gui


def test_dim_is_a_theme_beside_light_and_dark():
    """VC-07: a calm low-light theme. Its surfaces are off black and its
    body text is about 11:1, not 16:1 (light text on near black bleeds for
    many readers); it has every token the other themes have."""
    from spacemissionstudio.gui.theme import THEMES, tokens

    assert THEMES == ("system", "light", "dark", "dim")
    dim = tokens.tokens("dim")
    assert set(dim) == set(tokens.tokens("light")) == set(tokens.tokens("dark"))
    assert tokens.luminance(dim["bg.canvas"]) > 0.01 and tokens.luminance(dim["bg.surface"]) > 0.01
    for background in ("bg.canvas", "bg.surface"):
        assert 9.0 <= tokens.contrast(dim["text.primary"], dim[background]) <= 12.0, background


def test_every_pair_the_dim_theme_draws_meets_wcag_aa():
    """VC-07: the Dim theme passes every pair of tokens.CONTRAST_PAIRS."""
    from spacemissionstudio.gui.theme import tokens

    values = tokens.tokens("dim")
    low = [(fg, bg, round(tokens.contrast(values[fg], values[bg]), 2)) for fg, bg, need in tokens.CONTRAST_PAIRS
           if tokens.contrast(values[fg], values[bg]) < need]
    assert low == []


def test_view_theme_dim_applies_at_once_and_settings_offers_it(qtbot, reported, restored_theme):
    """VC-07: View > Theme > Dim and Settings › Appearance's Dim segment
    store the choice and apply the Dim tokens now."""
    from PySide6.QtGui import QPalette

    from spacemissionstudio.gui import theme
    from spacemissionstudio.gui.main_window import MainWindow

    theme.apply_theme(restored_theme, "light")
    window = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    qtbot.addWidget(window)
    assert "view.theme.dim" in window.settings_page.buttons
    window.theme_actions["dim"].trigger()
    assert theme.theme_setting() == "dim" and theme.current_theme() == "dim"
    assert theme.TOKENS == theme.tokens.tokens("dim") and theme.SERIES_COLORS == theme.palettes.CATEGORICAL["dim"]
    window_colour = restored_theme.palette().color(QPalette.ColorRole.Window).name().upper()
    assert window_colour == theme.tokens.tokens("dim")["bg.canvas"]
    assert reported[-1] == ("Theme: dim. It is the theme shown now.", "info")
    window.theme_actions["light"].trigger()
    assert theme.current_theme() == "light"


def test_every_plot_colour_of_the_dark_and_dim_themes_is_four_and_a_half_to_one():
    """VC-09: slot 1 draws every single-series plot; in the dark theme it
    was 3.18:1 on the plot surface. Every slot of the dark and dim palettes
    is now 4.5:1 or more against the surface, in the same order."""
    from spacemissionstudio.gui.theme import palettes, tokens

    for mode in ("dark", "dim"):
        surface = tokens.tokens(mode)["bg.surface"]
        low = [(slot, colour, round(tokens.contrast(colour, surface), 2))
               for slot, colour in enumerate(palettes.CATEGORICAL[mode], start=1)
               if tokens.contrast(colour, surface) < 4.5]
        assert low == [], mode


def test_hovered_and_selected_rows_and_disabled_text_are_checked():
    """VC-10: a warning icon on a hovered row was 2.86:1 (light), a link
    on a selected row 4.49:1 and disabled text 2.41:1. These pairs are in
    tokens.CONTRAST_PAIRS and pass in every theme."""
    from spacemissionstudio.gui.theme import tokens

    wanted = ([(f"status.{name}", bg, 3.0) for name in tokens.STATUSES for bg in ("bg.hover", "bg.selected")]
              + [(f"status.{name}.text", bg, 4.5) for name in tokens.STATUSES for bg in ("bg.hover", "bg.selected")]
              + [("text.link", "bg.selected", 4.5)]
              + [("text.disabled", bg, 3.0) for bg in ("bg.canvas", "bg.surface", "bg.raised", "bg.hover")])
    assert set(wanted) <= set(tokens.CONTRAST_PAIRS)
    for mode in tokens.MODES:
        values = tokens.tokens(mode)
        assert [(fg, bg) for fg, bg, need in wanted if tokens.contrast(values[fg], values[bg]) < need] == [], mode
