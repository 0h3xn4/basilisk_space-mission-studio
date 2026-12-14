#!/usr/bin/env bash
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
#
# End-user Linux installer: creates a private virtualenv, installs
# spacemissionstudio (+ the 'gui' extra) into it, installs a vendored Basilisk
# wheel into the SAME venv if one is given, and drops a launcher script.
#
# This is the "vendor a prebuilt wheel pinned to a specific Basilisk
# release/commit" install path. For 1.0.0 it was run end to end on Linux
# (Python 3.11, a fresh HOME) with the PyPI bsk 2.12.0 wheel: it also
# pre-fetched the support data, and the installed tool validated every
# template and ran templates and a Monte Carlo batch. The path without a
# Basilisk wheel is the same steps minus the Basilisk ones. See this
# directory's README.md for the full picture.
#
# Usage:
#   ./install.sh [--prefix DIR] [--python PATH] [--basilisk-wheel PATH_OR_URL] [--spacemissionstudio-wheel PATH] [--no-desktop-entry]
#
#   --prefix DIR               Where to create the venv (default: ~/.local/share/spacemissionstudio)
#   --python PATH              The Python to make the venv with: 3.14 or later (default: python3.14 if it
#                               is on PATH, else python3). Checked before anything is installed.
#   --basilisk-wheel PATH      Path or URL to a prebuilt Basilisk wheel to vendor into the venv.
#                               Omit this and the script installs spacemissionstudio only, with a
#                               clear note that Run/Check Kernels/Monte Carlo won't work until
#                               a Basilisk build is added to the venv some other way.
#   --spacemissionstudio-wheel PATH Install this local wheel instead of building/fetching one
#                               (defaults to running build_wheel.sh next to this script).
#   --no-desktop-entry          Skip installing a ~/.local/share/applications/*.desktop entry.

set -euo pipefail

script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
project_dir="$(dirname "$script_dir")"

prefix="${HOME}/.local/share/spacemissionstudio"
python_cmd=""
basilisk_wheel=""
spacemissionstudio_wheel=""
install_desktop_entry=1

while [[ $# -gt 0 ]]; do
    case "$1" in
        --prefix) prefix="$2"; shift 2 ;;
        --python) python_cmd="$2"; shift 2 ;;
        --basilisk-wheel) basilisk_wheel="$2"; shift 2 ;;
        --spacemissionstudio-wheel) spacemissionstudio_wheel="$2"; shift 2 ;;
        --no-desktop-entry) install_desktop_entry=0; shift ;;
        -h|--help)
            sed -n '/^# Usage:/,/^set -euo/p' "$0" | sed '$d; s/^# \{0,1\}//'
            exit 0
            ;;
        *) echo "Unknown argument: $1" >&2; exit 1 ;;
    esac
done

# The Python first (audit 2026-12 BLD-04): before, a too-old python3 built
# the wheel and the venv and only then stopped in pip, leaving both behind.
# The minimum is pyproject.toml's requires-python.
min_python=$(sed -n 's/^requires-python = ">=\([0-9.]*\)"$/\1/p' "$project_dir/pyproject.toml")
min_python=${min_python:-3.14}
if [[ -z "$python_cmd" ]]; then
    if command -v "python$min_python" >/dev/null 2>&1; then
        python_cmd="python$min_python"
    else
        python_cmd="python3"
    fi
fi
if ! command -v "$python_cmd" >/dev/null 2>&1; then
    echo "ERROR: $python_cmd not found. SpaceMissionStudio needs Python $min_python or later:" >&2
    echo "       install it (for example python$min_python) and pass it with --python PATH." >&2
    exit 1
fi
if ! "$python_cmd" -c "import sys; sys.exit(0 if sys.version_info >= tuple(map(int, '$min_python'.split('.'))) else 1)"; then
    found=$("$python_cmd" -c 'import sys; print(sys.version.split()[0])' 2>/dev/null || echo "unknown")
    echo "ERROR: $python_cmd is Python $found; SpaceMissionStudio needs Python $min_python or later." >&2
    echo "       Install Python $min_python (for example python$min_python) and run again with --python PATH," >&2
    echo "       or use the .deb from the releases page, which brings its own Python. Nothing was installed." >&2
    exit 1
