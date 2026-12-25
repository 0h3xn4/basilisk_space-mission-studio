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

"""The views command: ``snapshot`` (42 review I42-20), the 3D view of a run
as PNG stills for reports.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
import tempfile
from pathlib import Path

from ..schema.command import runs_sequence
from .support import _load_hashed, _output_folder_error


def cmd_snapshot(args: argparse.Namespace) -> int:
    """Run a scenario and write the 3D view at given times as PNG files
    (42 review I42-20, gui.frame_export.write_stills)."""
    loaded = _load_hashed(args.scenario)
    if isinstance(loaded, int):
        return loaded
    scenario, _file_record = loaded
    try:
        from ..engine.service import SimulationService
    except ImportError as exc:
        print(f"ERROR: Basilisk is not installed/built ({exc}) -- see SpaceMissionStudio/README.md", file=sys.stderr)
        return 2
    if sys.platform.startswith("linux") and not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # no screen: draw off screen
    _offscreen_screen(args.size)
    try:
        from ..gui.frame_export import write_stills
    except ImportError as exc:
        print(f"ERROR: snapshot needs the GUI (PySide6 with QtWebEngine: pip install -e '.[gui]') -- {exc}",
              file=sys.stderr)
        return 2
    folder_error = _output_folder_error(args.out_dir)
    if folder_error:
        print(f"ERROR: {folder_error}", file=sys.stderr)
        return 3
    print(f"Running {scenario.name!r}...")
    base_dir = args.scenario.resolve().parent
    try:
        if runs_sequence(scenario.mission_sequence):
            from ..engine.mission_engine import MissionEngine

            service = SimulationService(scenario, model_base_dir=str(base_dir))
            result, _summary = MissionEngine(scenario, service=service, allow_scripts=args.allow_scripts).run()
        else:
            result = SimulationService(scenario, model_base_dir=str(base_dir)).run()
    except Exception as exc:  # noqa: BLE001 -- report ANY run failure with a specific message, not a bare traceback
        print(f"ERROR: run failed: {exc}", file=sys.stderr)
        return 3
    try:
        paths = write_stills(scenario, result, args.at, args.out_dir, base_dir=base_dir, camera=args.camera,
                             size=args.size)
    except (RuntimeError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 3
    for path in paths:
        print(f"  {path}")
    return 0


def _offscreen_screen(size: tuple[int, int]) -> None:
    """On the plain offscreen platform, a screen with room for a picture of
    ``size`` and the view's controls: the platform's own screen is 800 x
    800 px and cuts a bigger window to it (as scripts/capture_screenshots.py)."""
    if os.environ.get("QT_QPA_PLATFORM") != "offscreen":
        return
    config = Path(tempfile.mkdtemp(prefix="sms_snapshot_")) / "offscreen.json"
    config.write_text(json.dumps({"screens": [{"name": "snapshot", "x": 0, "y": 0, "width": size[0] + 400,
                                               "height": size[1] + 400, "logicalDpi": 96, "logicalBaseDpi": 96,
                                               "dpr": 1}]}), encoding="utf-8")
    os.environ["QT_QPA_PLATFORM"] = f"offscreen:configfile={config}"


def _size_arg(text: str) -> tuple[int, int]:
    """``--size WIDTHxHEIGHT`` in pixels, each 64 to 4096."""
    try:
        width, height = (int(part) for part in text.lower().split("x"))
    except ValueError:
        raise argparse.ArgumentTypeError(f"{text!r} is not WIDTHxHEIGHT, e.g. 1280x720") from None
    if not (64 <= width <= 4096 and 64 <= height <= 4096):
        raise argparse.ArgumentTypeError(f"{text!r}: each side must be 64 to 4096 pixels")
    return width, height


def _seconds_arg(text: str) -> float:
    """A time in seconds from the run's start, 0 or more."""
    try:
        value = float(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"{text!r} is not a number of seconds") from None
    if not math.isfinite(value) or value < 0:
        raise argparse.ArgumentTypeError(f"{text!r}: a time from the run's start must be 0 or more")
    return value
