"""Measure how often the paralegal finds each part of a packet across a folder.

Run:  uv run python -m suits_of_armor.paralegal.coverage <folder with contract_*.txt>

This is a development measure on MAUD, not a finding. It counts whether a
piece was found, not whether it is the right piece; correctness is checked by
the spot checks in the tests and, later, by the associates and the owner.
"""

from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

from suits_of_armor.paralegal.packet import build_packet
from suits_of_armor.paralegal.sections import split_sections
from suits_of_armor.paralegal.text import load_text


def measure(folder: Path | str) -> dict:
    files = sorted(Path(folder).glob("contract_*.txt"), key=lambda p: int(p.stem.split("_")[1]))
    counts: Counter = Counter()
    failures: dict[str, list[str]] = {
        k: [] for k in ("sections", "efforts", "termination", "fee", "definitions")
    }
    amended: list[str] = []
    section_counts = []
    for f in files:
        text = load_text(f)
        doc = split_sections(text)
        p = build_packet(text, f.stem, doc)
        section_counts.append(len(doc.sections))
        ok = {
            "sections": len(doc.sections) >= 10,
            "efforts": "efforts" in p.kinds(),
            "termination": "termination" in p.kinds(),
            "fee": "fee" in p.kinds(),
            "definitions": len(p.definitions) > 0,
        }
        for k, v in ok.items():
            if v:
                counts[k] += 1
            else:
                failures[k].append(f.stem)
        if p.has_amendment:
            amended.append(f.stem)
    section_counts.sort()
    return {
        "files": len(files),
        "found": dict(counts),
        "failures": failures,
        "amendment_flag": amended,
        "sections_min_median_max": (
            (section_counts[0], section_counts[len(section_counts) // 2], section_counts[-1])
            if section_counts else None
        ),
    }


def main(argv: list[str]) -> None:
    if len(argv) != 2 or argv[1].startswith("-"):
        sys.exit("usage: python -m suits_of_armor.paralegal.coverage <folder with contract_*.txt>")
    folder = Path(argv[1])
    if not folder.is_dir() or not any(folder.glob("contract_*.txt")):
        sys.exit(f"no contract_*.txt files in {folder}")
    r = measure(argv[1])
    print(f"files: {r['files']}")
    for k, v in r["found"].items():
        print(f"{k}: {v}")
    print("sections per file (min, median, max):", r["sections_min_median_max"])
    print("amendment flag:", len(r["amendment_flag"]), r["amendment_flag"])
    for k, v in r["failures"].items():
        if v:
            print(f"missing {k} ({len(v)}):", v)


if __name__ == "__main__":
    main(sys.argv)
