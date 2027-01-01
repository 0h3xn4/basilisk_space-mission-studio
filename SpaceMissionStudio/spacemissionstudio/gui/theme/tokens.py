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
"""The colour tokens: the one source of every colour the GUI draws.

:data:`BRIEF` is the token table of ``docs/ui/UI_OVERHAUL.md`` verbatim,
the same in SpaceMissionStudio, SystemDesignStudio and HarnessDesignStudio.
:data:`ADJUSTED` lists the values changed to pass WCAG 2.2 AA, each with
the contrast that failed; ``docs/DECISIONS.md`` records them. Everything
else (:func:`tokens`) is derived from those two: the selected background,
the accent's hover and pressed steps, the status colours' text and tinted
backgrounds, and the diff backgrounds.

Token names are the brief's dotted names (``bg.canvas``, ``text.primary``,
``status.critical``). Status follows the Astro UXDS taxonomy: critical,
serious, caution, normal, standby and off. Each status has three tokens:
``status.<name>`` for icons and indicators (3:1 against the surfaces),
``status.<name>.text`` for words (4.5:1 against the surfaces and its own
tint) and ``status.<name>.soft`` for a tinted background.
"""

from __future__ import annotations


MODES = ("light", "dark", "dim")

# The brief's token table, verbatim.
BRIEF: dict[str, dict[str, str]] = {
    "dark": {
        "bg.canvas": "#0B0D10",
        "bg.surface": "#111418",
        "bg.raised": "#171B21",
        "bg.hover": "#1D222A",
        "border.subtle": "#222832",
        "border.strong": "#2E3540",
        "text.primary": "#E7E9EC",
        "text.secondary": "#A1A8B3",
        "text.muted": "#7A828E",
        "accent": "#4C8DFF",
    },
    "light": {
        "bg.canvas": "#F7F7F8",
        "bg.surface": "#FFFFFF",
        "bg.raised": "#FFFFFF",
        "bg.hover": "#F0F1F3",
        "border.subtle": "#E4E5E9",
        "border.strong": "#D0D3D9",
        "text.primary": "#16181D",
        "text.secondary": "#50565F",
        "text.muted": "#7C838D",
        "accent": "#2563EB",
    },
    # Dim (audit 2026-12 VC-07): not in the shared brief, this app's own.
    # A calm low-light theme for long sessions: the surfaces off black and
    # body text near 80 % white (about 11:1, not 16:1), so light text on a
    # dark ground does not bleed. Light and Dark are unchanged.
    "dim": {
        "bg.canvas": "#1B1E23",
        "bg.surface": "#212429",
        "bg.raised": "#272B31",
        "bg.hover": "#2D3239",
        "border.subtle": "#353B44",
        "border.strong": "#434A55",
        "text.primary": "#CDD1D7",
        "text.secondary": "#A7AEB8",
        "text.muted": "#9AA1AC",
        "accent": "#6FA0F7",
    },
}
# bg.selected: the accent over the surface at this share (the brief: 16 % dark, 10 % light).
SELECTED_SHARE = {"dark": 0.16, "light": 0.10, "dim": 0.16}  # [-]

# The brief's status proposal (Astro UXDS), the same in every theme.
STATUS_BRIEF = {
    "critical": "#FF4D4F",
    "serious": "#FF8A3D",
    "caution": "#F5B83D",
    "normal": "#3DD68C",
    "standby": "#56B4F5",
}
STATUSES = ("critical", "serious", "caution", "normal", "standby", "off")

# Values changed from the brief to pass WCAG 2.2 AA, with what failed. The
# lightness (OKLab L) was moved in 0.005 steps, hue and chroma kept, until
# the value passed against every background it is drawn on: the canvas,
# the surface, the raised surface, the hover row and the selected row.
ADJUSTED: dict[str, dict[str, str]] = {
    "light": {
        # 3.83:1 on bg.surface (needs 4.5:1 for text).
        "text.muted": "#666D77",
        # Icons and indicators (3:1): the brief's light-theme status values
        # are drawn for a dark background; on white they reach 2.5-1.6:1.
        # Darkened once more for the hovered and the selected row (audit
        # 2026-12 VC-10: a warning icon on a hovered row was 2.86:1).
        "status.critical": "#F94749",
        "status.serious": "#DB690E",
        "status.caution": "#B57E03",
        "status.normal": "#069E5B",
        "status.standby": "#2E90CF",
        # Words (4.5:1), also on the hovered and the selected row (VC-10).
        "status.critical.text": "#D9053F",
        "status.serious.text": "#B64B02",
        "status.caution.text": "#956102",
        "status.normal.text": "#037D3D",
        "status.standby.text": "#0572AC",
        # Links: the accent, 4.49:1 on a selected row (VC-10).
        "text.link": "#2461E9",
    },
    "dark": {
        # 4.12:1 on bg.hover and 3.86:1 on bg.selected (needs 4.5:1).
        "text.muted": "#868E9A",
    },
    "dim": {
        # Words in the brief's critical red: 3.6:1 on a selected row.
        "status.critical.text": "#FF817A",
    },
}

