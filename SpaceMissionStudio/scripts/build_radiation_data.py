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
"""Write the proton belt maps in ``spacemissionstudio/data/radiation/`` from
NASA's archive tape files (idea I42-15, decision RAD-2).

    python scripts/build_radiation_data.py FOLDER

``FOLDER`` holds the two files of :data:`TAPE_FILES`, from NASA's Space
Physics Data Facility:
https://spdf.gsfc.nasa.gov/pub/data/aaa_special-purpose-datasets/trapped_radiation_coefficients/ap8min/DC019260/tap/

Each file is a deck of 80-column punch cards without line breaks. The deck
of AP8MIN has cards 842 and 843 in front of card 799. The number printed on
each card says where it belongs, so the script sorts the cards by it, and
writes one card per line. No number changes."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from spacemissionstudio.hashing import file_sha256  # noqa: E402

CARD = 80  # [-] columns of a punch card
OUT = ROOT / "spacemissionstudio" / "data" / "radiation"
#: The file written: (the tape file, its SHA-256).
TAPE_FILES = {
    "ap8min.txt": ("DC019260_EXTRACTED_TAPE-READ00003.dat",
                   "aece55faff984cff1a538c65876248f1449dade8d8f93c284fa87c2ba0998b41"),
    "ap8max.txt": ("DC019260_EXTRACTED_TAPE-READ00004.dat",
                   "ed1dbe74ea62246d2713204977df119d00f684326fb27ba941dcbf446effef1c"),
}


def cards_in_order(text: str) -> list[str]:
    """The cards of a deck in the order of their printed numbers (columns
    75 to 80), without the job card ``//`` that ends the tape file."""
    cards = [text[i:i + CARD] for i in range(0, len(text), CARD)]
    cards = [card for card in cards if not card.startswith("//")]
    cards.sort(key=lambda card: int(card[74:80]))
    numbers = [int(card[74:80]) for card in cards]
    if numbers != list(range(1, len(cards) + 1)):
        raise ValueError("a card is missing, or is there twice")
    return cards


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print(__doc__, file=sys.stderr)
        return 2
    for name, (tape, sha256) in TAPE_FILES.items():
        source = Path(argv[0]) / tape
        if file_sha256(source) != sha256:
            print(f"ERROR: {source} is not the file this script knows (SHA-256 differs)", file=sys.stderr)
            return 1
        cards = cards_in_order(source.read_text(encoding="ascii"))
        (OUT / name).write_text("".join(card.rstrip() + "\n" for card in cards), encoding="ascii", newline="\n")
        print(f"{name}: {len(cards)} cards")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
