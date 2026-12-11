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
"""The PDF editions the installers carry (decision PDF-29): the files that
``scripts/build_pdf_docs.py --list`` names, committed in ``docs/pdf/``.

The release has no PDF assets; the .deb puts the PDFs into
``/usr/share/doc/spacemissionstudio/pdf/`` and the Windows setup into
``{app}\\docs``. One list, in one place: this script reads it from
``build_pdf_docs.py`` (standard library only, no PDF tool), and a missing
or empty PDF stops the build or the check, so no installer has a partial
set::

    python3 packaging/pdf_editions.py list
    python3 packaging/pdf_editions.py copy <folder>    # build_deb.sh
    python3 packaging/pdf_editions.py check <folder>   # the release workflow

``check`` compares each file byte for byte with ``docs/pdf/``. Exit status
0 when every PDF is there, 1 when not.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
#: Where the PDFs are committed (decision PDF-21).
COMMITTED = ROOT / "docs" / "pdf"


def names(root: Path = ROOT) -> list[str]:
    """The file names of the PDF editions, in the order of
    ``scripts/build_pdf_docs.py`` (``SMS-ICD.pdf``, ...)."""
    spec = importlib.util.spec_from_file_location("build_pdf_docs", root / "scripts" / "build_pdf_docs.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # the dataclasses look their module up
    try:
        spec.loader.exec_module(module)
    finally:
        sys.modules.pop(spec.name, None)
    return [document.output_name for document in module.DOCUMENTS.values()]


def missing(folder: Path, pdfs: list[str]) -> list[str]:
    """The PDFs of ``pdfs`` that ``folder`` lacks or holds empty."""
    return [name for name in pdfs if not (folder / name).is_file() or (folder / name).stat().st_size == 0]


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def copy(dest: Path, source: Path = COMMITTED, pdfs: list[str] | None = None) -> list[str]:
    """Copy every PDF from ``source`` to ``dest``; the problems (nothing is
    copied when one PDF is missing)."""
    pdfs = names() if pdfs is None else pdfs
    if not pdfs:
        return ["scripts/build_pdf_docs.py names no PDF edition."]
    lacking = missing(source, pdfs)
    if lacking:
        return [f"{source} lacks {len(lacking)} of the {len(pdfs)} PDF editions: {', '.join(lacking)}. "
                f"Rebuild them (build_pdf_docs.py --all --out docs/pdf)."]
    dest.mkdir(parents=True, exist_ok=True)
    for name in pdfs:
        shutil.copyfile(source / name, dest / name)
    return []


def check(folder: Path, source: Path = COMMITTED, pdfs: list[str] | None = None) -> list[str]:
    """The problems of an installed PDF folder: a listed PDF that is not
    there, or that differs from the one in ``source``."""
    pdfs = names() if pdfs is None else pdfs
    if not pdfs:
        return ["scripts/build_pdf_docs.py names no PDF edition."]
    problems = []
    lacking = missing(folder, pdfs)
    if lacking:
        problems.append(f"{folder} lacks {len(lacking)} of the {len(pdfs)} PDF editions: {', '.join(lacking)}.")
    differ = [name for name in pdfs if name not in lacking and (source / name).is_file()
              and _sha256(folder / name) != _sha256(source / name)]
    if differ:
        problems.append(f"{folder}: {', '.join(differ)} differ from {source}.")
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("list", help="print the file names")
    for command, text in (("copy", "copy the committed PDFs into FOLDER"),
                          ("check", "check that FOLDER holds every PDF, byte for byte")):
        one = sub.add_parser(command, help=text)
        one.add_argument("folder", type=Path)
        one.add_argument("--source", type=Path, default=COMMITTED, help="the PDFs to compare with (docs/pdf)")
    args = parser.parse_args(argv)
    pdfs = names()
    if args.command == "list":
        print("\n".join(pdfs))
        return 0
    problems = (copy if args.command == "copy" else check)(args.folder, args.source, pdfs)
    for problem in problems:
        print(f"pdf_editions: {problem}", file=sys.stderr)
    if problems:
        return 1
    print(f"{args.folder}: {len(pdfs)} PDF editions {'copied' if args.command == 'copy' else 'checked'}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