# Text drawn on the accent fill (a primary button, a ticked box). White on
# the dark theme's #4C8DFF is 3.2:1, so the dark theme uses its canvas.
ON_ACCENT = {"light": "#FFFFFF", "dark": "#0B0D10", "dim": "#1B1E23"}
# A tint's share of the surface for status and diff backgrounds.
SOFT_SHARE = {"light": 0.07, "dark": 0.16, "dim": 0.16}  # [-]
# Text selection inside fields: the accent at this share.
TEXT_SELECTION_SHARE = {"light": 0.22, "dark": 0.34, "dim": 0.34}  # [-]
# bg.picture: the ground under a satellite's picture (LK-10). Its solar arrays
# are near black, so a dark theme puts a lighter ground under them.
PICTURE_SHARE = {"light": 0.0, "dark": 0.24, "dim": 0.20}  # [-]
# Disabled text: text.primary at this share over the surface. WCAG 1.4.3
# exempts inactive controls; it is kept at 3:1 all the same, so a disabled
# command and the reason it is disabled still read (audit 2026-12 VC-10:
# 0.38 gave 2.41:1 in light). The same share as a control's border.
DISABLED_SHARE = {"light": 0.51, "dark": 0.42, "dim": 0.51}  # [-]
# The border of a field, a check box or a radio button: text.primary over
# the surface at this share, the least that gives 3:1 against every
# background a control sits on (WCAG 1.4.11; border.strong is 1.4-1.6:1,
# audit G7). Light #88898C, dark #6B6D71, dim #797C82.
CONTROL_BORDER_SHARE = {"light": 0.51, "dark": 0.42, "dim": 0.51}  # [-]
# The accent's hover and pressed steps: mixed towards black (light) or
# white (dark) by these shares.
ACCENT_STEP = {"hover": 0.10, "pressed": 0.20}  # [-]
# The JSON page's current line (text.primary) and matched bracket (accent)
# over the surface at these shares (gui/code_editor.py).
CODE_LINE_SHARE = {"light": 0.03, "dark": 0.06, "dim": 0.06}  # [-]
CODE_BRACKET_SHARE = {"light": 0.05, "dark": 0.16, "dim": 0.16}  # [-]
# The shadow of floating elements (menus, popovers, dialogs, toasts).
SHADOW = {"light": "#16181D", "dark": "#000000", "dim": "#000000"}
SHADOW_ALPHA = {"light": 0.12, "dark": 0.48, "dim": 0.40}  # [-]


