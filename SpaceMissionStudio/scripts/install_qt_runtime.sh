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
# Install the Qt runtime libraries on a GitHub Ubuntu runner (CI-8).
#
# On 2026-12-25 a test shard sat in apt-get from 14:16 to 15:19 UTC and
# had to be cancelled by hand. The step normally takes 10 s to 2 min. So
# each apt-get command here gets a time limit, and an attempt that fails
# or runs out of time is tried again after a short pause:
#
#     scripts/install_qt_runtime.sh [extra package ...]
#
# Extra packages (gdb, for example) are installed in the same command.
# The exit status is 0 as soon as one attempt installs everything, else 1
# after the last attempt, so the step still fails. Each failed attempt is
# logged as a GitHub Actions warning.
#
# The environment can change the limits (the tests use this):
#   QT_APT_ATTEMPTS  attempts in all (3)
#   QT_APT_LIMIT_S   time limit of each apt-get command, in s (120)
#   QT_APT_PAUSE_S   pause after a failed attempt, in s (15)
#   QT_APT_SOURCES_DIR  apt's source lists (/etc/apt/sources.list.d)

set -uo pipefail

attempts="${QT_APT_ATTEMPTS:-3}"
limit_s="${QT_APT_LIMIT_S:-120}"  # [s]
pause_s="${QT_APT_PAUSE_S:-15}"  # [s]
sources_dir="${QT_APT_SOURCES_DIR:-/etc/apt/sources.list.d}"

packages=(libegl1 libgl1 libxkbcommon0 libxkbcommon-x11-0 libdbus-1-3 libfontconfig1 libnss3
          libxcomposite1 libxdamage1 libxrandr2 libxtst6 libasound2t64 "$@")

# apt's own retries and timeouts cover a slow mirror within one attempt;
# the time limit covers a hang that apt does not notice.
apt_options=(-o Acquire::Retries=3 -o Acquire::http::Timeout=30 -o Acquire::https::Timeout=30
             -o DPkg::Lock::Timeout=60)

# The runner image's Microsoft package source is not needed here and can
# fail apt-get update (403); drop it so only Ubuntu's sources are read.
sudo grep -rlZ packages.microsoft.com "$sources_dir" 2>/dev/null | sudo xargs -0r rm -f || true

for ((attempt = 1; attempt <= attempts; attempt++)); do
    if ((attempt > 1)); then
        # An attempt stopped by the time limit can leave dpkg half done.
        sudo timeout --kill-after=10 "$limit_s" dpkg --configure -a || true
    fi
    sudo timeout --kill-after=10 "$limit_s" apt-get "${apt_options[@]}" update \
        && sudo DEBIAN_FRONTEND=noninteractive timeout --kill-after=10 "$limit_s" \
            apt-get "${apt_options[@]}" install -y --no-install-recommends "${packages[@]}"
    status=$?
    ((status == 0)) && exit 0
    if ((attempt < attempts)); then
        reason="exit status $status"
        ((status == 124 || status == 137)) && reason="no end within ${limit_s} s"
        echo "::warning::attempt $attempt of $attempts to install the Qt runtime libraries failed ($reason); again in ${pause_s} s"
        sleep "$pause_s"
    fi
done
echo "::error::all $attempts attempts to install the Qt runtime libraries failed"
exit 1
