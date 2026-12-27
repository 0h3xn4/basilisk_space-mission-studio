# Licence texts of four Windows libraries

The MSYS2 packages of these libraries carry no licence text, so
`packaging/windows_stack.py` puts these into `licenses/msys2/` of the
Windows build:

| File | From |
|---|---|
| `LICENSE.icu.txt` | `icu/LICENSE` in `icu4c-79.1-sources.tgz`, ICU's release `release-79.1` on GitHub |
| `LICENSE.libidn2.txt` | One sentence, then the text of `../qt/LGPL-3.0-only.txt` |
| `LICENSE.libvpx.txt` | `LICENSE` and `PATENTS` of libvpx 1.17.0 |
| `LICENSE.snappy.txt` | `COPYING` of snappy 1.3.1 |

`QT_NOTICE.windows.txt` is the Windows edition of `../qt/QT_NOTICE.txt`: it
names the Qt of the Windows build and where its source is.

Read on 2026-12-27. When `packaging/windows/gcc/packages.lock` changes
one of these versions, compare the text again.