def mix(colour: str, base: str, share: float) -> str:
    """``colour`` laid over ``base`` at ``share`` (0..1), as ``#RRGGBB``."""
    a = [int(colour[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(base[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02X%02X%02X" % tuple(round(x * share + y * (1.0 - share)) for x, y in zip(a, b))


def _build(mode: str) -> dict[str, str]:
    t = dict(BRIEF[mode])
    t.update({key: value for key, value in ADJUSTED[mode].items() if not key.startswith("status.")})
    surface, accent = t["bg.surface"], t["accent"]
    t["bg.selected"] = mix(accent, surface, SELECTED_SHARE[mode])
    t["bg.field"] = surface
    t["border.focus"] = accent
    t["border.control"] = mix(t["text.primary"], surface, CONTROL_BORDER_SHARE[mode])
    t["text.disabled"] = mix(t["text.primary"], surface, DISABLED_SHARE[mode])
    t["text.on_accent"] = ON_ACCENT[mode]
    t["bg.picture"] = mix(t["text.primary"], surface, PICTURE_SHARE[mode])
    t["text.link"] = t.get("text.link", accent)
    toward = "#000000" if mode == "light" else "#FFFFFF"
    t["accent.hover"] = mix(toward, accent, ACCENT_STEP["hover"])
    t["accent.pressed"] = mix(toward, accent, ACCENT_STEP["pressed"])
    t["accent.soft"] = mix(accent, surface, TEXT_SELECTION_SHARE[mode])
    for name in STATUSES:
        if name == "off":
            icon = text = t["text.muted"]
        else:
            icon = ADJUSTED[mode].get(f"status.{name}", STATUS_BRIEF[name])
            text = ADJUSTED[mode].get(f"status.{name}.text", icon)
        t[f"status.{name}"] = icon
        t[f"status.{name}.text"] = text
        t[f"status.{name}.soft"] = mix(icon, surface, SOFT_SHARE[mode]) if name != "off" else t["bg.hover"]
    # The JSON page's syntax colours (gui/code_editor.py): words in the
    # theme's text colours, so they keep 4.5:1 (CONTRAST_PAIRS below).
    t["code.key"] = t["text.link"]
    t["code.string"] = t["status.normal.text"]
    t["code.number"] = t["status.serious.text"]
    t["code.literal"] = t["status.standby.text"]
    t["code.punctuation"] = t["text.secondary"]
    # Its current line and a matched bracket's background: light enough to
    # keep every syntax colour at 4.5:1 (bg.hover and accent.soft do not).
    t["code.current_line"] = mix(t["text.primary"], surface, CODE_LINE_SHARE[mode])
    t["code.bracket"] = mix(accent, surface, CODE_BRACKET_SHARE[mode])
    t["diff.added"] = t["status.normal.soft"]
    t["diff.removed"] = t["status.critical.soft"]
    t["diff.changed"] = t["status.caution.soft"]
    t["shadow"] = SHADOW[mode]
    # Charts (SRelD K-46): an event band behind a plot's lines (drawn at
    # results_widget._BAND_OPACITY) and a mode change's dashed line; and a
    # Timeline bar of an event kind without a categorical slot (the model
    # analyses', the thermal limits' and the plan's). Neutral, so no series,
    # status or accent hue is shared; 3:1 against the surface (CONTRAST_PAIRS).
    t["chart.band"] = t["text.secondary"]
    t["chart.event"] = t["text.secondary"]
    return t


_TOKENS = {mode: _build(mode) for mode in MODES}


def tokens(mode: str) -> dict[str, str]:
    """Every token of ``mode`` (``"light"``, ``"dark"`` or ``"dim"``): a copy."""
    if mode not in MODES:
        raise ValueError(f"mode must be one of {MODES}, not {mode!r}")
    return dict(_TOKENS[mode])


# WCAG 2.2 AA pairs the GUI draws: (foreground, background, minimum ratio).
# 4.5:1 for text (1.4.3), 3:1 for icons, indicators and focus rings (1.4.11).
TEXT_BACKGROUNDS = ("bg.canvas", "bg.surface", "bg.raised", "bg.hover", "bg.selected")
CONTRAST_PAIRS = (
    [(fg, bg, 4.5) for fg in ("text.primary", "text.secondary", "text.muted") for bg in TEXT_BACKGROUNDS]
    + [("text.link", bg, 4.5) for bg in ("bg.canvas", "bg.surface", "bg.raised", "bg.hover")]
    + [("text.on_accent", key, 4.5) for key in ("accent", "accent.hover", "accent.pressed")]
    + [("text.primary", "accent.soft", 4.5)]
    + [(f"status.{name}.text", bg, 4.5) for name in STATUSES
       for bg in ("bg.canvas", "bg.surface", "bg.raised", f"status.{name}.soft")]
    + [("text.primary", f"status.{name}.soft", 4.5) for name in STATUSES]
    + [(f"status.{name}", bg, 3.0) for name in STATUSES for bg in ("bg.canvas", "bg.surface", "bg.raised")]
    # A table row under the mouse or selected (the Problems table's icons
    # and words, a link in a selected row; audit 2026-12 VC-10).
    + [(f"status.{name}", bg, 3.0) for name in STATUSES for bg in ("bg.hover", "bg.selected")]
    + [(f"status.{name}.text", bg, 4.5) for name in STATUSES for bg in ("bg.hover", "bg.selected")]
    + [("text.link", "bg.selected", 4.5)]
    # Disabled text: WCAG 1.4.3 exempts it, but a disabled command and the
    # reason it is disabled must still read (audit 2026-12 VC-10).
    + [("text.disabled", bg, 3.0) for bg in ("bg.canvas", "bg.surface", "bg.raised", "bg.hover")]
    + [("border.focus", bg, 3.0) for bg in ("bg.canvas", "bg.surface", "bg.raised", "bg.field")]
    + [("border.control", bg, 3.0) for bg in ("bg.canvas", "bg.surface", "bg.raised", "bg.field", "bg.hover")]
    + [("accent", bg, 3.0) for bg in ("bg.canvas", "bg.surface")]
    # A mode change's line on a plot and an event bar on the Timeline.
    + [(key, bg, 3.0) for key in ("chart.band", "chart.event") for bg in ("bg.canvas", "bg.surface")]
    # The JSON page's text, on its field, its current line and a matched bracket.
    + [(f"code.{kind}", bg, 4.5) for kind in ("key", "string", "number", "literal", "punctuation")
       for bg in ("bg.field", "code.current_line", "code.bracket")]
)


def luminance(colour: str) -> float:
    """WCAG relative luminance of ``#RRGGBB``."""
    channels = [int(colour[i:i + 2], 16) / 255.0 for i in (1, 3, 5)]
    linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def contrast(a: str, b: str) -> float:
    """WCAG contrast ratio of two ``#RRGGBB`` colours."""
    high, low = sorted((luminance(a), luminance(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)