fi

venv_dir="$prefix/venv"
# A failed install removes what this run created (the venv, the built
# wheel), so a second attempt starts clean; a folder that was there before
# is left as it was.
created=()
[[ -e "$venv_dir" ]] || created+=("$venv_dir")
[[ -e "$prefix/dist" ]] || created+=("$prefix/dist")
cleanup_on_failure() {
    local status=$?
    if [[ $status -ne 0 && ${#created[@]} -gt 0 ]]; then
        echo "Installation failed (exit status $status); removing what it created: ${created[*]}" >&2
        rm -rf "${created[@]}"
    fi
}
trap cleanup_on_failure EXIT

echo "Creating virtualenv at $venv_dir with $python_cmd ..."
"$python_cmd" -m venv "$venv_dir"
# shellcheck source=/dev/null
source "$venv_dir/bin/activate"
python3 -m pip install --quiet --upgrade pip

if [[ -z "$spacemissionstudio_wheel" ]]; then
    echo "No --spacemissionstudio-wheel given -- building one with build_wheel.sh ..."
    "$script_dir/build_wheel.sh" "$prefix/dist"
    # Newest-BUILT, not lexicographically-last: build_wheel.sh never cleans
    # its output directory, so re-running this script against the same
    # --prefix after a version bump leaves old and new wheels side by side
    # (e.g. spacemissionstudio-1.10.0-*.whl and spacemissionstudio-1.9.0-*.whl) --
    # plain `ls | tail -n1` string-sorts "1.10.0" before "1.9.0" ('1' <
    # '9' at the first differing character) and would silently pick the
    # OLDER wheel. `ls -t` sorts by modification time instead, so the one
    # build_wheel.sh just built above is always first.
    spacemissionstudio_wheel=$(ls -1t "$prefix"/dist/spacemissionstudio-*.whl | head -n1)
fi

echo "Installing spacemissionstudio (+ gui extra) from $spacemissionstudio_wheel ..."
# The tested dependency versions, each file checked against the SHA-256
# recorded in constraints-hashes.txt (audit M14; packaging/README.md,
# "Pinned and hash-checked dependencies"); the wheel with its own SHA-256.
wheel_uri=$(python3 -c 'import pathlib, sys; print(pathlib.Path(sys.argv[1]).resolve().as_uri())' "$spacemissionstudio_wheel")
wheel_sha256=$(python3 -c 'import hashlib, sys; print(hashlib.file_digest(open(sys.argv[1], "rb"), "sha256").hexdigest())' "$spacemissionstudio_wheel")
requirement_file="$prefix/spacemissionstudio-requirement.txt"
printf 'spacemissionstudio[gui] @ %s --hash=sha256:%s\n' "$wheel_uri" "$wheel_sha256" > "$requirement_file"
python3 -m pip install --quiet --require-hashes -c "$script_dir/constraints-hashes.txt" -r "$requirement_file"

if [[ -n "$basilisk_wheel" ]]; then
    echo "Installing vendored Basilisk wheel from $basilisk_wheel ..."
    # Basilisk's own dependencies at the tested versions (constraints.txt,
    # audit M14), but not its bsk pins, so any Basilisk wheel is accepted.
    # Not hash-checked: a wheel you supply is your own build.
    deps_constraints="$prefix/constraints-without-bsk.txt"
    grep -v -i '^bsk' "$script_dir/constraints.txt" > "$deps_constraints"
    python3 -m pip install --quiet -c "$deps_constraints" "$basilisk_wheel"
    basilisk_status="Basilisk was installed into this venv from: $basilisk_wheel"

    # SpaceMissionStudio never accesses the network at runtime (real user
    # requirement: "the app must be completely closed off and offline,
    # only exception is the installation process") -- this is that one
    # exception. engine.kernels.require_kernels()'s own default
    # (ALL_SUPPORT_DATA_FILES) covers every SPICE/gravity-harmonics/
    # magnetic-field support-data file ANY of this app's code paths
    # read, fetching each one once into Basilisk's own local pooch
    # cache; every later get_path() call for the rest of this install's
    # lifetime resolves from that cache with no network touched at all.
    # Non-fatal (like the icon-rendering step below): this script's own
    # Basilisk wheel is itself optional, so a kernel-fetch failure here
    # (e.g. no internet access right now) leaves the same already
    # -documented "needs a Basilisk build on PYTHONPATH" situation, not
    # a new kind of broken install -- clearly warned about either way.
    echo "Pre-fetching SPICE kernels and other support data (one-time, needs internet access) ..."
    if python3 -c "
from spacemissionstudio.engine import kernels
kernels.require_kernels()
" 2>/dev/null; then
        kernel_status="Support data pre-fetched -- SpaceMissionStudio will not need network access again."
        if python3 -m spacemissionstudio.cli earth-orientation --fetch >/dev/null 2>&1; then
            kernel_status="$kernel_status
Earth orientation files (NAIF ITRF93) fetched."
        else
            kernel_status="$kernel_status
Earth orientation files not fetched -- runs use IAU_EARTH until 'spacemissionstudio earth-orientation --fetch'."
        fi
    else
        kernel_status="Could not pre-fetch support data (no internet access right now?) -- run
'spacemissionstudio kernels-status' once WITH internet access before your first real run."
    fi
else
    basilisk_status="No Basilisk wheel was provided (--basilisk-wheel) -- 'spacemissionstudio validate' and the
GUI will open, but Run/Check Kernels/Monte Carlo need a Basilisk build on this venv's
PYTHONPATH. Re-run this script with --basilisk-wheel, or 'pip install' one into
$venv_dir yourself, once you have one."
    kernel_status=""
fi

launcher="$prefix/spacemissionstudio"
cat > "$launcher" <<EOF
#!/usr/bin/env bash
source "$venv_dir/bin/activate"
exec spacemissionstudio "\$@"
EOF
chmod +x "$launcher"

if [[ "$install_desktop_entry" -eq 1 ]] && [[ -n "${XDG_DATA_HOME:-${HOME:-}}" ]]; then
    applications_dir="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
    mkdir -p "$applications_dir"
    sed "s|@INSTALL_PREFIX@|$prefix|g" "$script_dir/spacemissionstudio.desktop.in" > "$applications_dir/spacemissionstudio.desktop"
    desktop_status="Desktop entry installed to $applications_dir/spacemissionstudio.desktop"

    # Renders the app icon (gui/icons.py -- procedurally drawn via
    # QPainter, no bitmap asset shipped in the repo) into the standard
    # XDG hicolor icon theme location, a PNG of each size from 16 to
    # 512 px and the scalable SVG, so Icon=spacemissionstudio in the
    # .desktop entry above resolves to it instead of falling back to a
    # generic icon. Needs the 'gui' extra (PySide6, just installed above)
    # and a Qt platform plugin able to render off-screen, which the
    # 'offscreen' plugin always provides -- no display/X server needed,
    # even on a headless install. Non-fatal: a failure here (e.g. no Qt
    # platform plugins at all) still leaves a working desktop entry, just
    # with the generic fallback icon.
    icons_dir="${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor"
    if QT_QPA_PLATFORM=offscreen python3 -c "
import sys
from spacemissionstudio.gui.icons import write_icon_theme
write_icon_theme(sys.argv[1])
" "$icons_dir" 2>/dev/null; then
        icon_status="App icon installed to $icons_dir (16 to 512 px and scalable)"
    else
        icon_status="Could not render the app icon (non-fatal) -- the desktop entry will use a generic icon."
    fi
else
    desktop_status="Desktop entry skipped."
    icon_status=""
fi

echo
echo "Installed spacemissionstudio to $venv_dir"
echo "$desktop_status"
if [[ -n "$icon_status" ]]; then
    echo "$icon_status"
fi
echo "$basilisk_status"
if [[ -n "$kernel_status" ]]; then
    echo "$kernel_status"
fi
echo
echo "Launch it with: $launcher gui"
echo "(or: source $venv_dir/bin/activate && spacemissionstudio gui)"
