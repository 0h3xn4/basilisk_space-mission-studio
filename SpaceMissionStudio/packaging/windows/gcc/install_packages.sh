#!/usr/bin/env bash
#  SpaceMissionStudio
#
#  Licensor: 0h3xn4 (https://github.com/0h3xn4)
#
#  Licensed under the EUPL
#
#  SPDX-License-Identifier: EUPL-1.2
#
# Installs the MSYS2 packages of packages.lock: each file by its exact version, checked against its SHA-256
# (pacman also checks MSYS2's signature). MSYS2 replaces its packages all the time, so a build that took the
# newest ones would change without a change here.
#
#     packaging/windows/gcc/install_packages.sh           # the pinned files
#     packaging/windows/gcc/install_packages.sh --update  # the newest of packages.txt; prints a new packages.lock
set -euo pipefail
cd "$(dirname "$0")"
prefix=mingw-w64-ucrt-x86_64-
cache=/var/cache/pacman/pkg
pacman -Sy --noconfirm > /dev/null
pacman -S --noconfirm --needed git patch make 2>&1 | tail -1  # tools of the build only; nothing of them is in the stack
if [ "${1:-}" = --update ] || [ ! -f packages.lock ]; then
  grep -v '^#' packages.txt | sed "s/^/$prefix/" | xargs pacman -S --noconfirm --needed 2>&1 | tail -3
  echo "== packages.lock"
  (cd $cache && sha256sum $prefix*.pkg.tar.zst)
  echo "== end"
  exit
fi
sed "s#^[0-9a-f]* [ *]#https://repo.msys2.org/mingw/ucrt64/#" packages.lock > /tmp/urls
for attempt in 1 2 3; do
  xargs -a /tmp/urls pacman -Uw --noconfirm > /tmp/download.log 2>&1 && break
  [ "$attempt" = 3 ] && { tail -20 /tmp/download.log; exit 1; }
  sleep 20
done
(cd $cache && sha256sum --quiet -c "$OLDPWD/packages.lock")
sed "s#^[0-9a-f]* [ *]#$cache/#" packages.lock | xargs pacman -U --noconfirm --needed 2>&1 | tail -3
echo "$(wc -l < packages.lock) packages, each at its pinned SHA-256"
